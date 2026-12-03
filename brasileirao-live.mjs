const ACTIVE = new Set(["live", "halftime"]);
const STATUS = new Set([...ACTIVE, "scheduled", "finished", "postponed", "cancelled"]);
const MAX_AGE = 3 * 60_000;
const FUTURE_TOLERANCE = 30_000;
const POLL = 30_000;
const IDLE_POLL = 120_000;
const COMPETITION = "serie-a-br";

function time(value) {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value)
    ? Date.parse(value) : NaN;
}

function name(value) {
  return typeof value === "string" && value.trim().length > 0 && value.length <= 90;
}

function teamKey(value) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "");
}

function key(round, home, away) {
  return [round, teamKey(home), teamKey(away)].join(":");
}

function scoring(home, away) {
  return [home, away].every((n) => Number.isInteger(n) && n >= 0 && n <= 99);
}

function field(n) {
  return Number.isInteger(n) && n >= 0;
}

export function endpointURL(value, origin) {
  if (typeof value !== "string" || !value.trim()) return null;
  try {
    const target = new URL(value, origin);
    return target.protocol === "https:" && !target.username && !target.password && !target.search && !target.hash
      && typeof origin === "string" ? target.href : null;
  } catch {
    return null;
  }
}

export function fresh(updated, now) {
  return Number.isFinite(updated) && updated <= now + FUTURE_TOLERANCE && updated >= now - MAX_AGE;
}

export function parseSnapshot(input, now = Date.now()) {
  if (input?.version !== 1 || input.source?.mode !== "live" || !["live", "idle"].includes(input.status)
      || !Array.isArray(input.matches) || input.matches.length > 380) return null;
  const updated = time(input.updated_at);
  if (!fresh(updated, now)) return null;
  const seen = new Set();
  const matches = [];
  for (const item of input.matches) {
    if (item?.competition !== COMPETITION) continue;
    if (!name(item.home) || !name(item.away) || teamKey(item.home) === teamKey(item.away)
        || (item.round !== null && (!Number.isInteger(item.round) || item.round < 1 || item.round > 38))
        || !STATUS.has(item.status)) return null;
    const k = key(item.round, item.home, item.away);
    if (seen.has(k)) return null;
    seen.add(k);
    const hasGoals = scoring(item.home_score, item.away_score);
    const kickoff = time(item.kickoff_at);
    if ((ACTIVE.has(item.status) || item.status === "finished") && !hasGoals) return null;
    if (ACTIVE.has(item.status) && (!Number.isFinite(kickoff) || kickoff < now - 8 * 3_600_000 || kickoff > now + 900_000))
      return null;
    matches.push({ k, round: item.round, home: item.home.trim(), away: item.away.trim(), status: item.status, kickoff,
      home_score: hasGoals ? item.home_score : null, away_score: hasGoals ? item.away_score : null,
      minute: field(item.minute) && item.minute <= 150 ? item.minute : null });
  }
  const active = matches.filter((m) => ACTIVE.has(m.status));
  if ((input.status === "live") !== Boolean(active.length)) return null;
  return { updated, matches, active };
}

export function projectStandings(base, snapshot) {
  if (!snapshot?.active.length || snapshot.active.some(({round}) => round === null) || !Array.isArray(base?.table) || base.table.length !== 20
      || !Array.isArray(base.fixtures)) return null;
  const expected = new Map();
  const rows = new Map();
  const rounds = new Set(snapshot.active.map((m) => m.round));
  for (const row of base.table) {
    if (!name(row.team) || !["points", "played", "wins", "draws", "losses", "gf", "ga"].every((f) => field(row[f]))
        || row.played !== row.wins + row.draws + row.losses) return null;
    const team = teamKey(row.team);
    if (!team || rows.has(team)) return null;
    rows.set(team, { ...row, gd: row.gf - row.ga });
  }
  for (const item of base.fixtures) {
    if (!rounds.has(item.round)) continue;
    if (!name(item.home) || !name(item.away) || !rows.has(teamKey(item.home)) || !rows.has(teamKey(item.away))) return null;
    const k = key(item.round, item.home, item.away);
    if (expected.has(k)) return null;
    expected.set(k, item);
  }
  for (const round of rounds) {
    const fixtures = [...expected.values()].filter((m) => m.round === round);
    if (fixtures.length !== 10 || new Set(fixtures.flatMap((m) => [teamKey(m.home), teamKey(m.away)])).size !== 20)
      return null;
  }
  const actual = snapshot.matches.filter((m) => rounds.has(m.round));
  if (actual.length !== expected.size) return null;
  let changes = 0;
  for (const match of actual) {
    const original = expected.get(match.k);
    if (!original) return null;
    const included = Array.isArray(original.score);
    if (included) {
      if (!scoring(...original.score) || match.status !== "finished"
          || match.home_score !== original.score[0] || match.away_score !== original.score[1]) return null;
      continue;
    }
    if (match.status !== "finished" && !ACTIVE.has(match.status)) continue;
    // Exact local kickoff date guards stale or cross-season snapshots.
    if (!Number.isFinite(match.kickoff)) return null;
    const fields = new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit" })
      .formatToParts(match.kickoff);
    const date = ["year", "month", "day"].map((kind) => fields.find((part) => part.type === kind).value).join("-");
    if (date !== original.date) return null;
    const home = rows.get(teamKey(match.home));
    const away = rows.get(teamKey(match.away));
    for (const [row, gf, ga] of [[home, match.home_score, match.away_score], [away, match.away_score, match.home_score]]) {
      row.played++;
      row.gf += gf;
      row.ga += ga;
      row.gd = row.gf - row.ga;
      if (gf > ga) { row.points += 3; row.wins++; }
      else if (gf === ga) { row.points++; row.draws++; }
      else row.losses++;
    }
    changes++;
  }
  if (!changes) return null;
  return [...rows.values()].sort((a, b) => b.points - a.points || b.wins - a.wins || b.gd - a.gd || b.gf - a.gf
    || (a.team < b.team ? -1 : a.team > b.team ? 1 : 0))
    .map((row, index) => ({ ...row, position: index + 1 }));
}


