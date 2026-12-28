import test from "node:test";
import assert from "node:assert/strict";
import { endpointURL, fresh, parseSnapshot, projectStandings, install, feedState, stateText, baselineFromFixtureData } from "../brasileirao-live.mjs";

const NOW = Date.parse("2026-12-02T22:40:00Z");
const kickoff = "2026-12-02T22:30:00Z";
const round = 38;
const match = (i) => ({ id: "m" + i, competition: "serie-a-br", round,
  home: "Time " + i * 2, away: "Time " + (i * 2 + 1), status: "scheduled",
  kickoff_at: kickoff, home_score: null, away_score: null, minute: null });
const matches = Array.from({ length: 10 }, (_, i) => match(i));
matches[0] = { ...matches[0], home_score: 2, away_score: 1, status: "live", minute: 10 };
matches[1] = { ...matches[1], home_score: 1, away_score: 1, status: "finished" };
matches[2] = { ...matches[2], home_score: 3, away_score: 2, status: "finished" };
const payload = { version: 1, status: "live", source: {mode: "live", id: "provider"}, updated_at: new Date(NOW).toISOString(), matches };
const base = { table: Array.from({ length: 20 }, (_, i) => ({ team: "Time " + i, points: 40,
  played: 37, wins: 10, draws: 10, losses: 17, gf: 30, ga: 30 })),
fixtures: matches.map(({ round, home, away }, i) => ({ round, home, away, date: "2026-12-02", score: i === 2 ? [3, 2] : null })) };
const read = (data = payload) => parseSnapshot(data, NOW);
const projected = (b = base, data = payload) => projectStandings(b, read(data));

test("only explicit https endpoint is accepted; no credentials or query configuration", () => {
  const origin = "https://brasileiraoemrodadas.com.br";
  assert.equal(endpointURL("", origin), null);
  assert.equal(endpointURL("https://a:b@api.example.com/", origin), null);
  assert.equal(endpointURL("http://api.example.com/", origin), null);
  assert.equal(endpointURL("/api?token=a", origin), null);
  assert.equal(endpointURL("/api/brasileirao/live", origin), origin + "/api/brasileirao/live");
});
test("fixture, disabled, malformed, stale, future and duplicate payloads are hidden", () => {
  assert.equal(read({ ...payload, source: {mode: "fixture"} }), null);
  assert.equal(read({ ...payload, source: {mode: "disabled"} }), null);
  assert.equal(read({ ...payload, status: "unavailable" }), null);
  assert.equal(read({ ...payload, matches: [matches[0], matches[0]] }), null);
  assert.equal(read({ ...payload, updated_at: "2026-12-02T20:00:00Z" }), null);
  assert.equal(read({ ...payload, updated_at: "2026-12-02T23:00:00Z" }), null);
  assert.equal(read({ ...payload, matches: [{...matches[0], home_score: -1}] }), null);
  assert.equal(read({ ...payload, matches: [{...matches[0], kickoff_at: null}] }), null);
});
test("full coverage projects live and newly finished games, never adds completed baseline game", () => {
  const actual = projected();
  const table = Object.fromEntries(actual.map((r) => [r.team, r]));
  assert.equal(table["Time 0"].points, 43);
  assert.equal(table["Time 0"].played, 38);
  assert.equal(table["Time 1"].points, 40);
  assert.equal(table["Time 1"].losses, 18);
  assert.equal(table["Time 2"].points, 41);
  assert.equal(table["Time 3"].draws, 11);
  assert.equal(table["Time 4"].points, 40);
  assert.equal(table["Time 4"].played, 37);
  assert.equal(table["Time 0"].gd, 1);
  assert.deepEqual(actual.map((r) => r.position), Array.from({length:20}, (_,i) => i+1));
  assert.equal(base.table[0].points, 40);
});
test("incomplete coverage, mismatched final, name and kickoff date suppress projection, not score", () => {
  const partial = {...payload, matches: matches.slice(0, 9)};
  assert.equal(read(partial).active.length, 1);
  assert.equal(projected(base, partial), null);
  const alter = (i, fields) => ({...payload, matches: matches.map((m, ii) => ii === i ? {...m, ...fields} : m)});
  assert.equal(projected(base, alter(2, {home_score: 4})), null);
  assert.equal(projected(base, alter(0, {home: "Outro time"})), null);
  assert.equal(projected(base, alter(1, {kickoff_at: "2026-12-03T06:30:00Z"})), null);
  const countedLive = {...base, fixtures: base.fixtures.map((f,i) => i ? f : {...f,score:[2,1]})};
  assert.equal(projected(countedLive), null);
  assert.equal(read(alter(0, { round:null })).active.length, 1);
  assert.equal(projected(base, alter(0, {round:null})), null);
});
test("no endpoint causes no fetch and no install", () => {
  assert.equal(install(null, {fetcher: () => assert.fail("unexpected network")}), null);
  assert.ok(fresh(NOW, NOW));
});
test("controller verifies actual renders using mocked DOM and fetch, refresh hides unavailable", async () => {
  function node(tag) {
    return { tag, dataset:{}, hidden: false, children:[], textContent:"", append(...nodes){this.children.push(...nodes);},
      replaceChildren(...nodes){this.children=nodes;}, querySelector(selector){return this.nodes[selector];}, nodes:{} };
  }
  const panel = node("section");
  const ownerDocument = { hidden: false, createElement: node, addEventListener(){}, removeEventListener(){} };
  for (const selector of ["scores", "standings", "standings-unavailable", "updated", "baseline"]) {
    panel.nodes["[data-live-"+selector+"]"] = node(selector);
  }
  panel.nodes["[data-live-baseline]"].textContent = JSON.stringify(base);
  const standings = panel.nodes["[data-live-standings]"];
  standings.nodes.tbody = node("tbody");
  panel.ownerDocument=ownerDocument; panel.dataset.liveEndpoint="/api/brasileirao/live";
  panel.hidden=true;
  let value=payload;
  const calls=[];
  const control = install(panel,{ now:()=>NOW, origin:"https://brasileiraoemrodadas.com.br",
    schedule:()=>Symbol(),cancel:()=>{}, fetcher:async (url,opts)=>{
      calls.push([url,opts]);
      return {ok:true,json:async()=>value};
    }});
  await new Promise((r) => setImmediate(r));
  assert.equal(calls[0][1].credentials, "omit");
  assert.equal(panel.hidden,false);
  assert.equal(standings.nodes.tbody.children.length,20);
  assert.match(panel.nodes["[data-live-scores]"].children[0].children[2].textContent,/2 × 1/);
  value={...payload,status:"unavailable"};
  await control.refresh();
  assert.equal(panel.hidden,true);
  control.stop();
});

