import { baselineFromFixtureData, install, stateText } from "./brasileirao-live.mjs?v=f1eebadb81a0";

// Explicit, fail-closed mode: enable only after the 2027 calendar and baseline are ready.
const LIVE_MODE = "preseason";
// Public, normalized Worker. Never place credentials here.
const WORKER_URL = "https://brasileirao-rodadas-sportapi.landimdb.workers.dev/api/brasileirao/live";
const root = document.querySelector("[data-ao-vivo]");
const status = document.getElementById("ao-vivo-empty");
if (root && status) {
  status.textContent = LIVE_MODE === "preseason"
    ? "Pré-temporada 2027. Início previsto para 27/01; consultas aos placares pausadas enquanto aguardamos os horários oficiais."
    : stateText(LIVE_MODE === "live" && WORKER_URL ? "loading" : "disabled");
}
// During preseason neither the dedicated page nor homepage creates a polling controller.
if (root && LIVE_MODE === "live" && WORKER_URL) {
  const wrap = document.createElement("div");
  wrap.className = "br-shell br-ao-vivo-panel";
  wrap.dataset.liveEndpoint = WORKER_URL;
  wrap.hidden = true;
  wrap.innerHTML = '<p class="br-kicker">Ao vivo</p><h2>Placares em andamento</h2>'
    + '<time data-live-updated class="br-ao-vivo-status"></time>'
    + '<ul data-live-scores class="br-ao-vivo-list" aria-live="polite" aria-atomic="false"></ul>'
    + '<details class="br-ao-vivo-standings" data-live-standings hidden><summary>Ver classificação provisória</summary>'
    + '<p>Projeção com os placares em andamento. A classificação oficial só muda com resultados consolidados.</p>'
    + '<div class="br-table-wrap" role="region" aria-label="Classificação provisória" tabindex="0"><table class="br-table">'
    + '<thead><tr><th scope="col">Pos.</th><th scope="col">Time</th><th scope="col">Pts</th><th scope="col">J</th>'
    + '<th scope="col">V</th><th scope="col">E</th><th scope="col">D</th><th scope="col">SG</th></tr></thead><tbody></tbody>'
    + '</table></div></details>'
    + '<p data-live-standings-unavailable hidden>Classificação provisória indisponível: o feed não trouxe todos os dados necessários.</p>';
  root.append(wrap);

  let pendingBase;
  let seasonEnded = false;
  let latest = "loading";
  const homeSection = root.closest("[data-live-home]");
  function showStatus() {
    if (status) status.textContent = stateText(latest, { seasonEnded });
    if (homeSection) homeSection.hidden = latest !== "live";
  }

  // Read an existing first-party file; no provider credentials or paid API calls.
  async function resolveBaseline() {
    if (!pendingBase) {
      pendingBase = fetch(new URL("./data/serie_a_2026.json", import.meta.url), {
        credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(6_000),
      }).then(async (response) => response.ok ? baselineFromFixtureData(await response.json()) : null)
        .catch(() => null)
        .then((result) => {
          if (!result) pendingBase = null;
          showStatus();
          return result;
        });
    }
    return pendingBase;
  }

  const controller = install(wrap, { resolveBaseline, onState(state, details) {
    latest = state;
    seasonEnded = details.seasonEnded;
    showStatus();
  } });
  if (!controller) {
    latest = "unavailable";
    showStatus();
  }
}
