(() => {
  const WORKER_URL =
    (typeof window !== "undefined" && window.BR_LIVE_URL) ||
    "https://brasileirao-live.landimdb.workers.dev/";
  const POLL_MS = 30_000;

  const root = document.querySelector("[data-ao-vivo]");
  if (!root) return;

  const title = document.createElement("p");
  title.className = "br-kicker";
  title.textContent = "Ao vivo";

  const heading = document.createElement("h2");
  heading.textContent = "Placares em andamento";

  const status = document.createElement("p");
  status.className = "br-ao-vivo-status";
  status.setAttribute("aria-live", "polite");

  const list = document.createElement("ul");
  list.className = "br-ao-vivo-list";

  const wrap = document.createElement("div");
  wrap.className = "br-shell br-ao-vivo-panel";
  wrap.hidden = true;
  wrap.append(title, heading, status, list);
  root.append(wrap);

  let timer = null;
  let inFlight = false;

  const isLive = (m) => m && (m.status === "live" || m.status === "halftime");

  function render(matches, meta) {
    const live = (matches || []).filter(isLive);
    list.textContent = "";
    if (meta && meta.status === "not_configured") {
      wrap.hidden = true;
      return;
    }
    if (!live.length) {
      wrap.hidden = true;
      status.textContent = "Sem jogos ao vivo agora.";
      return;
    }
    wrap.hidden = false;
    status.textContent = `${live.length} jogo${live.length > 1 ? "s" : ""} ao vivo · atualiza a cada 30s`;
    for (const m of live) {
      const li = document.createElement("li");
      const badge = document.createElement("span");
      badge.className = "br-ao-vivo-badge";
      badge.textContent =
        m.status === "halftime"
          ? "INTERVALO"
          : m.minute != null
            ? `${m.minute}'`
            : "Ao vivo";

      const home = document.createElement("strong");
      home.textContent = m.home || "—";
      const score = document.createElement("b");
      score.textContent = `${m.homeScore ?? "–"} × ${m.awayScore ?? "–"}`;
      const away = document.createElement("strong");
      away.textContent = m.away || "—";

      li.append(badge, home, score, away);
      list.append(li);
    }
  }

  async function tick() {
    if (document.hidden || inFlight) return;
    inFlight = true;
    try {
      const res = await fetch(WORKER_URL, {
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      render(data.matches || [], data);
    } catch (err) {
      if (!list.children.length) wrap.hidden = true;
      console.warn("[ao-vivo]", err);
    } finally {
      inFlight = false;
    }
  }

  function start() {
    tick();
    if (timer) clearInterval(timer);
    timer = setInterval(tick, POLL_MS);
  }

  function stop() {
    if (timer) clearInterval(timer);
    timer = null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
    else start();
  });

  start();
})();
