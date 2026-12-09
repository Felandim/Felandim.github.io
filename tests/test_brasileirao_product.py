import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def test_scorer_coverage_and_goal_totals_match_scores():
    matches = load("serie_a_2026.json")["matches"]
    scorers = load("serie_a_2026_scorers.json")["matches"]
    completed = [match for match in matches if re.match(r"^\d+\s*x\s*\d+", match["score"])]
    assert len(scorers) >= len(completed)
    for match in completed:
        home_goals, away_goals = map(int, re.match(r"^(\d+)\s*x\s*(\d+)", match["score"]).groups())
        item = scorers[match["url"]]
        assert sum(scorer["goals"] for scorer in item["home"]) == home_goals
        assert sum(scorer["goals"] for scorer in item["away"]) == away_goals


def test_insights_cover_all_teams_and_completed_rounds():
    insights = load("brasileirao_2026_insights.json")
    assert len(insights["teams"]) == 20
    assert len(insights["team_profiles"]) == 20
    assert len(insights["snapshots"]) == insights["current_round"]
    assert insights["scorer_coverage"]["completed_matches"] == insights["scorer_coverage"]["matches_with_scorers"]
    assert all("streaks" in profile for profile in insights["team_profiles"].values())
    assert sorted(row["position"] for row in insights["snapshots"][-1]["table"]) == list(range(1, 21))


def test_generated_product_pages_exist_and_have_main_navigation_labels():
    insights = load("brasileirao_2026_insights.json")
    pages = [
        ROOT / "index.html",
        ROOT / "brasileirao" / "index.html",
        ROOT / "brasileirao" / "classificacao-rodada-a-rodada.html",
        ROOT / "brasileirao" / "artilharia-rodada-a-rodada.html",
        ROOT / "brasileirao" / "rankings-recordes.html",
    ]
    pages += [ROOT / "brasileirao" / "times" / f"{slug}.html" for slug in insights["team_profiles"]]
    pages += [ROOT / "brasileirao" / "rodadas" / f"rodada-{number}.html" for number in range(1, insights["current_round"] + 1)]
    assert all(path.exists() for path in pages)
    for path in pages:
        source = path.read_text(encoding="utf-8")
        assert 'aria-label="Navegação principal"' in source
        assert "<main" in source


def test_home_prioritizes_brasileirao_and_keeps_portfolio_navigable():
    source = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "A tabela tem memória" not in source
    assert 'id="home-standings-title">Classificação final</h1>' in source
    assert source.index("data-standings-table") < source.index("br-home-highlights")
    assert "Classificação" in source
    assert "Artilharia" in source
    assert 'href="projetos.html"' in source
    assert 'href="about.html"' in source


def test_home_uses_final_season_language_after_all_380_matches():
    source = (ROOT / "index.html").read_text(encoding="utf-8")
    insights = load("brasileirao_2026_insights.json")
    final_table = insights["snapshots"][-1]["table"]
    total_matches = sum(item["matches"] for item in insights["rounds"])
    total_goals = sum(item["goals"] for item in insights["rounds"])

    assert insights["current_round"] == 38
    assert all(row["played"] == 38 for row in final_table)
    assert total_matches == 380
    assert "Brasileirão Série A · 2026 · Temporada concluída" in source
    assert '<article class="br-ranking-card br-home-leader"><span>Campeão</span>' in source
    assert "Ver artilharia final →" in source
    assert "Rever rodada decisiva →" in source
    assert f'<strong>{total_goals:,} gols</strong>'.replace(",", ".") in source
    assert "Flamengo</span></span> campeão" in source
    assert f"<strong>{total_matches} jogos disputados</strong>" in source
    assert "Rankings finais" in source
    assert "Quem dominou o campeonato?" in source
    assert " na liderança</strong>" not in source


def test_generated_pages_have_social_images_and_large_twitter_cards():
    insights = load("brasileirao_2026_insights.json")
    pages = [
        ROOT / "index.html",
        ROOT / "brasileirao" / "classificacao-rodada-a-rodada.html",
        ROOT / "brasileirao" / "artilharia-rodada-a-rodada.html",
        ROOT / "brasileirao" / "comparador-times.html",
        ROOT / "brasileirao" / "rankings-recordes.html",
        ROOT / "brasileirao" / "times" / "palmeiras.html",
        ROOT / "brasileirao" / "rodadas" / f'rodada-{insights["current_round"]}.html',
    ]
    for path in pages:
        source = path.read_text(encoding="utf-8")
        assert '<meta property="og:image"' in source
        assert '<meta name="twitter:card" content="summary_large_image">' in source


def test_social_images_exist_with_expected_dimensions():
    from PIL import Image

    insights = load("brasileirao_2026_insights.json")
    paths = [
        ROOT / "assets" / "og" / "rodada-a-rodada.png",
        ROOT / "assets" / "og" / "classificacao.png",
        ROOT / "assets" / "og" / "artilharia.png",
        ROOT / "assets" / "og" / "comparador.png",
        ROOT / "assets" / "og" / "rankings-recordes.png",
        ROOT / "assets" / "og" / "times" / "palmeiras.png",
        ROOT / "assets" / "og" / "rodadas" / f'rodada-{insights["current_round"]}.png',
    ]
    for path in paths:
        assert path.exists()
        with Image.open(path) as image:
            assert image.size == (1200, 630)



def test_rankings_render_proportional_team_badges():
    rankings = (ROOT / "brasileirao" / "rankings-recordes.html").read_text(encoding="utf-8")
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    assert rankings.count('class="br-team-badge"') == 36
    assert home.count("br-team-with-badge-chip") == 20
    assert home.count("br-team-with-badge-table") == 20
    assert home.count("br-team-with-badge-preview") == 4
    assert home.count("br-team-with-badge-headline") == 2
    for variant in ("ticker", "leader-card", "scorer"):
        assert home.count(f"br-team-with-badge-{variant}") == 1
    assert 'aria-hidden="true" width="48" height="48" loading="lazy" decoding="async"' in rankings
    assert rankings.count('alt=""') >= 36
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert ".br-record-leaders strong .br-team-with-badge > span" in css



def test_standings_render_badges_initially_and_after_round_change():
    classification = (ROOT / "brasileirao" / "classificacao-rodada-a-rodada.html").read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    schedule_count = classification.count("data-upcoming-fixture")
    assert classification.count('class="br-team-badge"') == 20 + (schedule_count * 2)
    assert classification.count("br-team-with-badge-table") == 20
    assert classification.count("br-team-with-badge-schedule") == schedule_count * 2
    assert classification.count("br-position-movement") == 20
    assert "Movimento desde a rodada anterior:" in classification
    assert 'const teamBadge = (team, variant = "inline") =>' in script
    assert '${teamBadge(row.team, "table")}' in script
    assert "function positionMovement(row, previousRows)" in script
    assert "previous?.table" in script
    assert 'aria-label="Manteve a posição"' in script
    assert ".br-position-movement.is-up" in css
    assert ".br-movement-key" in css