export function baselineFromFixtureData(input) {
  if (!Array.isArray(input?.matches) || input.matches.length !== 380) return null;
  const fixtures = [];
  const rows = new Map();
  const seen = new Set();
  for (const m of input.matches) {
    if (!name(m.home) || !name(m.away) || teamKey(m.home) === teamKey(m.away) ||
        !Number.isInteger(m.round) || m.round < 1 || m.round > 38) return null;
    const k = key(m.round, m.home, m.away);
    if (seen.has(k)) return null;
    seen.add(k);
    const result = typeof m.score === "string" ? /^\s*(\d+)\s*x\s*(\d+)/.exec(m.score) : null;
    const score = result ? [Number(result[1]), Number(result[2])] : null;
    if (score && !scoring(...score)) return null;
    const parts = typeof m.date === "string" ? /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(m.date) : null;
    const date = parts && parts[3] + "-" + parts[2] + "-" + parts[1];
    fixtures.push({ round: m.round, home: m.home, away: m.away, score, date });
    for (const team of [m.home, m.away]) {
      if (rows.has(teamKey(team)) && rows.get(teamKey(team)).team !== team) return null;
      if (!rows.has(teamKey(team))) rows.set(teamKey(team), { team, played:0, points:0, wins:0, draws:0, losses:0, gf:0, ga:0 });
    }
    if (score) {
      for (const [team, gf, ga] of [[m.home, score[0], score[1]], [m.away, score[1], score[0]]]) {
        const row = rows.get(teamKey(team));
        row.played++;
        row.gf += gf;
        row.ga += ga;
        if (gf > ga) { row.points += 3; row.wins++; }
        else if (gf === ga) { row.points++; row.draws++; }
        else row.losses++;
      }
    }
  }
  if (rows.size !== 20) return null;
  return { table: [...rows.values()], fixtures, complete: fixtures.every((f) => f.score) };
}

export function feedState(body, now = Date.now()) {
  if (body?.version !== 1 || body.source?.mode !== "live" || !["live", "idle"].includes(body.status))
    return { kind: "unavailable", snapshot: null };
  const updated = time(body.updated_at);
  if (Number.isFinite(updated) && updated < now - MAX_AGE) return { kind: "stale", snapshot: null };
  const snapshot = parseSnapshot(body, now);
  return snapshot ? { kind: snapshot.active.length ? "live" : "idle", snapshot,
    seasonEnded: !snapshot.active.length && body.source.id === "official-calendar" && body.reason === "season_ended" }
    : { kind: "unavailable", snapshot: null };
}

export function stateText(kind, { seasonEnded = false } = {}) {
  if (kind === "loading") return "Consultando placares…";
  if (kind === "disabled") return "Fonte de placares ainda não ativada.";
  if (kind === "stale") return "Os placares estão desatualizados. A tabela oficial continua disponível.";
  if (kind === "unavailable") return "Não foi possível consultar os placares agora. Tente novamente em instantes.";
  if (kind === "idle") return seasonEnded ? "Temporada 2026 encerrada. Sem jogos ao vivo neste momento." : "Sem jogos ao vivo neste momento.";
  return "";
}

const localTime = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });

function element(doc, tag, value) {
  const node = doc.createElement(tag);
  if (value !== undefined) node.textContent = value;
  return node;
}

