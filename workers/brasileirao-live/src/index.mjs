const PATH = "/api/brasileirao/live";
export const SNAPSHOT = "brasileirao:live:v1";
const MAX_AGE_MS = 120_000;
const MAX_FIXTURE_AGE_MS = 120_000;
const EDGE_TTL_SECONDS = 12;
export const COMPETITION = "serie-a-br";
const PRODUCTION_ORIGINS = new Set([
  "https://brasileiraoemrodadas.com.br",
  "https://www.brasileiraoemrodadas.com.br",
]);
const FIXTURE_ORIGINS = new Set(["http://localhost:8787", "http://127.0.0.1:8787"]);
const MATCH_STATUSES = new Set(["scheduled", "live", "halftime", "finished", "postponed", "cancelled"]);

const unavailable = (mode = "disabled", id = "none") => ({
  version: 1, source: { id, mode }, status: "unavailable", updated_at: null, matches: [],
});
const integer = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
const time = (value) => (
  typeof value === "string" &&
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(value) &&
  Number.isFinite(Date.parse(value)) ? Date.parse(value) : NaN
);
const name = (value) => typeof value === "string" && value.trim() === value && value.length > 0 &&
  value.length <= 100 && !/[\u0000-\u001f\u007f]/.test(value);
const score = (value) => value === null || integer(value, 0, 99);

export function normalize(raw, mode, id, now) {
  if (!raw || raw.version !== 1 || raw.source?.mode !== mode || raw.source?.id !== id ||
      (raw.status !== "idle" && raw.status !== "live") ||
      !Array.isArray(raw.matches) || raw.matches.length > 40) return null;
  const at = time(raw.updated_at);
  const maxAge = mode === "fixture" ? MAX_FIXTURE_AGE_MS : MAX_AGE_MS;
  if (!Number.isFinite(at) || at > now + 5_000 || now - at > maxAge) return null;
  const ids = new Set();
  const matches = [];
  for (const m of raw.matches) {
    if (!m || typeof m.id !== "string" || !/^[A-Za-z0-9_-]{1,100}$/.test(m.id) || ids.has(m.id) ||
        m.competition !== COMPETITION || (m.round !== null && !integer(m.round, 1, 38)) || !name(m.home) ||
        !name(m.away) || m.home === m.away || !score(m.home_score) || !score(m.away_score) ||
        !MATCH_STATUSES.has(m.status) || (m.kickoff_at !== null && !Number.isFinite(time(m.kickoff_at))) ||
        (m.minute !== null && !integer(m.minute, 0, 200))) return null;
    if (["live", "halftime", "finished"].includes(m.status) &&
        (m.home_score === null || m.away_score === null)) return null;
    ids.add(m.id);
    const { id, competition, round, home, away, home_score, away_score, status, kickoff_at, minute } = m;
    matches.push({ id, competition, round, home, away, home_score, away_score, status, kickoff_at, minute });
  }
  const status = matches.some((m) => ["live", "halftime"].includes(m.status)) ? "live" : "idle";
  if (raw.status !== status) return null;
  return { version: 1, source: { id, mode }, status, updated_at: new Date(at).toISOString(), matches };
}

function fixture(now) {
  const timestamp = new Date(now).toISOString();
  return {
    version: 1, source: { id: "fixture", mode: "fixture" }, status: "live", updated_at: timestamp,
    matches: [{
      id: "fixture-1", competition: COMPETITION, round: 1, home: "Time teste A",
      away: "Time teste B", home_score: 1, away_score: 0, status: "live",
      kickoff_at: timestamp, minute: 25,
    }],
  };
}

function response(data, code, origin, method, cacheControl = "no-store") {
  const headers = new Headers({
    "Cache-Control": cacheControl,
    "Content-Type": "application/json; charset=utf-8",
    "X-Content-Type-Options": "nosniff",
    "Vary": "Origin",
  });
  if (origin) headers.set("Access-Control-Allow-Origin", origin);
  return new Response(method === "HEAD" ? null : JSON.stringify(data), { status: code, headers });
}