def test_classification_shows_server_rendered_schedule_or_season_end_state():
    matches = load("serie_a_2026.json")["matches"]
    current_round = load("brasileirao_2026_insights.json")["current_round"]
    pending = [match for match in matches if not re.match(r"^\d+\s*x\s*\d+", match["score"])]
    source_dir = str(ROOT / "brasileirao_2026")
    sys.path.insert(0, source_dir)
    try:
        from build import upcoming_schedule_matches
    finally:
        sys.path.remove(source_dir)
    upcoming = upcoming_schedule_matches(matches, minimum=10)
    upcoming_count = len(upcoming)
    classification = (ROOT / "brasileirao" / "classificacao-rodada-a-rodada.html").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert 'aria-labelledby="upcoming-title"' in classification
    assert classification.count('class="br-upcoming-fixture"') == upcoming_count
    assert classification.count("data-upcoming-fixture") == upcoming_count
    assert classification.count("data-upcoming-focus-label") == upcoming_count
    if pending:
        assert '<h2 id="upcoming-title">Próximos jogos</h2>' in classification
        pending_teams = {match[side] for match in pending for side in ("home", "away")}
        scheduled_teams = {match[side] for match in upcoming for side in ("home", "away")}
        assert pending_teams <= scheduled_teams
        extra_count = max(0, upcoming_count - 5)
        if extra_count:
            assert '<details class="br-upcoming-more">' in classification
            assert f'<summary>Ver mais {extra_count} jogos</summary>' in classification
            assert 'class="br-upcoming-list br-upcoming-list-more" start="6"' in classification
        assert 'href="#upcoming-title">Próximos jogos</a>' in classification
    else:
        assert not upcoming
        assert 'class="br-upcoming br-season-complete"' in classification
        assert 'data-season-complete' in classification
        assert '<h2 id="upcoming-title">Brasileirão 2026 finalizado</h2>' in classification
        assert 'Os 380 jogos já foram disputados.' in classification
        assert 'href="rodadas/rodada-38.html">Rever rodada final</a>' in classification
        assert 'href="rankings-recordes.html">Explorar rankings</a>' in classification
        assert 'href="#upcoming-title">Temporada</a>' in classification
    assert 'class="br-classification-aside"' in classification
    assert 'data-multi-chart aria-live="polite"' in classification
    assert '<nav class="br-classification-jump" aria-label="Atalhos da classificação">' in classification
    assert 'href="#classification-table-anchor">Tabela</a>' in classification
    assert 'href="#evolution-title">Evolução</a>' in classification
    assert 'id="classification-table-anchor" class="br-classification-anchor" aria-hidden="true"' in classification
    assert 'id="classification-table-title" class="br-visually-hidden"' in classification
    assert 'id="evolution-title">Corrida por posição</h2>' in classification
    scheduled_rounds = {int(match["round"]) for match in upcoming}
    for round_number in scheduled_rounds:
        link = f'href="rodadas/rodada-{round_number}.html"'
        if round_number <= current_round:
            assert link in classification
        else:
            assert link not in classification
    if any(round_number > current_round for round_number in scheduled_rounds):
        assert 'class="br-upcoming-card"' in classification
    assert ".br-upcoming-fixture a:focus-visible" in css
    assert ".br-upcoming-more summary:focus-visible" in css
    assert ".br-upcoming-fixture.is-focused" in css
    assert ".br-upcoming-relative" in css
    assert ".br-classification-jump { display: none; }" in css
    assert ".br-visually-hidden" in css
    assert ".br-classification-jump a:focus-visible" in css
    assert ".br-season-complete-actions a:focus-visible" in css
    assert "scroll-margin-top: 66px" in css
    assert "@media (max-width: 720px)" in css


def test_classification_schedule_is_beside_table_and_stacks_on_mobile_in_browser():
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from playwright.sync_api import sync_playwright

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/brasileirao/classificacao-rodada-a-rodada.html"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(url, wait_until="domcontentloaded")
            table = page.locator(".br-classification-grid > div").bounding_box()
            aside = page.locator(".br-classification-aside").bounding_box()
            first_match = page.locator(".br-upcoming-fixture").first
            assert table and aside
            assert aside["x"] > table["x"]
            fixtures = page.locator(".br-upcoming-fixture")
            fixture_count = fixtures.count()
            if fixture_count:
                assert first_match.is_visible()
                first_link = first_match.locator("a")
                if first_link.count():
                    assert first_link.get_attribute("href").startswith("rodadas/rodada-")
                else:
                    assert first_match.locator(".br-upcoming-card").is_visible()
                assert fixture_count >= 10
                assert page.locator(".br-upcoming-fixture:visible").count() == 5
                more = page.locator(".br-upcoming-more summary")
                more.focus()
                page.keyboard.press("Enter")
                assert page.locator(".br-upcoming-more").get_attribute("open") == ""
                assert page.locator(".br-upcoming-fixture:visible").count() == fixture_count
            else:
                assert page.locator("[data-season-complete]").is_visible()
                assert page.get_by_role("link", name="Rever rodada final").get_attribute("href") == "rodadas/rodada-38.html"
                assert page.get_by_role("link", name="Explorar rankings").get_attribute("href") == "rankings-recordes.html"

            page.set_viewport_size({"width": 390, "height": 844})
            # Capture both rectangles in the same frame: lazy badge images may
            # otherwise settle between two separate browser protocol reads.
            mobile_layout = page.evaluate("""() => {
              const table = document.querySelector('.br-classification-grid > div').getBoundingClientRect();
              const aside = document.querySelector('.br-classification-aside').getBoundingClientRect();
              return { tableBottom: table.bottom, asideTop: aside.top };
            }""")
            assert mobile_layout["asideTop"] >= mobile_layout["tableBottom"]
            relative_dates = page.locator(".br-upcoming-relative")
            for index in range(relative_dates.count()):
                assert relative_dates.nth(index).text_content() in ("Hoje", "Amanhã")
            jump = page.locator(".br-classification-jump")
            assert jump.is_visible()
            jump.locator('a[href="#upcoming-title"]').click()
            assert page.evaluate("location.hash") == "#upcoming-title"
            page.wait_for_function("document.querySelector('#upcoming-title').getBoundingClientRect().top >= 0")
            assert page.locator("#upcoming-title").bounding_box()["y"] >= 0
            jump.locator('a[href="#classification-table-anchor"]').click()
            assert page.evaluate("location.hash") == "#classification-table-anchor"
            page.wait_for_function("document.querySelector('#classification-table-anchor').getBoundingClientRect().top >= 0")
            assert page.locator("#classification-table-anchor").bounding_box()["y"] >= 0
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_next_matches_orders_dates_and_excludes_completed_games():
    source_dir = str(ROOT / "brasileirao_2026")
    sys.path.insert(0, source_dir)
    try:
        from build import next_matches
    finally:
        sys.path.remove(source_dir)

    matches = [
        {"round": 2, "date": "03/11/2026", "time": "19:00", "home": "A", "away": "B", "score": "-"},
        {"round": 1, "date": "02/11/2026", "time": "21:30", "home": "C", "away": "D", "score": "-"},
        {"round": 1, "date": "02/11/2026", "time": "18:00", "home": "E", "away": "F", "score": "-"},
        {"round": 1, "date": "01/11/2026", "time": "18:00", "home": "G", "away": "H", "score": "2 x 0"},
        {"round": 3, "date": "", "time": "", "home": "I", "away": "J", "score": "-"},
    ]

    upcoming = next_matches(matches, limit=4)
    assert [(match["home"], match["away"]) for match in upcoming] == [
        ("E", "F"), ("C", "D"), ("A", "B"), ("I", "J")
    ]


