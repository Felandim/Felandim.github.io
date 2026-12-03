import { handle, refresh, reserveBudget } from "../src/index.mjs";
import {test} from "node:test";
import assert from "node:assert/strict";

const SITE = "https://brasileiraoemrodadas.com.br";
const API = "https://placares.example.workers.dev/api/brasileirao/live";
const NOW = Date.parse("2026-12-03T01:30:00Z");
const timestamp = new Date(NOW).toISOString();
const deps = { now: () => NOW };
const fake = () => ({
  version: 1, source: { id: "sportapi-ai", mode: "live" }, status: "live", updated_at: timestamp,
  matches: [{
    id: "synthetic", competition: "serie-a-br", round: 38, home: "A", away: "B",
    home_score: 0, away_score: 0, status: "live", kickoff_at: timestamp, minute: 25,
    leak: "This is not part of the public response",
  }],
});
const request = (headers = {}, method = "GET", url = API) => new Request(url, { headers, method });
const kv = (value) => ({ get: async () => value });
const live = (value) => ({ LIVE_MODE: "live", LIVE_PROVIDER_ID: "sportapi-ai", LIVE_SNAPSHOTS: kv(value) });

test("disabled by default and safe against fixture enabling on public host", async () => {
  for (const env of [{}, { DEPLOYMENT_STAGE: "test", ENABLE_FIXTURE: "true" }]) {
    const resp = await handle(request({ Origin: SITE }), env, null, deps);
    assert.equal(resp.status, 503);
    assert.deepEqual(await resp.json(), { version: 1, source: { id: "none", mode: "disabled" },
      status: "unavailable", updated_at: null, matches: [] });
  }
});
test("explicit local fixture is labeled and uncached", async () => {
  const url = "http://localhost:8787/api/brasileirao/live";
  for (const [env, expected] of [[{ ENABLE_FIXTURE: "true" }, 503], [{ DEPLOYMENT_STAGE: "test", ENABLE_FIXTURE: "true" }, 200]]) {
    const resp = await handle(request({}, "GET", url), env, null, deps);
    assert.equal(resp.status, expected);
    if (expected === 200) {
      assert.equal((await resp.json()).source.mode, "fixture");
      assert.equal(resp.headers.get("cache-control"), "no-store");
    }
  }
});
test("origin, route and methods are scoped", async () => {
  assert.equal((await handle(request({ Origin: SITE + ".evil.example" }), {}, null, deps)).status, 403);
  assert.equal((await handle(request({}, "GET", API + "/other"), {}, null, deps)).status, 404);
  assert.equal((await handle(request({}, "POST"), {}, null, deps)).headers.get("allow"), "GET, HEAD, OPTIONS");
  const options = await handle(request({ Origin: SITE }, "OPTIONS"), {}, null, deps);
  assert.equal(options.status, 204);
  assert.equal(options.headers.get("access-control-allow-origin"), SITE);
  const head = await handle(request({ Origin: SITE }, "HEAD"), live(fake()), null, deps);
  assert.equal(head.status, 200);
  assert.equal(await head.text(), "");
});
test("snapshot is normalized and unknown fields are not exposed", async () => {
  const resp = await handle(request({ Origin: SITE }), live(fake()), null, deps);
  assert.equal(resp.status, 200);
  const data = await resp.json();
  assert.equal(data.updated_at, timestamp);
  assert.equal(data.matches[0].competition, "serie-a-br");
  assert.ok(!Object.hasOwn(data.matches[0], "leak"));
});
test("stale, future, wrong provider, ambiguous, and malformed snapshots fail closed", async () => {
  const bad = [
    { ...fake(), updated_at: new Date(NOW - 120_001).toISOString() },
    { ...fake(), updated_at: new Date(NOW + 5001).toISOString() },
    { ...fake(), status: "idle" },
    { ...fake(), source: { id: "fixture", mode: "fixture" } },
    { ...fake(), matches: [{ ...fake().matches[0], round: undefined }] },
    { ...fake(), matches: [{ ...fake().matches[0], home_score: null }] },
    { ...fake(), matches: [fake().matches[0], fake().matches[0]] },
    null,
  ];
  for (const value of bad) {
    const resp = await handle(request(), live(value), null, deps);
    assert.equal(resp.status, 503);
    assert.deepEqual((await resp.json()).matches, []);
  }
});
test("edge cache reuses normalized snapshot across origins and query strings", async () => {
  let reads = 0;
  const objects = new Map();
  const pending = [];
  const ctx = { waitUntil: (p) => pending.push(p) };
  const cache = {
    match: async (key) => objects.get(key.url)?.clone(),
    put: async (key, resp) => objects.set(key.url, resp.clone()),
  };
  const env = { ...live(null), LIVE_SNAPSHOTS: { get: async (key) => {
    reads++;
    assert.equal(key, "brasileirao:live:v1");
    return fake();
  } } };
  const first = await handle(request({ Origin: SITE }, "GET", API + "?x=1"), env, ctx, { ...deps, cache });
  assert.equal(first.status, 200);
  await Promise.all(pending);
  const www = "https://www.brasileiraoemrodadas.com.br";
  const second = await handle(request({ Origin: www }, "GET", API + "?x=2"), env, ctx, { ...deps, cache });
  assert.equal(second.status, 200);
  assert.equal(second.headers.get("access-control-allow-origin"), www);
  assert.equal(second.headers.get("vary"), "Origin");
  assert.equal(reads, 1);
});