function storeResponse(data, status) {
  return new Response(JSON.stringify({ data, status }), {
    headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=" + EDGE_TTL_SECONDS },
  });
}

export async function handle(request, env = {}, ctx, deps = {}) {
  const url = new URL(request.url);
  const method = request.method;
  const origin = request.headers.get("Origin");
  const fixtureAllowed = env.DEPLOYMENT_STAGE === "test" && env.ENABLE_FIXTURE === "true" &&
    FIXTURE_ORIGINS.has(url.origin);
  const allowed = origin && (PRODUCTION_ORIGINS.has(origin) || (fixtureAllowed && FIXTURE_ORIGINS.has(origin)));
  if (origin && !allowed) return response({ error: "origin_not_allowed" }, 403, null, method);
  if (url.pathname !== PATH) return response({ error: "not_found" }, 404, allowed ? origin : null, method);
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const fail = response({ error: "method_not_allowed" }, 405, allowed ? origin : null, method);
    fail.headers.set("Allow", "GET, HEAD, OPTIONS");
    return fail;
  }
  if (method === "OPTIONS") {
    const headers = new Headers({
      "Allow": "GET, HEAD, OPTIONS", "Vary": "Origin",
      "Cache-Control": "no-store", "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
    });
    if (allowed) headers.set("Access-Control-Allow-Origin", origin);
    return new Response(null, { status: 204, headers });
  }
  const now = (deps.now || Date.now)();
  const visibleOrigin = allowed ? origin : null;
  if (fixtureAllowed) return response(normalize(fixture(now), "fixture", "fixture", now), 200, visibleOrigin, method);

  if (env.DEPLOYMENT_STAGE === "production" && env.LIVE_MODE === "offseason") {
    const verified = time(env.OFFSEASON_VERIFIED_AT);
    const expiry = time(env.OFFSEASON_UNTIL);
    if (verified <= now && now < expiry && expiry - verified <= 31 * 24 * 60 * 60_000) {
      return response({
        version: 1, source: { id: "official-calendar", mode: "live" },
        status: "idle", reason: "season_ended", updated_at: new Date(now).toISOString(), matches: [],
      }, 200, visibleOrigin, method, "no-store");
    }
    return response(unavailable(), 503, visibleOrigin, method);
  }

  const provider = env.LIVE_PROVIDER_ID;
  if (env.LIVE_MODE !== "live" || !/^[a-z][a-z0-9-]{1,40}$/.test(provider ?? "") ||
      ["none", "fixture"].includes(provider) || !env.LIVE_SNAPSHOTS) {
    return response(unavailable(), 503, visibleOrigin, method);
  }

  // Query strings/origin do not vary the cached snapshot. CORS is applied to each response
  // after reading the origin-independent cached body. This cache NEVER calls an upstream API.
  const cache = deps.cache ?? globalThis.caches?.default;
  const key = new Request(url.origin + "/_edge_cache/brasileirao/live/v1/" + provider);
  try {
    const cached = await cache?.match(key);
    if (cached) {
      const item = await cached.json();
      if (item.status === 503) return response(unavailable("live", provider), 503, visibleOrigin, method);
      const data = normalize(item.data, "live", provider, now);
      if (data) return response(data, 200, visibleOrigin, method, "public, max-age=5");
    }
  } catch { /* The backing snapshot is still available if the edge cache is down. */ }

  let data;
  try {
    data = normalize(await env.LIVE_SNAPSHOTS.get(SNAPSHOT, { type: "json", cacheTtl: 30 }), "live", provider, now);
  } catch { /* Fail closed if the binding is unavailable. */ }
  const code = data ? 200 : 503;
  if (cache && ctx?.waitUntil) {
    ctx.waitUntil(Promise.resolve().then(() => cache.put(key, storeResponse(data ?? null, code))).catch(() => {}));
  }
  return response(data ?? unavailable("live", provider), code, visibleOrigin, method,
    code === 200 ? "public, max-age=5" : "no-store");
}