def test_team_badges_cover_hub_scorers_comparison_team_and_round_pages():
    insights = load("brasileirao_2026_insights.json")
    matches = load("serie_a_2026.json")["matches"]
    hub = (ROOT / "brasileirao" / "index.html").read_text(encoding="utf-8")
    scorers = (ROOT / "brasileirao" / "artilharia-rodada-a-rodada.html").read_text(encoding="utf-8")
    comparison = (ROOT / "brasileirao" / "comparador-times.html").read_text(encoding="utf-8")
    team = (ROOT / "brasileirao" / "times" / "flamengo.html").read_text(encoding="utf-8")
    latest_round = ROOT / "brasileirao" / "rodadas" / f'rodada-{insights["current_round"]}.html'
    round_source = latest_round.read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    matches_in_latest_round = sum(int(match["round"]) == insights["current_round"] for match in matches)

    assert hub.count("br-team-with-badge-chip") == 20
    assert scorers.count("br-team-with-badge-table") == len(insights["scorers"][-1]["ranking"])
    assert 'data-team-a-badge=""' in comparison
    assert 'data-team-b-badge=""' in comparison
    assert "br-team-with-badge-hero" in team
    assert "br-team-with-badge-form" in team
    assert "br-team-with-badge-heading" in team
    assert team.count("br-team-with-badge-nav") == 2
    assert matches_in_latest_round > 0
    assert round_source.count("br-team-with-badge-result-home") == matches_in_latest_round
    assert round_source.count("br-team-with-badge-result-away") == matches_in_latest_round
    for variant in ("legend", "scorer", "compare", "summary", "sentence"):
        assert f'teamBadge(row.team, "{variant}")' in script or f'teamBadge(profileA.team, "{variant}")' in script or f'teamBadge(leader.team, "{variant}")' in script or f'teamBadge(trailer.team, "{variant}")' in script


def test_comparison_offers_accessible_team_order_swap():
    comparison = (ROOT / "brasileirao" / "comparador-times.html").read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert 'data-swap-comparison hidden' in comparison
    assert 'aria-label="Inverter o primeiro e o segundo time"' in comparison
    assert 'data-compare-control-status aria-live="polite"' in comparison
    assert 'swap.addEventListener("click"' in script
    assert 'teamASelect.value = teamBSelect.value' in script
    assert 'teamBSelect.value = previousA' in script
    assert 'controlStatus.textContent = `Ordem invertida:' in script
    assert ".br-compare-swap[hidden]" in css
    assert ".br-compare-swap:focus-visible" in css
    assert ".br-compare-swap:disabled" in css


def test_comparison_swaps_teams_and_preserves_order_in_url_in_browser():
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from playwright.sync_api import sync_playwright

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(
                f"{base_url}/brasileirao/comparador-times.html?a=flamengo&b=palmeiras",
                wait_until="domcontentloaded",
            )
            swap = page.locator("[data-swap-comparison]")
            swap.wait_for(state="visible")
            assert page.locator("[data-team-a]").input_value() == "flamengo"
            assert page.locator("[data-team-b]").input_value() == "palmeiras"

            swap.click()
            page.wait_for_function("location.search.includes('a=palmeiras') && location.search.includes('b=flamengo')")
            assert page.locator("[data-team-a]").input_value() == "palmeiras"
            assert page.locator("[data-team-b]").input_value() == "flamengo"
            assert "Palmeiras agora é o primeiro time" in page.locator("[data-compare-control-status]").text_content()
            assert "teamlogo/10283.png" in page.locator("[data-team-a-badge]").get_attribute("src")
            assert "teamlogo/9770.png" in page.locator("[data-team-b-badge]").get_attribute("src")

            page.reload(wait_until="domcontentloaded")
            page.locator("[data-swap-comparison]").wait_for(state="visible")
            assert page.locator("[data-team-a]").input_value() == "palmeiras"
            assert page.locator("[data-team-b]").input_value() == "flamengo"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_partial_round_page_shows_results_and_full_upcoming_schedule():
    insights = load("brasileirao_2026_insights.json")
    source_dir = str(ROOT / "brasileirao_2026")
    sys.path.insert(0, source_dir)
    try:
        from build import round_content
    finally:
        sys.path.remove(source_dir)

    source_matches = load("serie_a_2026.json")["matches"][:2]
    matches = [
        {**source_matches[0], "score": "1 x 0", "date": "16/10/2026", "time": "19:00", "stadium": "Estádio A"},
        {**source_matches[1], "score": "-", "date": "17/10/2026", "time": "18:30", "stadium": "Estádio B"},
        {**source_matches[1], "score": "-", "date": "", "time": "", "stadium": ""},
    ]
    summary = {**insights["rounds"][-1], "leader_changed": False}
    table = insights["snapshots"][-1]["table"]
    source = round_content(99, 99, summary, matches, table)

    assert "Agenda e resultados" in source
    assert source.count('data-fixture-status="completed"') == 1
    assert source.count('data-fixture-status="scheduled"') == 2
    assert '<time datetime="2026-10-17T18:30:00-03:00">Sáb, 17 out</time>' in source
    assert "1 de 3 jogos concluídos" in source
    assert 'data-fixture-filter hidden' in source
    assert 'data-fixture-filter-value="completed"' in source
    assert 'data-fixture-filter-value="scheduled"' in source
    assert 'data-fixture-empty role="status" hidden' in source
    assert "Movimentos até aqui" in source
    assert "Classificação após os jogos concluídos" in source
    assert "segue na liderança até aqui" in source
    assert "18h30" in source
    assert "Estádio B" in source
    assert "Data a definir" in source
    assert "Local a definir" in source