function render(panel, baseline, snapshot) {
  if (!snapshot?.active.length) {
    panel.hidden = true;
    return;
  }
  const doc = panel.ownerDocument;
  const scores = panel.querySelector("[data-live-scores]");
  const standings = panel.querySelector("[data-live-standings]");
  const unavailable = panel.querySelector("[data-live-standings-unavailable]");
  const updated = panel.querySelector("[data-live-updated]");
  const scoreKey = JSON.stringify(snapshot.active.map(({ k, home_score, away_score, minute, status }) =>
    [k, home_score, away_score, minute, status]));
  if (scores.dataset.snapshot !== scoreKey) {
    scores.replaceChildren(...snapshot.active.map((m) => {
      const li = element(doc, "li");
      const stage = m.status === "halftime" ? "Intervalo" : m.minute === null ? "Em andamento" : m.minute + " min";
      const badge = element(doc, "span", m.round === null ? stage : "Rodada " + m.round + " · " + stage);
      badge.className = "br-ao-vivo-badge";
      const home = element(doc, "strong", m.home);
      home.className = "br-live-home";
      const score = element(doc, "b", m.home_score + " × " + m.away_score);
      score.className = "br-live-score";
      const away = element(doc, "strong", m.away);
      away.className = "br-live-away";
      li.append(badge, home, score, away);
      return li;
    }));
    scores.dataset.snapshot = scoreKey;
  }
  const rows = projectStandings(baseline, snapshot);
  standings.hidden = !rows;
  unavailable.hidden = Boolean(rows);
  if (rows) {
    const tbody = standings.querySelector("tbody");
    const rowKey = JSON.stringify(rows.map(({ team, points, played, wins, draws, losses, gd }) => [team, points, played, wins, draws, losses, gd]));
    if (tbody.dataset.snapshot !== rowKey) {
      tbody.replaceChildren(...rows.map((row) => {
        const tr = element(doc, "tr");
        const team = element(doc, "th", row.team);
        team.scope = "row";
        tr.append(element(doc, "td", row.position), team, ...[row.points, row.played, row.wins, row.draws, row.losses, row.gd]
          .map((value) => element(doc, "td", value)));
        return tr;
      }));
      tbody.dataset.snapshot = rowKey;
    }
  }
  updated.dateTime = new Date(snapshot.updated).toISOString();
  updated.textContent = "Atualizado às " + localTime.format(snapshot.updated) + " (Brasília)";
  panel.hidden = false;
}

export function install(panel, { fetcher = globalThis.fetch, now = Date.now, origin = globalThis.location?.origin,
  schedule = globalThis.setTimeout, cancel = globalThis.clearTimeout, onState = () => {}, resolveBaseline = null } = {}) {
  const endpoint = endpointURL(panel?.dataset.liveEndpoint, origin);
  if (!endpoint || !panel.ownerDocument || typeof fetcher !== "function") return null;
  const doc = panel.ownerDocument;
  let base = null;
  try { base = JSON.parse(panel.querySelector("[data-live-baseline]")?.textContent); } catch {}
  let current = null;
  let state = "loading";
  let seasonEnded = false;
  let loadingBase = false;
  let timer;
  let recovery = 0;
  let pending = false;
  let stopped = false;

  function draw() {
    const snapshot = current && fresh(current.updated, now()) ? current : null;
    const displayState = current && !snapshot ? "stale" : state;
    render(panel, base, snapshot);
    onState(displayState, { seasonEnded: displayState === "idle" && seasonEnded });
    if (snapshot?.active.length && !base && !loadingBase && resolveBaseline) {
      loadingBase = true;
      void Promise.resolve().then(resolveBaseline).then((result) => {
        if (result) base = result;
        if (!stopped && base) draw();
      }).catch(() => {}).finally(() => { loadingBase = false; });
    }
  }

  function next(delay) {
    cancel(timer);
    if (!stopped && !doc.hidden) timer = schedule(refresh, delay);
  }

  async function refresh() {
    cancel(timer);
    if (stopped || doc.hidden || pending) return;
    draw();
    pending = true;
    let delay = POLL;
    const controller = new AbortController();
    const timeout = schedule(() => controller.abort(), 6_000);
    try {
      const res = await fetcher(endpoint, { method: "GET", credentials: "omit", referrerPolicy: "no-referrer",
        headers: { Accept: "application/json" }, redirect: "error", signal: controller.signal });
      if (!res.ok) throw new Error("feed unavailable");
      const body = await res.json();
      const { kind, snapshot: candidate, seasonEnded: ended } = feedState(body, now());
      // Delayed cache responses must not replace newer data already shown.
      if (!candidate || !current || candidate.updated >= current.updated) {
        current = candidate;
        state = kind;
        seasonEnded = Boolean(ended);
      }
      recovery = 0;
      if (!current?.active.length) delay = IDLE_POLL;
    } catch {
      recovery++;
      if (!current) state = "unavailable";
      delay = Math.min(POLL * 2 ** Math.min(recovery, 3), IDLE_POLL);
    } finally {
      cancel(timeout);
      pending = false;
      if (!stopped) {
        draw();
        const expiry = current?.active.length ? current.updated + MAX_AGE - now() + 1 : Infinity;
        next(expiry > 0 ? Math.min(delay, expiry) : delay);
      }
    }
  }

  function visibility() {
    if (doc.hidden) cancel(timer);
    else {
      draw();
      void refresh();
    }
  }
  function stop() {
    stopped = true;
    cancel(timer);
    doc.removeEventListener("visibilitychange", visibility);
  }
  doc.addEventListener("visibilitychange", visibility);
  void refresh();
  return { refresh, stop };
}