const SPORTAPI = "sportapi-ai";
const ROUND_MAP = "brasileirao:rounds:v2";
const MINUTE = 60_000;
const LIMITS = { day: 900, month: 6300 };
const PROVIDER_ORIGIN = "https://sportapi.ai";
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const ALIASES = new Map([
  ["athletico paranaense", "athletico pr"], ["atletico mineiro", "atletico mg"],
  ["red bull bragantino", "bragantino"], ["rb bragantino", "bragantino"], ["vasco da gama", "vasco"],
]);

export function activeDates(json, scheduled) {
  if (typeof json !== "string" || json.length > 4_900) return [];
  let windows;
  try { windows = JSON.parse(json); } catch { return []; }
  if (!Array.isArray(windows) || windows.length > 40) return [];
  const dates = new Set();
  for (const w of windows) {
    const start = time(w?.start);
    const end = time(w?.end);
    const span = (end - start) / MINUTE;
    if (!Number.isFinite(span) || span <= 0 || span > 480 ||
        !Array.isArray(w?.dates) || w.dates.length < 1 || w.dates.length > 2 ||
        !w.dates.every((v) => typeof v === "string" && DATE.test(v) && Number.isFinite(time(v + "T00:00:00Z"))
          && Math.abs(time(v + "T00:00:00Z") - start) <= 48 * 60 * MINUTE)) return [];
    if (scheduled >= start && scheduled < end) w.dates.forEach((date) => dates.add(date));
  }
  return dates.size <= 2 ? [...dates].sort() : [];
}