def test_round_fixtures_link_both_teams_to_accessible_profiles():
    insights = load("brasileirao_2026_insights.json")
    matches = load("serie_a_2026.json")["matches"]
    current_round = insights["current_round"]
    round_matches = [match for match in matches if int(match["round"]) == current_round]
    source = (ROOT / "brasileirao" / "rodadas" / f"rodada-{current_round}.html").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert source.count('class="br-fixture-team-link"') == len(round_matches) * 2
    for match in round_matches:
        for side in ("home", "away"):
            team = match[side]
            slug = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", team).encode("ascii", "ignore").decode().lower()).strip("-")
            assert f'href="../times/{slug}.html" aria-label="Ver perfil do {team}"' in source
    assert ".br-fixture-team-link:focus-visible" in css
    assert "min-height: 44px" in css


def test_round_pages_offer_persistent_shareable_team_focus():
    insights = load("brasileirao_2026_insights.json")
    current_round = insights["current_round"]
    source = (ROOT / "brasileirao" / "rodadas" / f"rodada-{current_round}.html").read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert 'data-round-team-focus hidden' in source
    assert 'data-round-team-focus-select' in source
    assert 'data-round-team-focus-status aria-live="polite"' in source
    assert 'data-round-fixtures' in source
    assert 'data-team-home=' in source
    assert 'data-team-away=' in source
    assert re.search(r'<script src="../../brasileirao\.js\?v=[0-9a-f]{12}" defer></script>', source)
    assert "function initRoundTeamFocus()" in script
    assert 'url.searchParams.set("time", selected)' in script
    assert 'localStorage.setItem(teamFocusStorageKey, selected)' in script
    assert 'focusedFixture.scrollIntoView' in script
    assert ".br-results li.is-team-focused" in css
    assert '.br-fixture-team-link[aria-current="true"]' in css


def test_round_team_focus_highlights_fixture_and_table_in_browser():
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from playwright.sync_api import sync_playwright

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    insights = load("brasileirao_2026_insights.json")
    current_round = insights["current_round"]
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.goto(
                f"{base_url}/brasileirao/rodadas/rodada-{current_round}.html?time=flamengo",
                wait_until="domcontentloaded",
            )
            select = page.locator("[data-round-team-focus-select]")
            select.wait_for(state="visible")
            assert select.input_value() == "flamengo"
            assert page.locator(".br-fixture.is-team-focused").count() == 1
            assert page.locator(".br-fixture-team-link[aria-current='true']").count() == 1
            assert page.locator(".br-focused-game-label").text_content() == "Jogo do meu time"
            assert "Flamengo:" in page.locator("[data-round-team-focus-status]").text_content()
            assert page.locator("[data-standings-table] tbody tr.is-focused").count() == 1

            select.select_option("palmeiras")
            page.wait_for_function("location.search.includes('time=palmeiras')")
            assert page.evaluate("localStorage.getItem('brasileirao-team-focus')") == "palmeiras"
            assert "Palmeiras:" in page.locator("[data-round-team-focus-status]").text_content()

            page.locator("[data-round-team-focus-clear]").click()
            assert select.input_value() == ""
            assert page.locator(".br-fixture.is-team-focused").count() == 0
            assert page.evaluate("localStorage.getItem('brasileirao-team-focus')") is None
            assert "time=" not in page.url
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_partial_round_filters_results_and_upcoming_games_in_browser():
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from shutil import copyfile
    from tempfile import TemporaryDirectory
    from threading import Thread
    from playwright.sync_api import sync_playwright

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    insights = load("brasileirao_2026_insights.json")
    source_dir = str(ROOT / "brasileirao_2026")
    sys.path.insert(0, source_dir)
    try:
        from build import round_content
    finally:
        sys.path.remove(source_dir)

    source_matches = load("serie_a_2026.json")["matches"][:3]
    matches = [
        {**source_matches[0], "score": "1 x 0", "date": "24/10/2026", "time": "16:30", "stadium": "Estádio A"},
        {**source_matches[1], "score": "-", "date": "26/10/2026", "time": "19:30", "stadium": "Estádio B"},
        {**source_matches[2], "score": "-", "date": "26/10/2026", "time": "20:00", "stadium": "Estádio C"},
    ]
    summary = {**insights["rounds"][-1], "round": 99, "matches": 1, "goals": 1, "leader_changed": False}
    table = insights["snapshots"][-1]["table"]
    content = round_content(99, 99, summary, matches, table)
    selected_team = matches[1]["home"]
    selected_slug = re.sub(
        r"[^a-z0-9]+", "-",
        unicodedata.normalize("NFKD", selected_team).encode("ascii", "ignore").decode().lower(),
    ).strip("-")

    with TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        (temp / "round.html").write_text(
            f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"></head><body><main>{content}</main><script src="brasileirao.js" defer></script></body></html>',
            encoding="utf-8",
        )
        copyfile(ROOT / "brasileirao.js", temp / "brasileirao.js")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temp_dir))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{server.server_port}"

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page()
                page.goto(f"{base_url}/round.html?jogos=proximos", wait_until="domcontentloaded")
                upcoming = page.locator('[data-fixture-filter-value="scheduled"]')
                upcoming.wait_for(state="visible")
                assert upcoming.get_attribute("aria-pressed") == "true"
                assert page.locator(".br-fixture:visible").count() == 2
                assert page.locator(".br-fixture.is-completed:visible").count() == 0
                assert "2 jogos exibidos em próximos jogos." in page.locator("[data-fixture-filter-status]").text_content()

                page.locator('[data-fixture-filter-value="completed"]').click()
                assert page.locator(".br-fixture:visible").count() == 1
                assert page.locator(".br-fixture.is-scheduled:visible").count() == 0
                assert "jogos=resultados" in page.url

                page.locator("[data-round-team-focus-select]").select_option(selected_slug)
                assert page.locator(".br-fixture:visible").count() == 0
                assert page.locator("[data-fixture-empty]").is_visible()
                assert "não corresponde ao filtro atual" in page.locator("[data-round-team-focus-status]").text_content()

                page.locator('[data-fixture-filter-value="all"]').click()
                assert page.locator(".br-fixture:visible").count() == 1
                assert "jogos=" not in page.url
                assert f"time={selected_slug}" in page.url
                assert f"{selected_team}:" in page.locator("[data-round-team-focus-status]").text_content()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


