(() => {
  const script = document.currentScript;
  const dataUrl = new URL("data/brasileirao_2026_insights.json", script?.src?.replace(/brasileirao\.js(?:\?.*)?$/, "") || document.baseURI);
  let insightsPromise;

  const loadInsights = () => insightsPromise ||= fetch(dataUrl).then(response => {
    if (!response.ok) throw new Error("Não foi possível carregar os dados do campeonato.");
    return response.json();
  });

  const slugify = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const safe = value => String(value ?? "").replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));

  const teamLogoIds = {
    "Athletico-PR": 10273, "Atlético-MG": 10272, "Bahia": 7877, "Botafogo": 8517,
    "Bragantino": 109705, "Chapecoense": 197693, "Corinthians": 9808, "Coritiba": 9767,
    "Cruzeiro": 9781, "Flamengo": 9770, "Fluminense": 9863, "Grêmio": 9769,
    "Internacional": 8702, "Mirassol": 163782, "Palmeiras": 10283, "Remo": 1626,
    "Santos": 8514, "São Paulo": 10277, "Vasco": 10276, "Vitória": 7733,
  };
  const teamLogoUrl = team => `https://images.fotmob.com/image_resources/logo/teamlogo/${teamLogoIds[team]}.png`;
  const teamBadge = (team, variant = "inline") => `<span class="br-team-with-badge br-team-with-badge-${variant}"><img class="br-team-badge" src="${teamLogoUrl(team)}" alt="" aria-hidden="true" width="48" height="48" loading="lazy" decoding="async"><span>${safe(team)}</span></span>`;

  function initMobileNavigation() {
    document.querySelectorAll(".br-header .br-nav").forEach((headerNav, index) => {
      const nav = headerNav.querySelector("nav");
      if (!nav || headerNav.dataset.mobileNavEnhanced === "true") return;

      headerNav.dataset.mobileNavEnhanced = "true";
      headerNav.classList.add("br-nav-enhanced");
      nav.id ||= `br-primary-nav-${index + 1}`;

      const toggle = document.createElement("button");
      toggle.className = "br-nav-toggle";
      toggle.type = "button";
      toggle.setAttribute("aria-controls", nav.id);
      toggle.setAttribute("aria-expanded", "false");
      toggle.innerHTML = '<span>Menu</span><span class="br-nav-toggle-icon" aria-hidden="true"></span>';
      headerNav.insertBefore(toggle, nav);

      const close = (restoreFocus = false) => {
        toggle.setAttribute("aria-expanded", "false");
        nav.removeAttribute("data-open");
        if (restoreFocus) toggle.focus();
      };

      toggle.addEventListener("click", () => {
        const opening = toggle.getAttribute("aria-expanded") !== "true";
        toggle.setAttribute("aria-expanded", String(opening));
        nav.toggleAttribute("data-open", opening);
      });
      nav.addEventListener("click", event => {
        if (event.target.closest("a")) close();
      });
      headerNav.addEventListener("keydown", event => {
        if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
          event.preventDefault();
          close(true);
        }
      });
      matchMedia("(min-width: 721px)").addEventListener("change", event => {
        if (event.matches) close();
      });
    });
  }

  initMobileNavigation();

  function initUpcomingRelativeDates() {
    const formatter = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Sao_Paulo",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    });
    const dateParts = Object.fromEntries(
      formatter.formatToParts(new Date()).filter(part => part.type !== "literal").map(part => [part.type, Number(part.value)])
    );
    const today = Date.UTC(dateParts.year, dateParts.month - 1, dateParts.day);

    document.querySelectorAll("[data-upcoming-fixture] time[datetime]").forEach(time => {
      const isoDate = time.getAttribute("datetime")?.slice(0, 10);
      if (!isoDate) return;
      const [year, month, day] = isoDate.split("-").map(Number);
      const daysAway = Math.round((Date.UTC(year, month - 1, day) - today) / 86400000);
      const relativeLabel = daysAway === 0 ? "Hoje" : daysAway === 1 ? "Amanhã" : "";
      if (!relativeLabel) return;

      const label = document.createElement("em");
      label.className = "br-upcoming-relative";
      label.textContent = relativeLabel;
      time.prepend(label);
    });
  }

  initUpcomingRelativeDates();


  const standingsTooltipLabels = {
    "Pts": "Pontos",
    "J": "Jogos disputados",
    "V": "Vitórias",
    "E": "Empates",
    "D": "Derrotas",
    "SG": "Saldo de gols",
  };

  function initStandingsTooltips() {
    const headers = [...document.querySelectorAll("[data-standings-table] thead th")];
    const triggers = headers.filter(header => standingsTooltipLabels[header.textContent.trim()]);
    if (!triggers.length) return;

    const bubble = document.createElement("div");
    bubble.className = "br-tooltip-bubble";
    bubble.setAttribute("role", "tooltip");
    bubble.hidden = true;
    document.body.append(bubble);

    const hide = () => {
      bubble.hidden = true;
      bubble.textContent = "";
    };

    const show = trigger => {
      const label = trigger.dataset.tooltip;
      if (!label) return;
      bubble.textContent = label;
      bubble.hidden = false;
      const rect = trigger.getBoundingClientRect();
      const bubbleRect = bubble.getBoundingClientRect();
      const left = Math.max(8, Math.min(window.innerWidth - bubbleRect.width - 8, rect.left + rect.width / 2 - bubbleRect.width / 2));
      const preferredTop = rect.bottom + 8;
      const top = preferredTop + bubbleRect.height <= window.innerHeight - 8
        ? preferredTop
        : Math.max(8, rect.top - bubbleRect.height - 8);
      bubble.style.left = `${left}px`;
      bubble.style.top = `${top}px`;
    };

    triggers.forEach(trigger => {
      const label = standingsTooltipLabels[trigger.textContent.trim()];
      trigger.classList.add("br-tooltip-trigger");
      trigger.tabIndex = 0;
      trigger.dataset.tooltip = label;
      trigger.setAttribute("aria-label", `${trigger.textContent.trim()}: ${label}`);
      trigger.addEventListener("pointerenter", () => show(trigger));
      trigger.addEventListener("pointerleave", hide);
      trigger.addEventListener("focus", () => show(trigger));
      trigger.addEventListener("blur", hide);
      trigger.addEventListener("keydown", event => {
        if (event.key === "Escape") {
          hide();
          trigger.blur();
        }
      });
    });

    window.addEventListener("scroll", hide, { passive: true });
    window.addEventListener("resize", hide);
  }

  initStandingsTooltips();


  const normalizeTeamSearch = value => value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("pt-BR")
    .trim();

  function initTeamFinders() {
    document.querySelectorAll("[data-team-finder]").forEach(finder => {
      const input = finder.querySelector("[data-team-search]");
      const clear = finder.querySelector("[data-team-search-clear]");
      const list = document.getElementById(finder.dataset.teamList);
      const empty = document.getElementById(finder.dataset.teamEmpty);
      const status = document.getElementById(input?.getAttribute("aria-describedby"));
      if (!input || !clear || !list || !empty || !status) return;

      const teams = [...list.querySelectorAll(".br-team-chip")];
      const visibleTeams = () => teams.filter(team => !team.hidden);
      const update = () => {
        const query = normalizeTeamSearch(input.value);
        let visible = 0;
        teams.forEach(team => {
          const matches = !query || normalizeTeamSearch(team.textContent).includes(query);
          team.hidden = !matches;
          if (matches) visible += 1;
        });
        clear.hidden = !query;
        empty.hidden = visible !== 0;
        status.textContent = query
          ? `${visible} ${visible === 1 ? "time encontrado" : "times encontrados"}.`
          : `${teams.length} times disponíveis.`;
      };

      finder.hidden = false;
      input.addEventListener("input", update);
      input.addEventListener("keydown", event => {
        if (event.key === "Escape" && input.value) {
          input.value = "";
          update();
        } else if (event.key === "ArrowDown") {
          const first = visibleTeams()[0];
          if (first) {
            event.preventDefault();
            first.focus();
          }
        } else if (event.key === "Enter") {
          const [only, extra] = visibleTeams();
          if (only && !extra) {
            event.preventDefault();
            status.textContent = `Abrindo ${only.textContent.trim()}…`;
            location.assign(only.href);
          }
        }
      });
      list.addEventListener("keydown", event => {
        if (event.key === "ArrowUp" && event.target === visibleTeams()[0]) {
          event.preventDefault();
          input.focus();
        }
      });
      clear.addEventListener("click", () => {
        input.value = "";
        update();
        input.focus();
      });
      update();
    });
  }

  initTeamFinders();

  const roundResumeStorageKey = "brasileirao:last-visited-round";

  function rememberCurrentRound() {
    const match = location.pathname.match(/\/rodadas\/rodada-(\d+)\.html$/);
    const round = Number(match?.[1]);
    if (!Number.isInteger(round) || round < 1 || round > 38) return;

    try {
      localStorage.setItem(roundResumeStorageKey, String(round));
    } catch (_) {
      // Storage may be unavailable in private browsing; navigation still works normally.
    }
  }

  function getLastVisitedRound(minimum, maximum) {
    try {
      const round = Number(localStorage.getItem(roundResumeStorageKey));
      return Number.isInteger(round) && round >= minimum && round <= maximum ? round : null;
    } catch (_) {
      return null;
    }
  }

  rememberCurrentRound();

  function initRoundJumps() {
    document.querySelectorAll("[data-round-jump]").forEach(form => {
      const input = form.querySelector("[data-round-jump-input]");
      const status = document.getElementById(input?.getAttribute("aria-describedby"));
      if (!input || !status) return;

      form.hidden = false;
      const minimum = Number(input.min);
      const maximum = Number(input.max);
      const lastVisitedRound = getLastVisitedRound(minimum, maximum);
      if (lastVisitedRound) {
        const resume = document.createElement("a");
        resume.className = "br-round-resume";
        resume.dataset.roundResume = "";
        resume.href = new URL(`${form.dataset.roundPrefix}rodada-${lastVisitedRound}.html`, document.baseURI).href;
        resume.setAttribute("aria-label", `Continuar na rodada ${lastVisitedRound}, última rodada visitada`);
        resume.innerHTML = `<span><small>Última rodada visitada</small><strong>Continuar na rodada ${lastVisitedRound}</strong></span><b aria-hidden="true">→</b>`;
        form.after(resume);
      }
      form.addEventListener("submit", event => {
        event.preventDefault();
        const round = Number(input.value);
        if (!Number.isInteger(round) || round < minimum || round > maximum) {
          input.setAttribute("aria-invalid", "true");
          status.textContent = `Escolha uma rodada entre ${minimum} e ${maximum}.`;
          input.focus();
          return;
        }

        input.removeAttribute("aria-invalid");
        status.textContent = `Abrindo a rodada ${round}…`;
        location.assign(new URL(`${form.dataset.roundPrefix}rodada-${round}.html`, document.baseURI).href);
      });
      input.addEventListener("input", () => {
        input.removeAttribute("aria-invalid");
        status.textContent = "";
      });
    });
  }

  initRoundJumps();

  function initScrollableTables() {
    document.querySelectorAll(".br-table-wrap").forEach((wrapper, index) => {
      const table = wrapper.querySelector("table");
      if (!table || wrapper.dataset.scrollEnhanced === "true") return;
      wrapper.dataset.scrollEnhanced = "true";
      wrapper.tabIndex = 0;
      wrapper.setAttribute("role", "region");

      const label = table.hasAttribute("data-standings-table")
        ? "Classificação com rolagem horizontal"
        : table.hasAttribute("data-scorer-table")
          ? "Artilharia com rolagem horizontal"
          : "Tabela com rolagem horizontal";
      wrapper.setAttribute("aria-label", label);

      const tools = document.createElement("div");
      tools.className = "br-table-scroll-tools";
      tools.dataset.tableScrollTools = "";
      tools.hidden = true;
      tools.innerHTML = `<p><strong>Mais colunas</strong><span>Use os botões ou as setas do teclado.</span></p><div><button type="button" data-table-scroll-previous aria-label="Ver colunas anteriores">← Voltar</button><button type="button" data-table-scroll-next aria-label="Ver próximas colunas">Avançar →</button></div>`;
      wrapper.before(tools);

      const previous = tools.querySelector("[data-table-scroll-previous]");
      const next = tools.querySelector("[data-table-scroll-next]");
      const update = () => {
        const maxScroll = Math.max(0, wrapper.scrollWidth - wrapper.clientWidth);
        const scrollable = maxScroll > 2;
        const atStart = wrapper.scrollLeft <= 2;
        const atEnd = wrapper.scrollLeft >= maxScroll - 2;
        tools.hidden = !scrollable;
        wrapper.classList.toggle("is-scrollable", scrollable);
        wrapper.classList.toggle("at-scroll-start", atStart);
        wrapper.classList.toggle("at-scroll-end", atEnd);
        previous.disabled = !scrollable || atStart;
        next.disabled = !scrollable || atEnd;
      };
      const move = direction => {
        const distance = Math.max(240, Math.round(wrapper.clientWidth * .75));
        wrapper.scrollBy({
          left: distance * direction,
          behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        });
      };

      previous.addEventListener("click", () => move(-1));
      next.addEventListener("click", () => move(1));
      wrapper.addEventListener("scroll", update, { passive: true });
      if ("ResizeObserver" in window) new ResizeObserver(update).observe(wrapper);
      else window.addEventListener("resize", update, { passive: true });
      requestAnimationFrame(update);
    });
  }

  initScrollableTables();

  function positionMovement(row, previousRows) {
    if (!previousRows) {
      return '<span class="br-position-movement is-unavailable" aria-label="Primeira rodada; sem comparação anterior">—</span>';
    }

    const previous = previousRows.find(item => item.team === row.team);
    if (!previous) {
      return '<span class="br-position-movement is-unavailable" aria-label="Sem comparação com a rodada anterior">—</span>';
    }

    const places = previous.position - row.position;
    if (places > 0) {
      return `<span class="br-position-movement is-up" aria-label="Subiu ${places} ${places === 1 ? "posição" : "posições"}">↑ ${places}</span>`;
    }
    if (places < 0) {
      const dropped = Math.abs(places);
      return `<span class="br-position-movement is-down" aria-label="Caiu ${dropped} ${dropped === 1 ? "posição" : "posições"}">↓ ${dropped}</span>`;
    }
    return '<span class="br-position-movement is-steady" aria-label="Manteve a posição">•</span>';
  }

  function standingsRows(rows, previousRows) {
    return rows.map(row => {
      const zone = row.position <= 4 ? "g4" : row.position >= 17 ? "z4" : "";
      return `<tr class="${zone}"><td><span class="br-position-stack"><span class="br-pos ${zone}">${row.position}</span>${positionMovement(row, previousRows)}</span></td><th scope="row"><a href="times/${slugify(row.team)}.html">${teamBadge(row.team, "table")}</a></th><td>${row.points}</td><td>${row.played}</td><td>${row.wins}</td><td>${row.draws}</td><td>${row.losses}</td><td>${row.gd > 0 ? "+" : ""}${row.gd}</td></tr>`;
    }).join("");
  }

  function multiChart(rows, snapshots, round, focusedTeam = "") {
    const selected = rows.slice(0, 8);
    const focusedRow = focusedTeam && rows.find(row => slugify(row.team) === focusedTeam);
    if (focusedRow && !selected.some(row => row.team === focusedRow.team)) {
      selected.splice(selected.length - 1, 1, focusedRow);
    }
    const width = 760, height = 430, left = 48, right = 30, top = 32, bottom = 56;
    const colors = ["#dfff00", "#ff654d", "#71c7ff", "#f4aeff", "#ffffff", "#ffc857", "#79e6b0", "#a99cff"];
    const pointsFor = team => snapshots.slice(0, round).map((snapshot, index) => {
      const row = snapshot.table.find(item => item.team === team);
      const x = left + index * (width - left - right) / Math.max(round - 1, 1);
      const y = top + (row.position - 1) * (height - top - bottom) / 19;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(" ");
    const lines = selected.map((row, index) => {
      const isFocused = slugify(row.team) === focusedTeam;
      return `<polyline${isFocused ? ' class="is-team-focused"' : ""} data-chart-team="${slugify(row.team)}" points="${pointsFor(row.team)}" stroke="${colors[index]}"/><text x="${width - right + 4}" y="${top + (row.position - 1) * (height - top - bottom) / 19 + 4}" fill="${colors[index]}">${row.position}</text>`;
    }).join("");
    const guides = [1, 5, 10, 15, 20].map(position => {
      const y = top + (position - 1) * (height - top - bottom) / 19;
      return `<line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}"/><text x="8" y="${y + 4}">${position}º</text>`;
    }).join("");
    const legend = selected.map((row, index) => {
      const isFocused = slugify(row.team) === focusedTeam;
      return `<li data-chart-team="${slugify(row.team)}"${isFocused ? ' class="is-team-focused" aria-current="true"' : ""}><i style="--legend:${colors[index]}"></i>${teamBadge(row.team, "legend")}${isFocused ? '<small>Destacado</small>' : ""}</li>`;
    }).join("");
    return `<svg class="br-multi-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Evolução dos oito primeiros times até a rodada ${round}">${guides}${lines}</svg><ul class="br-chart-legend">${legend}</ul>`;
  }

  const hasRoundOption = (select, value) => [...select.options].some(option => option.value === value);
  const restoreRoundFromUrl = (select, fallback) => {
    const requested = new URL(location.href).searchParams.get("rodada");
    select.value = requested && hasRoundOption(select, requested) ? requested : fallback;
  };
  const pushRoundToUrl = select => {
    const url = new URL(location.href);
    url.searchParams.set("rodada", select.value);
    history.pushState({ rodada: select.value }, "", url);
  };

  function initRoundStepper(select) {
    const control = select.closest(".br-control");
    if (!control || control.querySelector("[data-round-stepper]")) return;

    const navigation = document.createElement("nav");
    navigation.className = "br-round-stepper";
    navigation.dataset.roundStepper = "";
    navigation.setAttribute("aria-label", "Navegação entre rodadas");
    navigation.innerHTML = '<button type="button" data-round-previous>← Anterior</button><button type="button" data-round-current class="br-round-current">Rodada atual</button><button type="button" data-round-next>Próxima →</button>';
    control.append(navigation);

    const previous = navigation.querySelector("[data-round-previous]");
    const current = navigation.querySelector("[data-round-current]");
    const next = navigation.querySelector("[data-round-next]");
    const sync = () => {
      const index = select.selectedIndex;
      const previousOption = select.options[index - 1];
      const nextOption = select.options[index + 1];
      const currentOption = select.options[select.options.length - 1];
      previous.disabled = !previousOption;
      next.disabled = !nextOption;
      current.hidden = !currentOption || select.value === currentOption.value;
      previous.setAttribute("aria-label", previousOption ? `Ir para ${previousOption.textContent}` : "Não há rodada anterior");
      next.setAttribute("aria-label", nextOption ? `Ir para ${nextOption.textContent}` : "Não há próxima rodada");
      current.setAttribute("aria-label", currentOption ? `Ir para ${currentOption.textContent}, rodada atual` : "Não há rodada atual");
    };
    const move = direction => {
      const target = select.selectedIndex + direction;
      if (target < 0 || target >= select.options.length) return;
      select.selectedIndex = target;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    };

    previous.addEventListener("click", () => move(-1));
    current.addEventListener("click", () => {
      select.selectedIndex = select.options.length - 1;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    next.addEventListener("click", () => move(1));
    select.addEventListener("change", sync);
    window.addEventListener("popstate", sync);
    sync();
  }

  function initRoundShare(select, viewLabel) {
    const control = select.closest(".br-control");
    if (!control || control.parentElement.querySelector(":scope > [data-round-share]")) return;

    const share = document.createElement("div");
    share.className = "br-view-share";
    share.dataset.roundShare = "";
    share.innerHTML = `<div><strong>Compartilhe esta visão</strong><span>O link preserva a rodada${viewLabel === "Classificação" ? " e o time destacado" : " escolhida"}.</span></div><button type="button" data-round-share-button>Compartilhar</button><p class="br-view-share-status" data-round-share-status aria-live="polite"></p>`;
    control.after(share);

    const button = share.querySelector("[data-round-share-button]");
    const status = share.querySelector("[data-round-share-status]");
    button.addEventListener("click", async () => {
      const round = select.options[select.selectedIndex]?.textContent || "Rodada atual";
      const shareUrl = new URL(location.href);
      const focusedTeam = document.querySelector("[data-team-focus-select]")?.value;
      if (viewLabel === "Classificação" && focusedTeam) shareUrl.searchParams.set("time", focusedTeam);
      const shareData = {
        title: `${viewLabel} do Brasileirão 2026 — ${round}`,
        text: `${viewLabel} do Brasileirão 2026 após a ${round.toLowerCase()}.`,
        url: shareUrl.href,
      };
      if (navigator.share) {
        try {
          await navigator.share(shareData);
          status.textContent = "Visão compartilhada.";
        } catch (shareError) {
          if (shareError.name !== "AbortError") status.textContent = "Não foi possível compartilhar.";
        }
        return;
      }
      try {
        await navigator.clipboard.writeText(shareUrl.href);
        status.textContent = "Link copiado.";
      } catch {
        status.textContent = "Copie o endereço exibido na barra do navegador.";
      }
    });
  }

  const teamFocusStorageKey = "brasileirao-team-focus";

  function applyRoundFixtureFilters(fixturesList) {
    const statusFilter = fixturesList.dataset.fixtureStatusFilter || "all";
    const teamFilter = fixturesList.dataset.teamFocus || "";
    const fixtures = [...fixturesList.querySelectorAll(".br-fixture")];
    let visible = 0;
    fixtures.forEach(fixture => {
      const matchesStatus = statusFilter === "all" || fixture.dataset.fixtureStatus === statusFilter;
      const matchesTeam = !teamFilter || [fixture.dataset.teamHome, fixture.dataset.teamAway].includes(teamFilter);
      fixture.hidden = !(matchesStatus && matchesTeam);
      if (!fixture.hidden) visible += 1;
    });
    const empty = fixturesList.parentElement?.querySelector("[data-fixture-empty]");
    if (empty) empty.hidden = visible !== 0;
    const filterStatus = fixturesList.parentElement?.querySelector("[data-fixture-filter-status]");
    if (filterStatus) {
      const label = statusFilter === "completed" ? "resultados" : statusFilter === "scheduled" ? "próximos jogos" : "jogos";
      filterStatus.textContent = `${visible} ${visible === 1 ? "jogo exibido" : "jogos exibidos"} em ${label}.`;
    }
    return visible;
  }

  function initRoundFixtureFilter() {
    const control = document.querySelector("[data-fixture-filter]");
    const fixturesList = document.querySelector("[data-round-fixtures]");
    const status = control?.querySelector("[data-fixture-filter-status]");
    const buttons = [...(control?.querySelectorAll("[data-fixture-filter-value]") || [])];
    if (!control || !fixturesList || !status || !buttons.length) return;

    const urlValue = new URL(location.href).searchParams.get("jogos");
    const queryToFilter = { resultados: "completed", proximos: "scheduled" };
    let selected = queryToFilter[urlValue] || "all";

    const apply = ({ persist = false } = {}) => {
      fixturesList.dataset.fixtureStatusFilter = selected;
      buttons.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.fixtureFilterValue === selected)));
      applyRoundFixtureFilters(fixturesList);
      if (persist) {
        const url = new URL(location.href);
        if (selected === "completed") url.searchParams.set("jogos", "resultados");
        else if (selected === "scheduled") url.searchParams.set("jogos", "proximos");
        else url.searchParams.delete("jogos");
        history.replaceState(history.state, "", url);
      }
      fixturesList.dispatchEvent(new CustomEvent("fixturefilterchange"));
    };

    buttons.forEach(button => button.addEventListener("click", () => {
      selected = button.dataset.fixtureFilterValue;
      apply({ persist: true });
    }));
    control.hidden = false;
    apply();
  }

  initRoundFixtureFilter();

  function initRoundTeamFocus() {
    const control = document.querySelector("[data-round-team-focus]");
    const fixturesList = document.querySelector("[data-round-fixtures]");
    const select = control?.querySelector("[data-round-team-focus-select]");
    const clear = control?.querySelector("[data-round-team-focus-clear]");
    const status = control?.querySelector("[data-round-team-focus-status]");
    if (!control || !fixturesList || !select || !clear || !status) return;

    const fixtures = [...fixturesList.querySelectorAll(".br-fixture")];
    const availableSlugs = new Set(fixtures.flatMap(fixture => [fixture.dataset.teamHome, fixture.dataset.teamAway]));
    const teams = Object.keys(teamLogoIds)
      .filter(team => availableSlugs.has(slugify(team)))
      .sort((a, b) => a.localeCompare(b, "pt-BR"));
    select.insertAdjacentHTML("beforeend", teams.map(team => `<option value="${slugify(team)}">${safe(team)}</option>`).join(""));

    const validSlugs = new Set(teams.map(slugify));
    const requested = new URL(location.href).searchParams.get("time");
    let stored = "";
    try {
      stored = localStorage.getItem(teamFocusStorageKey) || "";
    } catch {}
    select.value = validSlugs.has(requested) ? requested : validSlugs.has(stored) ? stored : "";

    const apply = ({ persist = false, scroll = false } = {}) => {
      const selected = select.value;
      const teamName = select.options[select.selectedIndex]?.textContent || "";
      let focusedFixture = null;

      fixturesList.dataset.teamFocus = selected;

      fixtures.forEach(fixture => {
        fixture.querySelector(".br-focused-game-label")?.remove();
        const matches = Boolean(selected && [fixture.dataset.teamHome, fixture.dataset.teamAway].includes(selected));
        fixture.classList.toggle("is-team-focused", matches);
        fixture.querySelectorAll(".br-fixture-team-link").forEach(link => {
          const isSelectedTeam = matches && link.getAttribute("href")?.endsWith(`/${selected}.html`);
          if (isSelectedTeam) link.setAttribute("aria-current", "true");
          else link.removeAttribute("aria-current");
        });
        if (matches) {
          focusedFixture = fixture;
          const label = document.createElement("span");
          label.className = "br-focused-game-label";
          label.textContent = "Jogo do meu time";
          fixture.prepend(label);
        }
      });
      applyRoundFixtureFilters(fixturesList);

      document.querySelectorAll("[data-standings-table] tbody tr").forEach(row => {
        const link = row.querySelector("th a");
        const matches = Boolean(selected && link?.getAttribute("href")?.endsWith(`/${selected}.html`));
        row.classList.toggle("is-focused", matches);
      });

      clear.hidden = !selected;
      fixturesList.classList.toggle("has-team-focus", Boolean(selected));
      if (focusedFixture && !focusedFixture.hidden) {
        const opponents = [...focusedFixture.querySelectorAll(".br-fixture-team-link")].map(link => link.textContent.trim());
        status.textContent = `${teamName}: ${opponents.join(" × ")} destacado.`;
        if (scroll) {
          focusedFixture.scrollIntoView({
            block: "center",
            behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
          });
        }
      } else {
        status.textContent = selected
          ? focusedFixture ? `${teamName}: o jogo não corresponde ao filtro atual.` : `${teamName} não joga nesta rodada.`
          : "";
      }

      if (persist) {
        const url = new URL(location.href);
        if (selected) url.searchParams.set("time", selected);
        else url.searchParams.delete("time");
        history.replaceState(history.state, "", url);
        try {
          if (selected) localStorage.setItem(teamFocusStorageKey, selected);
          else localStorage.removeItem(teamFocusStorageKey);
        } catch {}
      }
    };

    control.hidden = false;
    select.addEventListener("change", () => apply({ persist: true, scroll: true }));
    clear.addEventListener("click", () => {
      select.value = "";
      apply({ persist: true });
      select.focus();
    });
    fixturesList.addEventListener("fixturefilterchange", () => apply());
    apply();
  }

  initRoundTeamFocus();

  function initStandingsTeamFocus(table, roundSelect, onFocusChange = () => {}) {
    const control = roundSelect.closest(".br-control");
    if (!control || control.querySelector("[data-team-focus]")) return () => {};

    const teams = Object.keys(teamLogoIds).sort((a, b) => a.localeCompare(b, "pt-BR"));
    const focus = document.createElement("div");
    focus.className = "br-team-focus";
    focus.dataset.teamFocus = "";
    focus.innerHTML = `<label for="team-focus-select">Destacar time</label><select id="team-focus-select" data-team-focus-select><option value="">Nenhum time</option>${teams.map(team => `<option value="${slugify(team)}">${safe(team)}</option>`).join("")}</select><a data-team-focus-profile hidden>Ver perfil →</a><button type="button" data-team-focus-clear hidden>Limpar destaque</button><p class="br-team-focus-status" data-team-focus-status aria-live="polite"></p>`;
    control.append(focus);

    const focusSelect = focus.querySelector("[data-team-focus-select]");
    const profile = focus.querySelector("[data-team-focus-profile]");
    const clear = focus.querySelector("[data-team-focus-clear]");
    const status = focus.querySelector("[data-team-focus-status]");
    const upcomingFixtures = [...document.querySelectorAll("[data-upcoming-fixture]")];
    const seasonComplete = Boolean(document.querySelector("[data-season-complete]"));
    const validSlugs = new Set([...focusSelect.options].map(option => option.value).filter(Boolean));
    const requested = new URL(location.href).searchParams.get("time");
    let stored = "";
    try {
      stored = localStorage.getItem(teamFocusStorageKey) || "";
    } catch {}
    focusSelect.value = validSlugs.has(requested) ? requested : validSlugs.has(stored) ? stored : "";

    const apply = ({ persist = false, scroll = false } = {}) => {
      const selected = focusSelect.value;
      let selectedRow = null;
      let selectedFixture = null;
      upcomingFixtures.forEach(fixture => {
        const matches = Boolean(selected && !selectedFixture && [fixture.dataset.upcomingHome, fixture.dataset.upcomingAway].includes(selected));
        fixture.classList.toggle("is-focused", matches);
        const label = fixture.querySelector("[data-upcoming-focus-label]");
        if (label) label.hidden = !matches;
        if (matches) selectedFixture = fixture;
      });
      [...table.tBodies[0].rows].forEach(row => {
        const link = row.querySelector("th a");
        const matches = Boolean(selected && link?.getAttribute("href")?.endsWith(`/${selected}.html`));
        row.classList.toggle("is-focused", matches);
        if (matches) {
          selectedRow = row;
          link.setAttribute("aria-current", "true");
        } else {
          link?.removeAttribute("aria-current");
        }
      });

      if (selectedRow) {
        const link = selectedRow.querySelector("th a");
        const team = link.textContent.trim();
        const position = selectedRow.cells[0].textContent.match(/\d+/)?.[0] || "—";
        const points = selectedRow.cells[2].textContent.trim();
        profile.hidden = false;
        profile.href = `times/${selected}.html`;
        profile.setAttribute("aria-label", `Ver perfil de ${team}`);
        const nextMatch = selectedFixture
          ? ` Próximo jogo: ${selectedFixture.dataset.upcomingLabel}, ${selectedFixture.dataset.upcomingDate} às ${selectedFixture.dataset.upcomingTime}.`
          : seasonComplete ? " Temporada concluída." : "";
        status.textContent = `${team}: ${position}º lugar, ${points} pontos nesta rodada.${nextMatch}`;
        const collapsedSchedule = selectedFixture?.closest(".br-upcoming-more");
        if (collapsedSchedule) collapsedSchedule.open = true;
        if (scroll) {
          selectedRow.scrollIntoView({
            block: "center",
            behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
          });
        }
      } else {
        profile.hidden = true;
        profile.removeAttribute("href");
        status.textContent = selected ? "Time não encontrado nesta rodada." : "";
      }
      clear.hidden = !selected;
      onFocusChange(selected);

      if (persist) {
        const url = new URL(location.href);
        if (selected) url.searchParams.set("time", selected);
        else url.searchParams.delete("time");
        history.replaceState(history.state, "", url);
        try {
          if (selected) localStorage.setItem(teamFocusStorageKey, selected);
          else localStorage.removeItem(teamFocusStorageKey);
        } catch {}
      }
    };

    focusSelect.addEventListener("change", () => apply({ persist: true, scroll: true }));
    clear.addEventListener("click", () => {
      focusSelect.value = "";
      apply({ persist: true });
      focusSelect.focus();
    });
    apply();
    return apply;
  }

  function setRoundViewState(select, target, state) {
    const control = select.closest(".br-control");
    const isLoading = state === "loading";
    select.disabled = state !== "ready";

    if (isLoading) {
      control?.setAttribute("aria-busy", "true");
      target.setAttribute("aria-busy", "true");
      target.innerHTML = '<div class="br-load-state" role="status"><span aria-hidden="true"></span><strong>Carregando histórico…</strong></div>';
      return;
    }

    control?.removeAttribute("aria-busy");
    target.removeAttribute("aria-busy");
    if (state === "error") {
      target.innerHTML = '<div class="br-load-state br-load-error" role="alert"><strong>Não foi possível carregar o histórico.</strong><p>Verifique sua conexão e tente novamente.</p><button type="button" data-round-reload>Recarregar</button></div>';
      target.querySelector("[data-round-reload]")?.addEventListener("click", () => location.reload());
    }
  }

  const roundSelect = document.querySelector("[data-round-select]");
  if (roundSelect) {
    const defaultRound = roundSelect.value;
    const chart = document.querySelector("[data-multi-chart]");
    setRoundViewState(roundSelect, chart, "loading");
    loadInsights().then(data => {
      const table = document.querySelector("[data-standings-table]");
      const tableBody = table.querySelector("tbody");
      let activeSnapshot;
      const renderChart = focusedTeam => {
        if (activeSnapshot) chart.innerHTML = multiChart(activeSnapshot.table, data.snapshots, activeSnapshot.round, focusedTeam);
      };
      const applyTeamFocus = initStandingsTeamFocus(table, roundSelect, renderChart);
      const update = () => {
        const round = Number(roundSelect.value);
        const snapshot = data.snapshots.find(item => item.round === round);
        const previous = data.snapshots.find(item => item.round === round - 1);
        activeSnapshot = snapshot;
        tableBody.innerHTML = standingsRows(snapshot.table, previous?.table);
        applyTeamFocus();
      };
      restoreRoundFromUrl(roundSelect, defaultRound);
      roundSelect.addEventListener("change", () => {
        pushRoundToUrl(roundSelect);
        update();
      });
      window.addEventListener("popstate", () => {
        restoreRoundFromUrl(roundSelect, defaultRound);
        update();
      });
      initRoundStepper(roundSelect);
      initRoundShare(roundSelect, "Classificação");
      update();
      setRoundViewState(roundSelect, chart, "ready");
    }).catch(() => setRoundViewState(roundSelect, chart, "error"));
  }

  function scorerChart(ranking) {
    const top = ranking.slice(0, 10);
    const max = Math.max(...top.map(item => item.goals), 1);
    return `<ol class="br-goal-bars">${top.map((row, index) => `<li><span>${index + 1}</span><div><strong>${safe(row.name)}</strong><small>${teamBadge(row.team, "scorer")}</small><i style="width:${(row.goals / max) * 100}%"></i></div><b>${row.goals}</b></li>`).join("")}</ol>`;
  }

  function initScorerFinder(table) {
    const finder = document.querySelector("[data-scorer-finder]");
    const input = finder?.querySelector("[data-scorer-search]");
    const clear = finder?.querySelector("[data-scorer-search-clear]");
    const status = document.getElementById(input?.getAttribute("aria-describedby"));
    const empty = document.querySelector("[data-scorer-empty]");
    if (!finder || !input || !clear || !status || !empty) return () => {};

    const apply = () => {
      const query = normalizeTeamSearch(input.value);
      const rows = [...table.tBodies[0].rows];
      let visible = 0;
      rows.forEach(row => {
        const playerAndTeam = `${row.cells[1]?.textContent || ""} ${row.cells[2]?.textContent || ""}`;
        const matches = !query || normalizeTeamSearch(playerAndTeam).includes(query);
        row.hidden = !matches;
        if (matches) visible += 1;
      });
      clear.hidden = !query;
      empty.hidden = visible !== 0;
      status.textContent = query
        ? `${visible} ${visible === 1 ? "jogador encontrado" : "jogadores encontrados"}.`
        : `${rows.length} ${rows.length === 1 ? "jogador disponível" : "jogadores disponíveis"}.`;
    };

    finder.hidden = false;
    input.addEventListener("input", apply);
    input.addEventListener("keydown", event => {
      if (event.key === "Escape" && input.value) {
        input.value = "";
        apply();
      }
    });
    clear.addEventListener("click", () => {
      input.value = "";
      apply();
      input.focus();
    });
    apply();
    return apply;
  }

  const scorerSelect = document.querySelector("[data-scorer-round-select]");
  if (scorerSelect) {
    const defaultRound = scorerSelect.value;
    const chart = document.querySelector("[data-scorer-chart]");
    setRoundViewState(scorerSelect, chart, "loading");
    loadInsights().then(data => {
      const scorerTable = document.querySelector("[data-scorer-table]");
      const table = scorerTable.querySelector("tbody");
      const applyScorerFilter = initScorerFinder(scorerTable);
      const update = () => {
        const snapshot = data.scorers.find(item => item.round === Number(scorerSelect.value));
        table.innerHTML = snapshot.ranking.map((row, index) => `<tr><td>${index + 1}</td><th scope="row">${safe(row.name)}</th><td><a href="times/${slugify(row.team)}.html">${teamBadge(row.team, "table")}</a></td><td><strong>${row.goals}</strong></td></tr>`).join("");
        chart.innerHTML = scorerChart(snapshot.ranking);
        applyScorerFilter();
      };
      restoreRoundFromUrl(scorerSelect, defaultRound);
      scorerSelect.addEventListener("change", () => {
        pushRoundToUrl(scorerSelect);
        update();
      });
      window.addEventListener("popstate", () => {
        restoreRoundFromUrl(scorerSelect, defaultRound);
        update();
      });
      initRoundStepper(scorerSelect);
      initRoundShare(scorerSelect, "Artilharia");
      update();
      setRoundViewState(scorerSelect, chart, "ready");
    }).catch(() => setRoundViewState(scorerSelect, chart, "error"));
  }


  const comparisonRoot = document.querySelector("[data-comparison]");
  if (comparisonRoot) {
    const teamASelect = comparisonRoot.querySelector("[data-team-a]");
    const teamBSelect = comparisonRoot.querySelector("[data-team-b]");
    const teamABadge = comparisonRoot.querySelector("[data-team-a-badge]");
    const teamBBadge = comparisonRoot.querySelector("[data-team-b-badge]");
    const swap = comparisonRoot.querySelector("[data-swap-comparison]");
    const controlStatus = comparisonRoot.querySelector("[data-compare-control-status]");
    const summary = comparisonRoot.querySelector("[data-compare-summary]");
    const chart = comparisonRoot.querySelector("[data-compare-chart]");
    const stats = comparisonRoot.querySelector("[data-compare-stats]");
    const error = comparisonRoot.querySelector("[data-compare-error]");
    const status = comparisonRoot.querySelector("[data-compare-status]");

    function duelChart(profileA, profileB) {
      const width = 820, height = 430, left = 48, right = 28, top = 34, bottom = 46;
      const xFor = (index, length) => left + index * (width - left - right) / Math.max(length - 1, 1);
      const yFor = position => top + (position - 1) * (height - top - bottom) / 19;
      const line = profile => profile.history.map((row, index) => `${xFor(index, profile.history.length).toFixed(1)},${yFor(row.position).toFixed(1)}`).join(" ");
      const guides = [1, 5, 10, 15, 20].map(position => {
        const y = yFor(position);
        return `<line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}"/><text x="8" y="${y + 4}">${position}º</text>`;
      }).join("");
      return `<svg class="br-multi-chart br-duel-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Comparação da evolução de ${safe(profileA.team)} e ${safe(profileB.team)}">${guides}<polyline class="team-a" points="${line(profileA)}"/><polyline class="team-b" points="${line(profileB)}"/></svg><ul class="br-duel-legend"><li><i></i>${teamBadge(profileA.team, "legend")}</li><li><i></i>${teamBadge(profileB.team, "legend")}</li></ul>`;
    }

    function metricRow(label, valueA, valueB, lowerIsBetter = false, suffix = "") {
      const aWins = lowerIsBetter ? valueA < valueB : valueA > valueB;
      const bWins = lowerIsBetter ? valueB < valueA : valueB > valueA;
      return `<div><strong class="${aWins ? "is-best" : ""}">${valueA}${suffix}</strong><span>${label}</span><strong class="${bWins ? "is-best" : ""}">${valueB}${suffix}</strong></div>`;
    }

    loadInsights().then(data => {
      const params = new URLSearchParams(location.search);
      if (data.team_profiles[params.get("a")]) teamASelect.value = params.get("a");
      if (data.team_profiles[params.get("b")]) teamBSelect.value = params.get("b");

      const render = () => {
        const slugA = teamASelect.value;
        const slugB = teamBSelect.value;
        const profileA = data.team_profiles[slugA];
        const profileB = data.team_profiles[slugB];
        teamABadge.src = teamLogoUrl(profileA.team);
        teamBBadge.src = teamLogoUrl(profileB.team);
        if (swap) swap.disabled = slugA === slugB;
        if (slugA === slugB) {
          error.textContent = "Escolha dois times diferentes.";
          summary.innerHTML = "";
          chart.innerHTML = "";
          stats.innerHTML = "";
          return;
        }
        error.textContent = "";
        const a = profileA.current;
        const b = profileB.current;
        const rateA = a.played ? Math.round(a.points / (a.played * 3) * 100) : 0;
        const rateB = b.played ? Math.round(b.points / (b.played * 3) * 100) : 0;
        const leader = a.position < b.position ? profileA : profileB;
        const trailer = leader === profileA ? profileB : profileA;
        const positionGap = Math.abs(a.position - b.position);
        const pointGap = Math.abs(a.points - b.points);

        summary.innerHTML = `<article><span>${a.position}º</span><h2>${teamBadge(profileA.team, "compare")}</h2><p>${a.points} pontos · ${rateA}% de aproveitamento</p></article><div><strong>${teamBadge(leader.team, "summary")}</strong><p>está ${positionGap} ${positionGap === 1 ? "posição" : "posições"} e ${pointGap} ${pointGap === 1 ? "ponto" : "pontos"} à frente de ${teamBadge(trailer.team, "sentence")}.</p></div><article><span>${b.position}º</span><h2>${teamBadge(profileB.team, "compare")}</h2><p>${b.points} pontos · ${rateB}% de aproveitamento</p></article>`;
        chart.innerHTML = duelChart(profileA, profileB);
        stats.innerHTML = `<h2>Números atuais</h2>${metricRow("Posição", a.position, b.position, true, "º")}${metricRow("Pontos", a.points, b.points)}${metricRow("Vitórias", a.wins, b.wins)}${metricRow("Saldo de gols", a.gd, b.gd)}${metricRow("Gols marcados", a.gf, b.gf)}${metricRow("Aproveitamento", rateA, rateB, false, "%")}`;
        const url = new URL(location.href);
        url.searchParams.set("a", slugA);
        url.searchParams.set("b", slugB);
        history.replaceState(null, "", url);
        status.textContent = "";
      };

      teamASelect.addEventListener("change", () => {
        if (controlStatus) controlStatus.textContent = "";
        render();
      });
      teamBSelect.addEventListener("change", () => {
        if (controlStatus) controlStatus.textContent = "";
        render();
      });
      if (swap) {
        swap.hidden = false;
        swap.addEventListener("click", () => {
          const previousA = teamASelect.value;
          teamASelect.value = teamBSelect.value;
          teamBSelect.value = previousA;
          render();
          if (controlStatus) {
            const first = teamASelect.options[teamASelect.selectedIndex].text;
            const second = teamBSelect.options[teamBSelect.selectedIndex].text;
            controlStatus.textContent = `Ordem invertida: ${first} agora é o primeiro time e ${second}, o segundo.`;
          }
        });
      }
      render();

      comparisonRoot.querySelector("[data-copy-comparison]")?.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(location.href);
          status.textContent = "Link copiado.";
        } catch {
          status.textContent = "Não foi possível copiar automaticamente.";
        }
      });
      comparisonRoot.querySelector("[data-share-comparison]")?.addEventListener("click", async () => {
        const shareData = { title: "Comparador de times do Brasileirão 2026", text: `${teamASelect.options[teamASelect.selectedIndex].text} × ${teamBSelect.options[teamBSelect.selectedIndex].text}`, url: location.href };
        if (navigator.share) {
          try {
            await navigator.share(shareData);
            status.textContent = "Comparação compartilhada.";
          } catch (shareError) {
            if (shareError.name !== "AbortError") status.textContent = "Não foi possível compartilhar.";
          }
        } else {
          try {
            await navigator.clipboard.writeText(location.href);
            status.textContent = "Link copiado.";
          } catch {
            status.textContent = "Use “Copiar link”.";
          }
        }
      });
    }).catch(loadError => error.textContent = loadError.message);
  }

  function drawCard(canvas) {
    const context = canvas.getContext("2d");
    const team = canvas.dataset.team;
    const position = Number(canvas.dataset.position);
    const points = Number(canvas.dataset.points);
    const round = Number(canvas.dataset.round);
    const history = JSON.parse(canvas.dataset.history);
    const width = canvas.width, height = canvas.height;
    context.fillStyle = "#101714";
    context.fillRect(0, 0, width, height);
    context.fillStyle = "#dfff00";
    context.fillRect(0, 0, width, 34);
    context.fillRect(72, 112, 104, 104);
    context.fillStyle = "#101714";
    context.font = "900 30px system-ui";
    context.textAlign = "center";
    context.fillText("R/R", 124, 178);
    context.textAlign = "left";
    context.fillStyle = "#f6f4ec";
    context.font = "800 28px system-ui";
    context.fillText("BRASILEIRÃO 2026", 206, 162);
    context.fillStyle = "#8f9b94";
    context.font = "700 22px system-ui";
    context.fillText(`EVOLUÇÃO ATÉ A RODADA ${round}`, 206, 198);
    context.fillStyle = "#f6f4ec";
    context.font = "900 82px system-ui";
    const words = team.split(" ");
    let line = "", y = 390;
    words.forEach(word => {
      const next = `${line} ${word}`.trim();
      if (context.measureText(next).width > width - 144 && line) { context.fillText(line, 72, y); line = word; y += 92; } else line = next;
    });
    context.fillText(line, 72, y);
    const chartTop = 650, chartBottom = 1370, chartLeft = 84, chartRight = width - 84;
    context.strokeStyle = "#35413b";
    context.lineWidth = 2;
    [1, 5, 10, 15, 20].forEach(value => {
      const guideY = chartTop + (value - 1) * (chartBottom - chartTop) / 19;
      context.beginPath(); context.moveTo(chartLeft, guideY); context.lineTo(chartRight, guideY); context.stroke();
      context.fillStyle = "#7c8982"; context.font = "700 20px system-ui"; context.fillText(`${value}º`, chartLeft, guideY - 10);
    });
    context.strokeStyle = "#dfff00";
    context.lineWidth = 12;
    context.lineJoin = "round";
    context.lineCap = "round";
    context.beginPath();
    history.forEach((row, index) => {
      const x = chartLeft + index * (chartRight - chartLeft) / Math.max(history.length - 1, 1);
      const pointY = chartTop + (row.position - 1) * (chartBottom - chartTop) / 19;
      if (index) context.lineTo(x, pointY); else context.moveTo(x, pointY);
    });
    context.stroke();
    context.fillStyle = "#dfff00";
    context.beginPath();
    const lastY = chartTop + (position - 1) * (chartBottom - chartTop) / 19;
    context.arc(chartRight, lastY, 20, 0, Math.PI * 2); context.fill();
    context.fillStyle = "#f6f4ec";
    context.font = "900 104px system-ui";
    context.fillText(`${position}º`, 72, 1580);
    context.fillStyle = "#dfff00";
    context.font = "900 104px system-ui";
    context.fillText(`${points}`, 610, 1580);
    context.fillStyle = "#8f9b94";
    context.font = "800 24px system-ui";
    context.fillText("POSIÇÃO ATUAL", 76, 1630);
    context.fillText("PONTOS", 614, 1630);
    context.fillStyle = "#f6f4ec";
    context.font = "700 26px system-ui";
    context.fillText("felandim.github.io", 72, 1815);
    context.textAlign = "right";
    context.fillStyle = "#8f9b94";
    context.fillText("A TABELA TEM MEMÓRIA.", width - 72, 1815);
  }

  const card = document.querySelector("[data-evolution-card]");
  if (card) {
    drawCard(card);
    const status = document.querySelector("[data-card-status]");
    const filename = `evolucao-${slugify(card.dataset.team)}-brasileirao-2026.png`;
    const blob = () => new Promise(resolve => card.toBlob(resolve, "image/png"));
    document.querySelector("[data-download-card]")?.addEventListener("click", async () => {
      const url = URL.createObjectURL(await blob());
      const link = document.createElement("a"); link.href = url; link.download = filename; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      status.textContent = "Card baixado em PNG.";
    });
    document.querySelector("[data-share-card]")?.addEventListener("click", async () => {
      const file = new File([await blob()], filename, { type: "image/png" });
      if (navigator.canShare?.({ files: [file] })) {
        await navigator.share({ files: [file], title: `Evolução do ${card.dataset.team}` });
        status.textContent = "Card compartilhado.";
      } else {
        status.textContent = "O compartilhamento direto não está disponível neste navegador. Use “Baixar card”.";
      }
    });
  }
})();
