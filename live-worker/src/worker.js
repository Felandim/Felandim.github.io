/**
 * Cloudflare Worker: Brasileirao live scores proxy (API-Football).
 * Secret: API_FOOTBALL_KEY (wrangler secret put)
 * Cache: ~180s via caches.default + Cache-Control
 */
const DEFAULT_LEAGUE = "71"; // Brazil Serie A (API-Football)
const DEFAULT_CACHE = 180;

function allowedOrigins(env) {
  return String(env.ALLOWED_ORIGINS || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

function corsHeaders(origin, env) {
  const allowed = allowedOrigins(env);
  const ok = origin && allowed.includes(origin) ? origin : allowed[0] || "";
  return {
    "Access-Control-Allow-Origin": ok,
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

function jsonResponse(body, status, origin, env, cacheSeconds) {
  const headers = {
    "content-type": "application/json; charset=utf-8",
    "cache-control": `public, max-age=${cacheSeconds}`,
    ...corsHeaders(origin, env),
  };
  return new Response(JSON.stringify(body), { status, headers });
}

function mapStatus(short, long) {
  const s = String(short || "").toUpperCase();
  if (s === "1H" || s === "2H" || s === "ET" || s === "BT" || s === "P" || s === "LIVE") return "live";
  if (s === "HT") return "halftime";
  if (s === "FT" || s === "AET" || s === "PEN") return "finished";
  if (s === "NS" || s === "TBD") return "scheduled";
  if (s === "PST") return "postponed";
  if (s === "CANC") return "cancelled";
  if (s === "SUSP" || s === "INT") return "suspended";
  const longLower = String(long || "").toLowerCase();
  if (longLower.includes("half") || longLower.includes("progress")) return "live";
  return String(short || "unknown").toLowerCase();
}

function normalizeFixture(fx) {
  const teams = fx.teams || {};
  const goals = fx.goals || {};
  const status = fx.fixture?.status || {};
  const elapsed = status.elapsed;
  return {
    home: teams.home?.name || null,
    away: teams.away?.name || null,
    homeScore: Number.isFinite(goals.home) ? goals.home : goals.home === 0 ? 0 : null,
    awayScore: Number.isFinite(goals.away) ? goals.away : goals.away === 0 ? 0 : null,
    minute: Number.isFinite(elapsed) ? elapsed : null,
    status: mapStatus(status.short, status.long),
    kickoff: fx.fixture?.date || null,
    id: fx.fixture?.id || null,
  };
}

async function fetchLive(env, leagueId) {
  const url = `https://v3.football.api-sports.io/fixtures?live=${encodeURIComponent(leagueId)}`;
  const res = await fetch(url, {
    headers: {
      "x-apisports-key": env.API_FOOTBALL_KEY,
      Accept: "application/json",
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`upstream ${res.status}: ${text.slice(0, 200)}`);
  }
  const data = await res.json();
  const list = Array.isArray(data.response) ? data.response : [];
  return list.map(normalizeFixture);
}

async function fetchFixturesByDate(env, leagueId, date) {
  // Used for smoke tests when season has no live games.
  const url = `https://v3.football.api-sports.io/fixtures?league=${encodeURIComponent(leagueId)}&date=${encodeURIComponent(date)}&season=2026`;
  const res = await fetch(url, {
    headers: {
      "x-apisports-key": env.API_FOOTBALL_KEY,
      Accept: "application/json",
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`upstream ${res.status}: ${text.slice(0, 200)}`);
  }
  const data = await res.json();
  const list = Array.isArray(data.response) ? data.response : [];
  return list.map(normalizeFixture);
}

export default {
  async fetch(request, env, ctx) {
    const origin = request.headers.get("Origin") || "";
    const url = new URL(request.url);
    const cacheSeconds = Number(env.CACHE_SECONDS) || DEFAULT_CACHE;
    const leagueId = env.LEAGUE_ID || DEFAULT_LEAGUE;

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(origin, env) });
    }
    if (request.method !== "GET") {
      return jsonResponse({ error: "method_not_allowed", matches: [] }, 405, origin, env, 0);
    }

    // Health / empty-friendly default path
    const mode = url.searchParams.get("mode") || "live"; // live | date
    const date = url.searchParams.get("date"); // YYYY-MM-DD when mode=date

    if (!env.API_FOOTBALL_KEY) {
      return jsonResponse(
        { error: "missing_api_key", matches: [], status: "not_configured", updatedAt: new Date().toISOString() },
        200,
        origin,
        env,
        60
      );
    }

    const cache = caches.default;
    const cacheKey = new Request(
      `https://brasileirao-live.cache/v1?mode=${mode}&date=${date || ""}&league=${leagueId}`,
      { method: "GET" }
    );

    if (mode === "live") {
      let cached = await cache.match(cacheKey);
      if (cached) {
        // Re-apply CORS for this origin on cached body
        const body = await cached.text();
        return new Response(body, {
          status: 200,
          headers: {
            "content-type": "application/json; charset=utf-8",
            "cache-control": `public, max-age=${cacheSeconds}`,
            "x-cache": "HIT",
            ...corsHeaders(origin, env),
          },
        });
      }
    }

    try {
      let matches;
      if (mode === "date" && date) {
        matches = await fetchFixturesByDate(env, leagueId, date);
      } else {
        matches = await fetchLive(env, leagueId);
      }
      const payload = {
        matches,
        leagueId: Number(leagueId),
        mode: mode === "date" ? "date" : "live",
        updatedAt: new Date().toISOString(),
      };
      const response = jsonResponse(payload, 200, origin, env, cacheSeconds);
      if (mode === "live") {
        ctx.waitUntil(cache.put(cacheKey, response.clone()));
      }
      return response;
    } catch (err) {
      return jsonResponse(
        {
          error: "upstream_error",
          message: String(err?.message || err),
          matches: [],
          updatedAt: new Date().toISOString(),
        },
        502,
        origin,
        env,
        0
      );
    }
  },
};