def test_only_home_leader_card_uses_current_leader_color():
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    hub = (ROOT / "brasileirao/index.html").read_text(encoding="utf-8")
    body = re.search(r'<body class="br-page br-home" style="([^"]+)">', home)
    assert body
    color = re.search(r"--br-leader-color:(#[0-9a-f]{6})", body.group(1))
    assert color
    assert '<meta name="theme-color" content="#101714">' in home
    assert "--br-leader-color" not in hub
    assert "br-leader-theme" not in home + hub

    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert "background: var(--br-leader-color)" in css
    assert "color: var(--br-leader-text)" in css
    assert ".br-leader-theme" not in css


def test_team_badges_stay_close_to_team_names():
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"^\.br-team-with-badge \{([^}]+)\}", css, re.MULTILINE)
    assert rule
    assert "gap: clamp(4px, .24em, 12px)" in rule.group(1)



def test_home_leader_name_never_breaks_inside_the_club_name():
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert 'class="br-leader-name"' in home
    assert ".br-ranking-card .br-leader-name" in css
    assert "white-space: nowrap" in css


def test_shared_site_script_loads_plausible_only_on_production():
    source = (ROOT / "site.js").read_text(encoding="utf-8")
    assert "'brasileiraoemrodadas.com.br'" in source
    assert "'www.brasileiraoemrodadas.com.br'" in source
    assert "analyticsHosts.includes(location.hostname)" in source
    assert "https://plausible.io/js/script.js" in source



def test_standings_abbreviations_have_accessible_tooltips():
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    for abbreviation, label in {
        "Pts": "Pontos",
        "J": "Jogos disputados",
        "V": "Vitórias",
        "E": "Empates",
        "D": "Derrotas",
        "SG": "Saldo de gols",
    }.items():
        assert f'"{abbreviation}": "{label}"' in script
    assert 'querySelectorAll("[data-standings-table] thead th")' in script
    assert 'trigger.setAttribute("aria-label"' in script
    assert 'event.key === "Escape"' in script
    assert ".br-tooltip-trigger:focus-visible" in css
    assert ".br-tooltip-bubble" in css



def test_team_finder_is_accessible_progressive_and_filters_names():
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    hub = (ROOT / "brasileirao/index.html").read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    for source, suffix in ((home, "home"), (hub, "hub")):
        assert f'id="team-search-{suffix}"' in source
        assert f'aria-controls="team-list-{suffix}"' in source
        assert f'aria-describedby="team-search-status-{suffix}"' in source
        assert 'data-team-finder' in source
        assert source.count('class="br-team-chip"') == 20

    assert re.search(r'<script src="../brasileirao\.js\?v=[0-9a-f]{12}" defer></script>', hub)
    assert 'normalize("NFD")' in script
    assert '.includes(query)' in script
    assert 'event.key === "Escape"' in script
    assert 'event.key === "ArrowDown"' in script
    assert 'event.key === "Enter"' in script
    assert 'event.key === "ArrowUp"' in script
    assert "location.assign(only.href)" in script
    assert 'visible === 1 ? "time encontrado" : "times encontrados"' in script
    assert ".br-team-chip[hidden]" in css
    assert ".br-team-search-row:focus-within" in css


def test_generated_pages_version_static_assets_by_content():
    def version(name):
        return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()[:12]

    classification = (ROOT / "brasileirao" / "classificacao-rodada-a-rodada.html").read_text(encoding="utf-8")
    team_page = (ROOT / "brasileirao" / "times" / "flamengo.html").read_text(encoding="utf-8")

    for source, depth in ((classification, "../"), (team_page, "../../")):
        assert f'href="{depth}style.css?v={version("style.css")}"' in source
        assert f'src="{depth}brasileirao.js?v={version("brasileirao.js")}"' in source
        assert f'src="{depth}site.js?v={version("site.js")}"' in source
    assert f'href="../../brasileirao-team-pages.css?v={version("brasileirao-team-pages.css")}"' in team_page


def test_team_finder_filters_accent_insensitively_in_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto((ROOT / "brasileirao/index.html").as_uri(), wait_until="domcontentloaded")
        search = page.locator("#team-search-hub")
        assert search.is_visible()

        search.fill("sao")
        visible = page.locator("#team-list-hub .br-team-chip:visible")
        assert visible.count() == 1
        assert "São Paulo" in visible.first.text_content()
        assert page.locator("#team-search-status-hub").text_content() == "1 time encontrado."

        search.press("ArrowDown")
        assert visible.first.evaluate("element => element === document.activeElement")
        visible.first.press("ArrowUp")
        assert search.evaluate("element => element === document.activeElement")
        search.press("Enter")
        page.wait_for_url("**/times/sao-paulo.html")
        page.go_back(wait_until="domcontentloaded")
        search = page.locator("#team-search-hub")
        assert search.is_visible()

        search.fill("time inexistente")
        assert page.locator("#team-list-hub .br-team-chip:visible").count() == 0
        assert page.locator("#team-empty-hub").is_visible()

        page.locator("[data-team-search-clear]").click()
        assert page.locator("#team-list-hub .br-team-chip:visible").count() == 20
        assert page.locator("#team-search-status-hub").text_content() == "20 times disponíveis."
        browser.close()


def test_round_archive_jump_is_accessible_and_preserves_static_links():
    insights = load("brasileirao_2026_insights.json")
    current_round = insights["current_round"]
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    hub = (ROOT / "brasileirao/index.html").read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    for source, suffix, prefix in (
        (home, "home", "brasileirao/rodadas/"),
        (hub, "hub", "rodadas/"),
    ):
        assert 'data-round-jump' in source
        assert 'hidden novalidate' in source
        assert f'data-round-prefix="{prefix}"' in source
        assert f'id="round-jump-{suffix}"' in source
        assert f'max="{current_round}"' in source
        assert f'aria-describedby="round-jump-status-{suffix}"' in source
        assert source.count('class="br-round-links"') == 1
        assert source.count('Rodada ') >= current_round

    assert 'form.hidden = false' in script
    assert 'input.setAttribute("aria-invalid", "true")' in script
    assert 'Escolha uma rodada entre ${minimum} e ${maximum}.' in script
    assert 'location.assign(new URL(' in script
    assert 'roundResumeStorageKey = "brasileirao:last-visited-round"' in script
    assert 'location.pathname.match(/\\/rodadas\\/rodada-(\\d+)\\.html$/)' in script
    assert 'resume.dataset.roundResume = ""' in script
    assert 'Última rodada visitada' in script
    assert '.br-round-jump input:focus-visible' in css
    assert '.br-round-jump input[aria-invalid="true"]' in css
    assert '.br-round-resume:focus-visible' in css


def test_round_archive_jump_validates_and_opens_round_in_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto((ROOT / "brasileirao/index.html").as_uri(), wait_until="domcontentloaded")
        jump = page.locator("#round-jump-hub")
        assert jump.is_visible()

        jump.fill("999")
        page.locator("[data-round-jump] button").click()
        assert jump.get_attribute("aria-invalid") == "true"
        assert "Escolha uma rodada entre" in page.locator("#round-jump-status-hub").text_content()

        jump.fill("2")
        page.locator("[data-round-jump] button").click()
        page.wait_for_url("**/rodadas/rodada-2.html")
        assert page.url.endswith("/rodadas/rodada-2.html")
        browser.close()