test("provider refresh shares a scoped normalized snapshot; duplicates, no-window, disabled and failed attempts do not write", async () => {
  const date = "2026-12-03";
  const roundMap = { season: 2026, matches: [{ round: 38, home: "Atlético-MG", away: "Vasco" }] };
  const snapshots = new Map([["brasileirao:rounds:v1", roundMap]]);
  let state, upstreamCalls = 0, writes = 0, fail = false;
  const env = {
    DEPLOYMENT_STAGE: "production", LIVE_MODE: "live", ENABLE_SPORTAPI_INGEST: "true",
    LIVE_PROVIDER_ID: "sportapi-ai", SPORTAPI_API_KEY: "fake-test-secret",
    SPORTAPI_LEAGUE_ID: "555", SPORTAPI_SEASON: "2026",
    SPORTAPI_WINDOWS_JSON: JSON.stringify([{ start: "2026-12-03T01:00:00Z", end: "2026-12-03T03:00:00Z", dates: [date] }]),
    LIVE_SNAPSHOTS: {
      get: async (key) => snapshots.get(key),
      put: async (key, body) => { writes++; snapshots.set(key, JSON.parse(body)); },
    },
    LIVE_BUDGET: {
      idFromName: (n) => n,
      get: () => ({
        fetch: async (_u, req) => {
          const value = JSON.parse(req.body);
          const next = reserveBudget(state, value.minute * 60_000, value);
          if (next) state = next;
          return new Response(null, { status: next ? 204 : 429 });
        },
      }),
    },
  };
  const providerFetch = async (url, request) => {
    upstreamCalls++;
    assert.equal(url, "https://sportapi.ai/api/fixtures/date/2026-12-03");
    assert.equal(request.headers["X-Api-Key"], "fake-test-secret");
    if (fail) return new Response(null, { status: 429 });
    const match = { id: 5454, kickoff_utc: "2026-12-03T01:00:00Z", updated_at: timestamp,
      league_id: 555, home_team: "Atlético Mineiro", away_team: "Vasco da Gama", status: "LIVE",
      minute: "HT", home_score: 0, away_score: 1, home_logo: "unsent.png" };
    return Response.json({ success: true, date, data: [match, { ...match, id: 5455, league_id: 444 },
      { ...match, id: 5456, home_team: "Other A", away_team: "Other B", status: "Scheduled" }] });
  };
  assert.equal(await refresh({ scheduledTime: NOW }, { ...env, ENABLE_SPORTAPI_INGEST: "false" }, { ...deps, fetch: providerFetch }), "disabled");
  assert.equal(await refresh({ scheduledTime: NOW }, { ...env, SPORTAPI_WINDOWS_JSON: "[]" }, { ...deps, fetch: providerFetch }), "outside-window");
  assert.equal(await refresh({ scheduledTime: NOW }, env, { ...deps, fetch: providerFetch }), "written");
  const results = await handle(request({ Origin: SITE }), env, null, deps);
  assert.equal(results.status, 200);
  const data = await results.json();
  assert.equal(data.matches.length, 2);
  assert.deepEqual(data.matches[0], { id: "5454", competition: "serie-a-br", round: 38,
    home: "Atlético-MG", away: "Vasco", status: "halftime", minute: 45,
    kickoff_at: "2026-12-03T01:00:00Z", home_score: 0, away_score: 1 });
  assert.equal(data.matches[1].round, null);
  assert.equal(data.matches[1].home_score, null);
  assert.ok(!JSON.stringify(data).includes("fake-test-secret"));
  assert.equal(await refresh({ scheduledTime: NOW }, env, { ...deps, fetch: providerFetch }), "limited");
  fail = true;
  assert.equal(await refresh({ scheduledTime: NOW + 60_000 }, env, { now: () => NOW + 60_000, fetch: providerFetch }), "upstream-unavailable");
  assert.equal(writes, 1);
  assert.equal(upstreamCalls, 2);
  assert.equal((await handle(request(), env, null, { now: () => NOW + 120_001 })).status, 503);
});

test("atomic gate logic enforces quota and deduplicates UTC minute", () => {
  const minute = Math.floor(NOW / 60_000);
  const day = "2026-12-03", month = "2026-12";
  const state = { day, month, dayCount: 899, monthCount: 6298, lastMinute: minute - 1 };
  assert.equal(reserveBudget(state, NOW, { minute, calls: 2 }), null);
  const result = reserveBudget(state, NOW, { minute, calls: 1 });
  assert.deepEqual(result, { day, month, dayCount: 900, monthCount: 6299, lastMinute: minute });
  assert.equal(reserveBudget(result, NOW, { minute, calls: 1 }), null);
  assert.equal(reserveBudget({ ...state, dayCount: 0, monthCount: 6300 }, NOW, { minute, calls: 1 }), null);
  const tomorrow = new Date("2026-12-04T00:01:00Z").valueOf();
  assert.equal(reserveBudget(result, tomorrow, { minute: Math.floor(tomorrow / 60_000), calls: 1 }).dayCount, 1);
});