test("empty states distinguish active, fresh idle, stale and unavailable", () => {
  const idle = { ...payload, status:"idle", matches:[] };
  assert.equal(feedState(idle, NOW).kind, "idle");
  assert.equal(feedState(idle, NOW).seasonEnded, false);
  assert.equal(feedState({ ...idle, source:{ id:"official-calendar", mode:"live" }, reason:"season_ended" }, NOW).seasonEnded, true);
  assert.equal(feedState({...idle, updated_at:"2026-12-02T19:00:00Z"}, NOW).kind, "stale");
  assert.equal(feedState({...idle, status:"unavailable"}, NOW).kind, "unavailable");
  assert.match(stateText("stale"), /desatualizados/);
  assert.match(stateText("unavailable"), /Não foi possível/);
  assert.match(stateText("idle", { seasonEnded:true }), /Temporada 2026 encerrada/);
  assert.doesNotMatch(stateText("idle"), /encerrada/);
});

test("existing official results build a season baseline without applying scheduled games", () => {
  const schedules = Array.from({ length: 380 }, (_, i) => {
    const pair = i % 10;
    const round = Math.floor(i / 10) + 1;
    return { home:"Time " + (pair * 2), away:"Time " + (pair * 2 + 1), round,
      date:"02/12/2026", score:i === 0 ? "2 x 1" : "" };
  });
  const baseline = baselineFromFixtureData({matches:schedules});
  assert.equal(baseline.complete, false);
  assert.equal(baseline.fixtures[0].date, "2026-12-02");
  assert.equal(baseline.table[0].points, 3);
  assert.equal(baseline.table[0].played, 1);
  assert.equal(baseline.table[1].losses, 1);
  assert.equal(baselineFromFixtureData({ matches:schedules.slice(1) }), null);
  assert.equal(baselineFromFixtureData({ matches:[schedules[1],...schedules.slice(1)] }), null);
});

test("preseason entry point leaves home panel hidden and makes no fetch", async () => {
  const { readFile } = await import("node:fs/promises");
  const { createHash } = await import("node:crypto");
  const source = await readFile(new URL("../ao-vivo.js", import.meta.url), "utf8");
  const hash = createHash("sha256").update(source).digest("hex").slice(0,12);
  const localModule = new URL("../brasileirao-live.mjs", import.meta.url).href;
  const runnable = source.replace(/"\.\/brasileirao-live\.mjs\?v=[a-f0-9]+"/, JSON.stringify(localModule));
  const home = await readFile(new URL("../index.html", import.meta.url), "utf8");
  const dedicated = await readFile(new URL("../brasileirao/ao-vivo.html", import.meta.url), "utf8");
  assert.match(home, /data-live-home hidden/);
  assert.ok(home.includes("ao-vivo.js?v=" + hash));
  assert.ok(dedicated.includes("ao-vivo.js?v=" + hash));
  const savedDocument = globalThis.document;
  const savedFetch = globalThis.fetch;
  try {
    for (const page of ["home", "dedicated"]) {
      const status = { textContent: "" };
      const root = {};
      globalThis.document = {
        querySelector: () => root,
        getElementById: () => page === "dedicated" ? status : null,
        createElement: () => assert.fail("polling controller must not be constructed"),
      };
      globalThis.fetch = () => assert.fail("preseason must not fetch");
      await import("data:text/javascript;base64," + Buffer.from(runnable + "\n// " + page).toString("base64"));
      if (page === "dedicated") {
        assert.match(status.textContent, /Pré-temporada 2027/);
        assert.ok(dedicated.includes(status.textContent));
      }
    }
  } finally {
    if (savedDocument === undefined) delete globalThis.document;
    else globalThis.document = savedDocument;
    globalThis.fetch = savedFetch;
  }
});