def test_round_archive_offers_resume_link_for_last_visited_round_in_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto((ROOT / "brasileirao/index.html").as_uri(), wait_until="domcontentloaded")
        page.evaluate("localStorage.setItem('brasileirao:last-visited-round', '12')")
        page.reload(wait_until="domcontentloaded")

        resume = page.locator("[data-round-resume]")
        assert resume.is_visible()
        assert resume.get_attribute("aria-label") == "Continuar na rodada 12, última rodada visitada"
        assert resume.get_attribute("href").endswith("/rodadas/rodada-12.html")
        assert resume.locator("strong").text_content() == "Continuar na rodada 12"
        browser.close()


def test_scorer_finder_is_accessible_progressive_and_keeps_static_fallback():
    page = (ROOT / "brasileirao" / "artilharia-rodada-a-rodada.html").read_text(encoding="utf-8")
    script = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert 'data-scorer-finder hidden' in page
    assert 'id="scorer-search"' in page
    assert 'aria-controls="scorer-table-body"' in page
    assert 'aria-describedby="scorer-search-status"' in page
    assert 'data-scorer-empty hidden' in page
    assert page.count("<tr>") > 1
    assert "function initScorerFinder(table)" in script
    assert "normalizeTeamSearch(playerAndTeam).includes(query)" in script
    assert 'visible === 1 ? "jogador encontrado" : "jogadores encontrados"' in script
    assert "applyScorerFilter();" in script
    assert ".br-scorer-search-row:focus-within" in css
    assert ".br-scorer-table tbody tr[hidden]" in css



def test_round_selectors_keep_shareable_url_state():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    assert 'searchParams.get("rodada")' in source
    assert 'searchParams.set("rodada", select.value)' in source
    assert 'history.pushState({ rodada: select.value }' in source
    assert source.count('window.addEventListener("popstate"') >= 2
    assert source.count("restoreRoundFromUrl(roundSelect, defaultRound)") == 2
    assert source.count("restoreRoundFromUrl(scorerSelect, defaultRound)") == 2
    assert 'hasRoundOption(select, requested)' in source


def test_round_views_offer_accessible_native_share_with_copy_fallback():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert 'data-round-share-button' in source
    assert 'data-round-share-status aria-live="polite"' in source
    assert 'navigator.share(shareData)' in source
    assert 'navigator.clipboard.writeText(shareUrl.href)' in source
    assert 'shareUrl.searchParams.set("time", focusedTeam)' in source
    assert source.count("initRoundShare(") == 3
    assert ".br-view-share button:focus-visible" in css
    assert ".br-view-share-status" in css


def test_round_steppers_are_accessible_and_keep_the_select_as_fallback():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert 'navigation.setAttribute("aria-label", "Navegação entre rodadas")' in source
    assert 'data-round-previous' in source
    assert 'data-round-current' in source
    assert 'data-round-next' in source
    assert 'select.dispatchEvent(new Event("change", { bubbles: true }))' in source
    assert "previous.disabled = !previousOption" in source
    assert "next.disabled = !nextOption" in source
    assert "select.selectedIndex = select.options.length - 1" in source
    assert "current.hidden = !currentOption || select.value === currentOption.value" in source
    assert source.count("initRoundStepper(") == 3
    assert ".br-round-stepper .br-round-current[hidden]" in css
    assert ".br-round-stepper button:disabled" in css
    assert ".br-round-stepper button:focus-visible" in css


def test_round_archive_has_progressive_previous_and_next_navigation():
    insights = load("brasileirao_2026_insights.json")
    current_round = insights["current_round"]
    first = (ROOT / "brasileirao/rodadas/rodada-1.html").read_text(encoding="utf-8")
    middle = (ROOT / "brasileirao/rodadas/rodada-2.html").read_text(encoding="utf-8")
    latest = (ROOT / "brasileirao/rodadas" / f"rodada-{current_round}.html").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    for source in (first, middle, latest):
        assert 'aria-label="Navegação entre resumos de rodadas"' in source
        assert 'href="../index.html#rodadas"' in source
        assert "Todas as rodadas" in source
    assert 'rel="prev"' not in first
    assert 'rel="next" href="rodada-2.html"' in first
    assert 'rel="prev" href="rodada-1.html"' in middle
    assert 'rel="next" href="rodada-3.html"' in middle
    assert f'aria-current="page">Rodada {current_round} de {current_round}' in latest
    assert 'rel="next"' not in latest
    assert f'rel="prev" href="rodada-{current_round - 1}.html"' in latest
    assert ".br-round-pagination a:focus-visible" in css
    assert "grid-template-columns: 1fr auto 1fr" in css




def test_wide_tables_offer_accessible_scroll_controls():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert 'wrapper.setAttribute("role", "region")' in source
    assert 'data-table-scroll-previous' in source
    assert 'data-table-scroll-next' in source
    assert 'ResizeObserver' in source
    assert 'prefers-reduced-motion: reduce' in source
    assert ".br-table-scroll-tools button:focus-visible" in css
    assert '.br-table-wrap[tabindex="0"]:focus-visible' in css
    assert ".br-table-scroll-tools[hidden]" in css
    assert ".br-table[data-standings-table]" in css
    assert "width: 720px" in css
    assert "min-width: 720px" in css
    assert ".br-analysis-grid > *" in css


def test_mobile_standings_keep_position_and_team_visible_while_scrolling():
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert '.br-table[data-standings-table] :is(th, td):first-child' in css
    assert '.br-table[data-standings-table] :is(th, td):nth-child(2)' in css
    assert "position: sticky" in css
    assert "--br-standings-position-width" in css


def test_standings_team_focus_is_accessible_persistent_and_shareable():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert 'data-team-focus-select' in source
    assert 'data-team-focus-clear' in source
    assert 'aria-live="polite"' in source
    assert 'searchParams.set("time", selected)' in source
    assert 'localStorage.setItem(teamFocusStorageKey, selected)' in source
    assert 'link.setAttribute("aria-current", "true")' in source
    assert 'document.querySelectorAll("[data-upcoming-fixture]")' in source
    assert 'selectedFixture?.closest(".br-upcoming-more")' in source
    assert 'Próximo jogo:' in source
    assert 'multiChart(activeSnapshot.table, data.snapshots, activeSnapshot.round, focusedTeam)' in source
    assert 'data-chart-team=' in source
    assert 'aria-current="true"' in source
    assert '>Destacado</small>' in source
    assert 'textContent.match(/\\d+/)' in source
    assert 'prefers-reduced-motion: reduce' in source
    assert ".br-table tbody tr.is-focused" in css
    assert ".br-multi-chart polyline.is-team-focused" in css
    assert ".br-chart-legend li.is-team-focused" in css
    assert ".br-team-focus a:focus-visible" in css
    assert "@media (max-width: 720px)" in css