const teamKey = (s) => {
  if (!name(s)) return "";
  const key = s.normalize("NFD").replace(/\p{M}+/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  return ALIASES.get(key) ?? key;
};

function roundPairs(schedule, season, now) {
  const list = schedule?.season === season && Array.isArray(schedule.matches) ? schedule.matches : [];
  const map = new Map();
  const generated = time(schedule?.generated_at);
  const mayUseSchedule = Number.isFinite(generated) && generated <= now && now - generated <= 7 * 24 * 60 * MINUTE;
  for (const match of list.slice(0, 400)) {
    const home = teamKey(match?.home);
    const away = teamKey(match?.away);
    if (!home || !away || home === away || !integer(match.round, 1, 38)) continue;
    const key = home + "/" + away;
    // Reject ambiguous mappings rather than picking one.
    if (map.has(key)) { map.set(key, null); continue; }
    const id = [season, match.round, home.replaceAll(" ", "-"), away.replaceAll(" ", "-")].join("-");
    const kickoff = time(match.kickoff_at);
    const finished = match.status === "finished" && kickoff <= now && integer(match.home_score, 0, 99) &&
      integer(match.away_score, 0, 99);
    const scheduled = match.status === "scheduled" && mayUseSchedule && kickoff > now;
    const baseline = (finished || scheduled) && id.length <= 100 ? {
      id, competition: COMPETITION, round: match.round, home: match.home, away: match.away,
      kickoff_at: match.kickoff_at, status: finished ? "finished" : "scheduled",
      home_score: finished ? match.home_score : null, away_score: finished ? match.away_score : null, minute: null,
    } : null;
    map.set(key, { id, round: match.round, home: match.home, away: match.away,
      kickoff: Number.isFinite(kickoff) ? kickoff : null, baseline });
  }
  return map;
}

const upstreamStatus = new Map([
  ["Scheduled", "scheduled"], ["LIVE", "live"], ["FT", "finished"], ["AET", "finished"],
  ["PENS", "finished"], ["Postponed", "postponed"], ["Cancelled", "cancelled"],
  // Suspended is not an upcoming/livable fixture. Treat as postponed for display.
  ["Suspended", "postponed"],
]);
function clock(value) {
  if (integer(value, 0, 200)) return value;
  if (typeof value !== "string" || !/^\d{1,3}(?:\+\d{1,2})?['’]?$/.test(value)) return null;
  const [base, stoppage] = value.match(/\d+/g);
  const n = Number(base) + Number(stoppage ?? 0);
  return integer(n, 0, 200) ? n : null;
}

function fixtureRow(row, map) {
  const home = typeof row?.home_team === "string" ? row.home_team.trim() : "";
  const away = typeof row?.away_team === "string" ? row.away_team.trim() : "";
  if (!Number.isSafeInteger(row?.id) || row.id <= 0 || !name(home) || !name(away) || home === away) return null;
  let status = upstreamStatus.get(row.status);
  if (!status) return null;
  if (status === "live" && row.minute === "HT") status = "halftime";
  const canonical = map.get(teamKey(home) + "/" + teamKey(away));
  const kickoff = time(row.kickoff_utc);
  // Some older baseline rows have names but no official kickoff. Permit known round mapping
  // for display, but require agreement on exact kickoff for archived cross-day coverage.
  const pairs = canonical && (canonical.kickoff === null || canonical.kickoff === kickoff) ? canonical : null;
  const scored = ["live", "halftime", "finished"].includes(status);
  if (scored && (!integer(row.home_score, 0, 99) || !integer(row.away_score, 0, 99))) return null;
  return {
    id: pairs?.id ?? String(row.id), competition: COMPETITION, round: pairs?.round ?? null,
    home: pairs?.home ?? home, away: pairs?.away ?? away, status,
    home_score: scored ? row.home_score : null, away_score: scored ? row.away_score : null,
    kickoff_at: Number.isFinite(time(row.kickoff_utc)) ? row.kickoff_utc : null,
    minute: status === "live" ? clock(row.minute) : status === "halftime" ? 45 : null,
  };
}

function completeCoverage(current, pairs, archive, observed) {
  const canonicalById = new Map([...pairs.values()].filter(Boolean).map((entry) => [entry.id, entry]));
  const byId = new Map(current.map((record) => [record.item.id, record.item]));
  const active = new Set([...byId.values()].filter((m) => ["live", "halftime"].includes(m.status))
    .map((m) => m.round).filter(Number.isInteger));
  const archiveUpdates = [];
  for (const { item, updated } of current) {
    const known = canonicalById.get(item.id);
    if (item.status === "finished" && known && known.kickoff !== null &&
        time(item.kickoff_at) === known.kickoff && Number.isFinite(updated) &&
        updated >= known.kickoff && updated <= observed) {
      archiveUpdates.push({ item, updated });
    }
  }
  if (!active.size) return { matches: [...byId.values()], archiveUpdates };

  // Baseline official finals take precedence; today's provider row takes precedence over
  // prior provider finals; scheduled baseline only fills future rows for current rounds.
  for (const entry of canonicalById.values()) {
    if (!active.has(entry.round)) continue;
    if (entry.baseline?.status === "finished") {
      byId.set(entry.id, entry.baseline);
      continue;
    }
    if (byId.has(entry.id)) continue;
    const saved = archive?.[entry.id];
    if (saved?.item?.id === entry.id && saved.item.round === entry.round &&
        saved.item.status === "finished" && saved.item.home === entry.home && saved.item.away === entry.away &&
        entry.kickoff !== null && time(saved.item.kickoff_at) === entry.kickoff && saved.updated >= entry.kickoff &&
        saved.updated <= observed && integer(saved.item.home_score, 0, 99) && integer(saved.item.away_score, 0, 99)) {
      byId.set(entry.id, saved.item);
    } else if (entry.baseline?.status === "scheduled") byId.set(entry.id, entry.baseline);
  }
  return { matches: [...byId.values()], archiveUpdates };
}

async function download(date, key, fetcher) {
  const res = await fetcher(PROVIDER_ORIGIN + "/api/fixtures/date/" + date, {
    headers: { "X-Api-Key": key, Accept: "application/json" },
    redirect: "error",
    signal: AbortSignal.timeout(8_000),
  });
  if (!res.ok || !res.body) return null;
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let body = "", length = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > 2_000_000) { await reader.cancel(); return null; }
      body += decoder.decode(value, { stream: true });
    }
    const payload = JSON.parse(body + decoder.decode());
    return payload?.success === true && payload.date === date && Array.isArray(payload.data) &&
      payload.data.length <= 3500 ? payload.data : null;
  } finally { reader.releaseLock(); }
}