def test_upcoming_schedule_adds_local_relative_dates_progressively():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    classification = (ROOT / "brasileirao" / "classificacao-rodada-a-rodada.html").read_text(encoding="utf-8")

    assert 'function initUpcomingRelativeDates()' in source
    assert 'timeZone: "America/Sao_Paulo"' in source
    assert 'daysAway === 0 ? "Hoje" : daysAway === 1 ? "Amanhã"' in source
    assert 'label.className = "br-upcoming-relative"' in source
    assert classification.count('<time datetime="') >= classification.count("data-upcoming-fixture")
    # Future rounds have no page yet; only fixtures with an existing page are links.
    sys.path.insert(0, str(ROOT / "brasileirao_2026"))
    try:
        from build import upcoming_schedule_html
    finally:
        sys.path.pop(0)

    fixture = {"round": 37, "home": "Palmeiras", "away": "Flamengo",
               "date": "29/11/2026", "time": "16:00", "score": "-"}
    linked = upcoming_schedule_html([fixture], current_round=37)
    future = upcoming_schedule_html([fixture], current_round=36)
    assert re.search(r'aria-label="Ver rodada 37: Palmeiras x Flamengo, .+ às 16h00"', linked)
    assert 'href="rodadas/rodada-37.html"' in linked
    assert 'class="br-upcoming-card"' in future
    assert 'href="rodadas/rodada-37.html"' not in future
    assert '<time datetime="2026-11-29T16:00:00-03:00">' in linked
    assert '<time datetime="2026-11-29T16:00:00-03:00">' in future


def test_mobile_navigation_is_accessible_and_progressively_enhanced():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")

    assert 'function initMobileNavigation()' in source
    assert 'toggle.setAttribute("aria-controls", nav.id)' in source
    assert 'toggle.setAttribute("aria-expanded", "false")' in source
    assert 'event.key === "Escape"' in source
    assert 'matchMedia("(min-width: 721px)")' in source
    assert ".br-nav-toggle { display: none; }" in css
    assert ".br-nav-enhanced nav[data-open] { display: grid; }" in css
    assert ".br-nav-enhanced .br-nav-toggle:focus-visible" in css


def test_round_views_expose_loading_and_recoverable_error_states():
    source = (ROOT / "brasileirao.js").read_text(encoding="utf-8")
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    assert 'target.setAttribute("aria-busy", "true")' in source
    assert 'role="status"' in source
    assert 'role="alert"' in source
    assert 'data-round-reload' in source
    assert source.count('setRoundViewState(') == 7
    assert ".br-load-state" in css
    assert "@keyframes br-spin" in css
    assert "@media (prefers-reduced-motion: reduce)" in css