export async function refresh({ scheduledTime }, env, deps = {}) {
  const now = (deps.now || Date.now)();
  const league = Number(env.SPORTAPI_LEAGUE_ID);
  const season = Number(env.SPORTAPI_SEASON);
  if (env.DEPLOYMENT_STAGE !== "production" || env.LIVE_MODE !== "live" ||
      env.ENABLE_SPORTAPI_INGEST !== "true" || env.LIVE_PROVIDER_ID !== SPORTAPI ||
      !env.SPORTAPI_API_KEY || !integer(league, 1, 1_000_000) || !integer(season, 2026, 2100) ||
      !env.LIVE_SNAPSHOTS || (!deps.reserve && !env.LIVE_BUDGET) ||
      !integer(scheduledTime, now - 40_000, now + 3_000)) return "disabled";
  const dates = activeDates(env.SPORTAPI_WINDOWS_JSON, scheduledTime);
  if (!dates.length || !dates.every((d) => Number(d.slice(0, 4)) === season)) return "outside-window";

  // One Durable Object owns both quotas and the minute lease. Reserve before calling the
  // provider; failures still consume the reservation. A GET never reserves or calls upstream.
  try {
    const input = { minute: Math.floor(scheduledTime / MINUTE), calls: dates.length };
    const reserve = deps.reserve ?? (async (input) => {
      const gate = env.LIVE_BUDGET.get(env.LIVE_BUDGET.idFromName("sportapi-ai-single-account"));
      const reserved = await gate.fetch("https://quota.internal/reserve", {
        method: "POST", body: JSON.stringify(input),
      });
      return reserved.status === 204;
    });
    if (!await reserve(input)) return "limited";

    const fetcher = deps.fetch || fetch;
    const [mapPayload, ...results] = await Promise.all([
      env.LIVE_SNAPSHOTS.get(ROUND_MAP, { type: "json", cacheTtl: 300 }).catch(() => null),
      ...dates.map((d) => download(d, env.SPORTAPI_API_KEY, fetcher)),
    ]);
    if (results.some((result) => !result)) return "upstream-unavailable";
    const pairs = roundPairs(mapPayload, season, now);
    const rows = new Map();
    for (const result of results) for (const row of result) {
      if (row?.league_id !== league) continue;
      const item = fixtureRow(row, pairs);
      if (!item) return "bad-upstream-row";
      const updated = time(row.updated_at);
      const previous = rows.get(item.id);
      if (!previous || (Number.isFinite(updated) && (!Number.isFinite(previous.updated) || updated > previous.updated))) {
        rows.set(item.id, { item, updated });
      }
    }
    const observed = (deps.now || Date.now)();
    // Ignore a stuck invocation or stale-only live feed instead of extending "live" indefinitely.
    if (observed - now > 40_000 || [...rows.values()].some(({ item, updated }) =>
      ["live", "halftime"].includes(item.status) &&
      (!Number.isFinite(updated) || updated < observed - 6 * MINUTE || updated > observed + 15_000))) return "stale-upstream";
    const { matches, archiveUpdates } = completeCoverage([...rows.values()], pairs, deps.archiveLoad?.(season), observed);
    const status = matches.some((m) => m.status === "live" || m.status === "halftime") ? "live" : "idle";
    const data = normalize({ version: 1, source: { id: SPORTAPI, mode: "live" },
      updated_at: new Date(observed).toISOString(), status, matches }, "live", SPORTAPI, observed);
    if (!data) return "bad-snapshot";
    if (archiveUpdates.length) deps.archiveSave?.(season, archiveUpdates);
    await env.LIVE_SNAPSHOTS.put(SNAPSHOT, JSON.stringify(data), { expirationTtl: 300 });
    return "written";
  } catch {
    // Do not log provider payloads, URLs containing tokens, or raw exception metadata.
    return "refresh-unavailable";
  }
}