def test_round_selectors_restore_url_and_browser_history():
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    from playwright.sync_api import sync_playwright

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        partial(QuietHandler, directory=str(ROOT)),
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.add_init_script("""
              Object.defineProperty(navigator, "share", { configurable: true, value: undefined });
              Object.defineProperty(navigator, "clipboard", {
                configurable: true,
                value: { writeText: async value => { window.__copiedUrl = value; } },
              });
            """)

            page.goto(
                f"{base_url}/brasileirao/classificacao-rodada-a-rodada.html?rodada=10",
                wait_until="domcontentloaded",
            )
            standings = page.locator("[data-round-select]")
            page.wait_for_function("document.querySelector('[data-round-select]').value === '10'")
            current_round = str(load("brasileirao_2026_insights.json")["current_round"])
            current_round_button = page.locator("[data-round-current]")
            assert current_round_button.is_visible()
            current_round_button.click()
            page.wait_for_url(f"**?rodada={current_round}")
            assert standings.input_value() == current_round
            assert current_round_button.is_hidden()
            page.go_back()
            page.wait_for_function("document.querySelector('[data-round-select]').value === '10'")
            assert current_round_button.is_visible()
            movement = page.locator("[data-standings-table] .br-position-movement")
            assert movement.count() == 20
            assert page.locator("[data-standings-table] .br-position-movement.is-up, [data-standings-table] .br-position-movement.is-down").count() > 0
            standings.select_option("11")
            page.wait_for_url("**?rodada=11")
            page.go_back()
            page.wait_for_function("document.querySelector('[data-round-select]').value === '10'")

            team_focus = page.locator("[data-team-focus-select]")
            assert team_focus.is_visible()
            team_focus.select_option("flamengo")
            page.wait_for_url("**time=flamengo")
            focused_row = page.locator("[data-standings-table] tbody tr.is-focused")
            assert focused_row.count() == 1
            assert "Flamengo" in focused_row.text_content()
            assert focused_row.locator("th a").get_attribute("aria-current") == "true"
            focus_status = page.locator("[data-team-focus-status]").text_content()
            assert focus_status.startswith("Flamengo: ")
            assert "º lugar" in focus_status
            assert "•º" not in focus_status
            focused_fixture = page.locator(".br-upcoming-fixture.is-focused")
            if page.locator("[data-season-complete]").count():
                assert focused_fixture.count() == 0
                assert "Temporada concluída." in page.locator("[data-team-focus-status]").text_content()
            else:
                assert focused_fixture.count() == 1
                assert focused_fixture.is_visible()
                assert "Flamengo" in focused_fixture.text_content()
                assert focused_fixture.locator("[data-upcoming-focus-label]").is_visible()
                collapsed_schedule = focused_fixture.locator("xpath=ancestor::details[contains(@class, 'br-upcoming-more')]")
                if collapsed_schedule.count():
                    assert collapsed_schedule.get_attribute("open") == ""
                assert "Próximo jogo:" in page.locator("[data-team-focus-status]").text_content()
            assert page.evaluate("localStorage.getItem('brasileirao-team-focus')") == "flamengo"

            team_focus.select_option("chapecoense")
            page.wait_for_url("**time=chapecoense")
            focused_chart_line = page.locator('.br-multi-chart polyline[data-chart-team="chapecoense"]')
            focused_chart_legend = page.locator('.br-chart-legend li[data-chart-team="chapecoense"]')
            assert focused_chart_line.count() == 1
            assert focused_chart_line.get_attribute("class") == "is-team-focused"
            assert focused_chart_legend.get_attribute("aria-current") == "true"
            assert "Destacado" in focused_chart_legend.text_content()
            assert page.locator(".br-chart-legend li").count() == 8

            clear_focus = page.locator("[data-team-focus-clear]")
            assert clear_focus.is_visible()
            clear_focus.click()
            page.wait_for_function("!new URL(location.href).searchParams.has('time')")
            assert team_focus.input_value() == ""
            assert focused_row.count() == 0
            assert focused_fixture.count() == 0
            assert page.evaluate("localStorage.getItem('brasileirao-team-focus')") is None
            assert team_focus.evaluate("element => element === document.activeElement")

            team_focus.select_option("flamengo")
            page.wait_for_url("**time=flamengo")

            standings.select_option("12")
            page.wait_for_url("**rodada=12&time=flamengo")
            assert "Flamengo" in page.locator("[data-standings-table] tbody tr.is-focused").text_content()

            page.goto(
                f"{base_url}/brasileirao/classificacao-rodada-a-rodada.html?rodada=12",
                wait_until="domcontentloaded",
            )
            page.wait_for_function("document.querySelector('[data-team-focus-select]').value === 'flamengo'")
            assert "Flamengo" in page.locator("[data-standings-table] tbody tr.is-focused").text_content()
            standings_share = page.locator("[data-round-share-button]")
            assert standings_share.is_visible()
            standings_share.click()
            page.wait_for_function("window.__copiedUrl?.includes('rodada=12')")
            assert "time=flamengo" in page.evaluate("window.__copiedUrl")
            assert page.locator("[data-round-share-status]").text_content() == "Link copiado."

            page.goto(
                f"{base_url}/brasileirao/artilharia-rodada-a-rodada.html?rodada=5",
                wait_until="domcontentloaded",
            )
            scorers = page.locator("[data-scorer-round-select]")
            page.wait_for_function("document.querySelector('[data-scorer-round-select]').value === '5'")
            scorer_finder = page.locator("[data-scorer-finder]")
            scorer_finder.wait_for(state="visible")
            scorer_search = page.locator("[data-scorer-search]")
            total_scorers = page.locator("[data-scorer-table] tbody tr").count()
            scorer_search.fill("vinicius")
            visible_scorers = page.locator("[data-scorer-table] tbody tr:visible")
            assert visible_scorers.count() == 1
            assert "Carlos Vinícius" in visible_scorers.first.text_content()
            assert page.locator("#scorer-search-status").text_content() == "1 jogador encontrado."

            scorer_search.fill("jogador inexistente")
            assert visible_scorers.count() == 0
            assert page.locator("[data-scorer-empty]").is_visible()
            scorer_search.press("Escape")
            assert scorer_search.input_value() == ""
            assert visible_scorers.count() == total_scorers

            scorer_search.fill("palmeiras")
            previous = page.locator("[data-round-previous]")
            next_round = page.locator("[data-round-next]")
            assert previous.is_visible()
            assert next_round.is_visible()
            next_round.click()
            page.wait_for_url("**?rodada=6")
            assert scorers.input_value() == "6"
            assert scorer_search.input_value() == "palmeiras"
            assert visible_scorers.count() > 0
            page.go_back()
            page.wait_for_function("document.querySelector('[data-scorer-round-select]').value === '5'")
            page.locator("[data-round-share-button]").click()
            page.wait_for_function("window.__copiedUrl?.includes('rodada=5')")
            assert page.locator("[data-round-share-status]").text_content() == "Link copiado."

            mobile_page = browser.new_page(viewport={"width": 390, "height": 844})
            mobile_page.bring_to_front()
            mobile_page.goto(
                f"{base_url}/brasileirao/classificacao-rodada-a-rodada.html",
                wait_until="domcontentloaded",
            )
            menu_toggle = mobile_page.locator(".br-nav-toggle")
            primary_nav = mobile_page.locator(".br-nav nav")
            assert menu_toggle.is_visible()
            assert menu_toggle.get_attribute("aria-expanded") == "false"
            assert primary_nav.is_hidden()
            menu_toggle.click()
            assert menu_toggle.get_attribute("aria-expanded") == "true"
            assert primary_nav.is_visible()
            mobile_page.keyboard.press("Escape")
            assert menu_toggle.get_attribute("aria-expanded") == "false"
            assert primary_nav.is_hidden()
            assert menu_toggle.evaluate("element => element === document.activeElement")

            scroll_tools = mobile_page.locator("[data-table-scroll-tools]").first
            scroll_tools.wait_for(state="visible")
            scroll_previous = scroll_tools.locator("[data-table-scroll-previous]")
            scroll_next = scroll_tools.locator("[data-table-scroll-next]")
            first_row = mobile_page.locator("[data-standings-table] tbody tr").first
            position_cell = first_row.locator("td").first
            team_cell = first_row.locator('th[scope="row"]')
            points_cell = first_row.locator("td").nth(1)
            position_before = position_cell.bounding_box()
            team_before = team_cell.bounding_box()
            points_before = points_cell.bounding_box()
            assert mobile_page.evaluate("el => getComputedStyle(el).position", position_cell.element_handle()) == "sticky"
            assert mobile_page.evaluate("el => getComputedStyle(el).position", team_cell.element_handle()) == "sticky"
            assert scroll_previous.is_disabled()
            assert scroll_next.is_enabled()
            scroll_next.click()
            mobile_page.wait_for_function(
                "document.querySelector('.br-table-wrap').scrollLeft > 50"
            )
            mobile_page.wait_for_function(
                "!document.querySelector('[data-table-scroll-previous]').disabled"
            )
            assert scroll_previous.is_enabled()
            position_after = position_cell.bounding_box()
            team_after = team_cell.bounding_box()
            points_after = points_cell.bounding_box()
            assert abs(position_after["x"] - position_before["x"]) < 1
            assert abs(team_after["x"] - team_before["x"]) < 1
            assert points_after["x"] < points_before["x"] - 50

            error_page = browser.new_page()
            error_page.route(
                "**/data/brasileirao_2026_insights.json",
                lambda route: route.fulfill(status=503, body="{}"),
            )
            error_page.goto(
                f"{base_url}/brasileirao/classificacao-rodada-a-rodada.html",
                wait_until="domcontentloaded",
            )
            alert = error_page.locator(".br-load-error[role='alert']")
            assert alert.is_visible()
            assert error_page.locator("[data-round-select]").is_disabled()
            assert error_page.locator("[data-round-reload]").is_visible()

            no_js_context = browser.new_context(
                java_script_enabled=False,
                viewport={"width": 390, "height": 844},
            )
            no_js_page = no_js_context.new_page()
            no_js_page.goto(
                f"{base_url}/brasileirao/classificacao-rodada-a-rodada.html",
                wait_until="domcontentloaded",
            )
            assert no_js_page.locator(".br-nav nav").is_visible()
            assert no_js_page.locator(".br-nav-toggle").count() == 0
            no_js_context.close()

            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