export function reserveBudget(state, now, input) {
  const currentMinute = Math.floor(now / MINUTE);
  if (!input || !integer(input.minute, currentMinute - 1, currentMinute) ||
      !integer(input.calls, 1, 2) || input.minute <= (state?.lastMinute ?? -1)) return null;
  const day = new Date(now).toISOString().slice(0, 10);
  const month = day.slice(0, 7);
  const dayCount = (state?.day === day ? state.dayCount : 0) + input.calls;
  const monthCount = (state?.month === month ? state.monthCount : 0) + input.calls;
  if (dayCount > LIMITS.day || monthCount > LIMITS.month) return null;
  return { day, month, dayCount, monthCount, lastMinute: input.minute };
}

export class LiveBudget {
  constructor(ctx, env) {
    this.ctx = ctx;
    this.env = env;
    const sql = ctx.storage.sql;
    sql.exec("CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY, state TEXT NOT NULL)");
    sql.exec("CREATE TABLE IF NOT EXISTS finals (season INTEGER NOT NULL, id TEXT NOT NULL, updated INTEGER NOT NULL, item TEXT NOT NULL, PRIMARY KEY (season,id))");
  }
  reserve(input) {
    return this.ctx.storage.transactionSync(() => {
      const sql = this.ctx.storage.sql;
      const row = [...sql.exec("SELECT state FROM budget WHERE id=1")][0];
      const next = reserveBudget(row ? JSON.parse(row.state) : null, Date.now(), input);
      if (next) sql.exec("INSERT OR REPLACE INTO budget (id, state) VALUES (1, ?)", JSON.stringify(next));
      return !!next;
    });
  }
  archiveLoad(season) {
    const rows = this.ctx.storage.sql.exec("SELECT id, updated, item FROM finals WHERE season=? LIMIT 380", season);
    return Object.fromEntries([...rows].map((r) => [r.id, { updated: r.updated, item: JSON.parse(r.item) }]));
  }
  archiveSave(season, updates) {
    const query = "INSERT INTO finals (season,id,updated,item) VALUES (?,?,?,?) " +
      "ON CONFLICT (season,id) DO UPDATE SET updated=excluded.updated,item=excluded.item WHERE excluded.updated > finals.updated";
    this.ctx.storage.transactionSync(() => {
      for (const { item, updated } of updates) {
        this.ctx.storage.sql.exec(query, season, item.id, updated, JSON.stringify(item));
      }
    });
  }
  async fetch(request) {
    if (request.method !== "POST") return new Response(null, { status: 404 });
    const path = new URL(request.url).pathname;
    let input;
    try { input = await request.json(); } catch { return new Response(null, { status: 400 }); }
    if (path === "/reserve") return new Response(null, { status: this.reserve(input) ? 204 : 429 });
    if (path !== "/refresh") return new Response(null, { status: 404 });
    const status = await refresh(input ?? {}, this.env, {
      reserve: (item) => this.reserve(item),
      archiveLoad: (season) => this.archiveLoad(season),
      archiveSave: (season, updates) => this.archiveSave(season, updates),
    });
    return Response.json({ status });
  }
}

export async function scheduled(controller, env) {
  // Workers Free Cron invocations have 10 ms CPU. Keep this a tiny dispatcher and perform
  // validation, transformation and serialization in the SQLite Durable Object instead.
  if (env.DEPLOYMENT_STAGE !== "production" || env.LIVE_MODE !== "live" ||
      env.ENABLE_SPORTAPI_INGEST !== "true" || env.LIVE_PROVIDER_ID !== SPORTAPI || !env.LIVE_BUDGET) return;
  const gate = env.LIVE_BUDGET.get(env.LIVE_BUDGET.idFromName("sportapi-ai-single-account"));
  const response = await gate.fetch("https://quota.internal/refresh", {
    method: "POST", body: JSON.stringify({ scheduledTime: controller.scheduledTime }),
  });
  if (!response.ok) throw new Error("live ingestion dispatcher unavailable");
  const { status } = await response.json();
  if (!["written", "disabled", "outside-window", "limited"].includes(status)) {
    throw new Error("live ingestion " + status);
  }
}

export default { fetch: handle, scheduled };
