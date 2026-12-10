#!/usr/bin/env python3
"""Camada editorial para priorizar insights mais fortes no post diário."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from PIL import Image

import instagram_daily
import instagram_matchday


HIGH_PRIORITY_KINDS = {"leader", "g4", "z4", "upset"}

DERBY_NAMES = {
    frozenset(("Athletico-PR", "Coritiba")): "Atletiba",
    frozenset(("Atlético-MG", "Cruzeiro")): "Clássico Mineiro",
    frozenset(("Bahia", "Vitória")): "Ba-Vi",
    frozenset(("Botafogo", "Flamengo")): "Clássico da Rivalidade",
    frozenset(("Botafogo", "Fluminense")): "Clássico Vovô",
    frozenset(("Botafogo", "Vasco")): "Clássico da Amizade",
    frozenset(("Corinthians", "Palmeiras")): "Dérbi Paulista",
    frozenset(("Corinthians", "Santos")): "Clássico Alvinegro",
    frozenset(("Corinthians", "São Paulo")): "Majestoso",
    frozenset(("Flamengo", "Fluminense")): "Fla-Flu",
    frozenset(("Flamengo", "Vasco")): "Clássico dos Milhões",
    frozenset(("Fluminense", "Vasco")): "Clássico dos Gigantes",
    frozenset(("Grêmio", "Internacional")): "Gre-Nal",
    frozenset(("Palmeiras", "Santos")): "Clássico da Saudade",
    frozenset(("Palmeiras", "São Paulo")): "Choque-Rei",
    frozenset(("Santos", "São Paulo")): "San-São",
}


def _join_pt(items: list[str]) -> str:
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} e {items[-1]}"


def _period_noun(matches: list[dict]) -> str:
    """Usa 'bloco' quando o recorte reúne jogos de mais de uma data."""
    dates = {str(match.get("date", "")).strip() for match in matches if str(match.get("date", "")).strip()}
    return "bloco" if len(dates) > 1 else "dia"


def derby_day_spotlight(matches: list[dict], minimum_derbies: int = 2) -> dict | None:
    """Destaca datas com vários clássicos concluídos, sem depender de imagens dos jogos."""
    derbies = []
    for match in matches:
        if not instagram_daily._score(match.get("score", "")):
            continue
        name = DERBY_NAMES.get(frozenset((match.get("home", ""), match.get("away", ""))))
        if name:
            derbies.append({"name": name, "home": match["home"], "away": match["away"], "score": match["score"]})
    if len(derbies) < minimum_derbies:
        return None
    names = [item["name"] for item in derbies]
    results = [f"{item['home']} {item['score']} {item['away']}" for item in derbies]
    period = _period_noun(matches)
    label = "BLOCO DE CLÁSSICOS" if period == "bloco" else "DIA DE CLÁSSICOS"
    caption_lead = "Bloco de clássicos" if period == "bloco" else "Dia de clássicos"
    return {
        "kind":"derby_day",
        "label":label,
        "text":f"{len(derbies)} clássicos no mesmo {period} • {_join_pt(names)}",
        "caption":f"{caption_lead}: {'; '.join(results)}.",
        "derbies":names,
        "results":results,
        "count":len(derbies),
    }


def high_scoring_match_spotlight(matches: list[dict], minimum_goals: int = 5) -> dict | None:
    candidates = []
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score:
            continue
        total_goals = score[0] + score[1]
        if total_goals >= minimum_goals:
            candidates.append((total_goals, abs(score[0] - score[1]), match))
    if not candidates:
        return None
    total_goals, _, match = max(candidates, key=lambda item: (item[0], -item[1], item[2].get("home", "")))
    return {"kind":"goal_fest","label":"CHUVA DE GOLS","text":f"{match['home']} {match['score']} {match['away']} • {total_goals} gols","caption":f"Chuva de gols: {match['home']} {match['score']} {match['away']} teve {total_goals} gols no placar.","home":match.get("home", ""),"away":match.get("away", ""),"score":match.get("score", ""),"goals":total_goals}


def title_rivals_win_spotlight(
    insights: dict,
    matches: list[dict],
    maximum_gap: int = 6,
) -> dict | None:
    """Destaca blocos em que líder e vice vencem e mantêm a corrida pelo título acesa."""
    snapshot, _ = instagram_daily.current_snapshot(insights)
    table = snapshot.get("table", [])
    if len(table) < 2:
        return None

    leader, runner_up = table[:2]
    leader_name, runner_up_name = leader["team"], runner_up["team"]
    gap = int(leader["points"]) - int(runner_up["points"])
    if gap < 0 or gap > maximum_gap:
        return None

    wins = {}
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score or score[0] == score[1]:
            continue
        winner = match["home"] if score[0] > score[1] else match["away"]
        if winner in {leader_name, runner_up_name}:
            wins[winner] = match
    if set(wins) != {leader_name, runner_up_name}:
        return None

    results = [
        f"{wins[team]['home']} {wins[team]['score']} {wins[team]['away']}"
        for team in (leader_name, runner_up_name)
    ]
    if gap == 0:
        gap_text = "seguem empatados em pontos"
        caption_gap = "A disputa segue empatada em pontos."
    else:
        unit = "ponto" if gap == 1 else "pontos"
        gap_text = f"{gap} {unit} {'separa' if gap == 1 else 'separam'} os dois"
        caption_gap = f"A diferença entre eles segue em {gap} {unit}."
    return {
        "kind": "title_rivals_win",
        "label": "CORRIDA ACESA",
        "text": f"{leader_name} e {runner_up_name} venceram • {gap_text}",
        "caption": f"Corrida acesa: líder e vice venceram no bloco — {'; '.join(results)}. {caption_gap}",
        "leader": leader_name,
        "runner_up": runner_up_name,
        "gap": gap,
        "results": results,
    }


def multi_goal_scorer_spotlight(
    matches: list[dict],
    scorer_data: dict | None,
    minimum_goals: int = 2,
) -> dict | None:
    """Destaca um jogador que marcou duas ou mais vezes no mesmo jogo do bloco."""
    scorer_matches = (scorer_data or {}).get("matches", {})
    candidates = []
    for match in matches:
        match_scorers = scorer_matches.get(match.get("url", ""), {})
        score = instagram_daily._score(match.get("score", ""))
        if not score:
            continue
        for side_index, side in enumerate(("home", "away")):
            team = match.get(side, "")
            team_goals = score[side_index]
            for scorer in match_scorers.get(side, []):
                goals = int(scorer.get("goals") or 1)
                if scorer.get("own_goal") or goals < minimum_goals:
                    continue
                candidates.append({
                    "player": scorer.get("name", ""),
                    "team": team,
                    "goals": goals,
                    "team_goals": team_goals,
                    "home": match.get("home", ""),
                    "away": match.get("away", ""),
                    "score": match.get("score", ""),
                })
    if not candidates:
        return None

    best = min(
        candidates,
        key=lambda item: (
            -item["goals"],
            -(item["goals"] / max(item["team_goals"], 1)),
            item["player"],
        ),
    )
    hat_trick = best["goals"] >= 3
    lead = "Hat-trick" if hat_trick else "Dois dele"
    return {
        "kind": "multi_goal_scorer",
        "label": "HAT-TRICK" if hat_trick else "DOIS DELE",
        "text": f"{best['player']} • {best['goals']} gols pelo {best['team']}",
        "caption": (
            f"{lead}: {best['player']} marcou {best['goals']} vezes em "
            f"{best['home']} {best['score']} {best['away']}."
        ),
        **best,
    }


def scorer_race_spotlight(
    insights: dict,
    matches: list[dict],
    scorer_data: dict | None,
    maximum_gap: int = 1,
) -> dict | None:
    """Destaca quem marcou no bloco e entrou de vez na corrida pela artilharia."""
    round_numbers = {int(match.get("round") or 0) for match in matches if match.get("round")}
    if len(round_numbers) != 1:
        return None
    round_number = round_numbers.pop()
    histories = {int(item.get("round") or 0): item.get("ranking", []) for item in insights.get("scorers", [])}
    current = histories.get(round_number, [])
    if not current:
        return None

    previous = histories.get(round_number - 1, [])
    current_by_name = {str(row.get("name") or ""): row for row in current}
    previous_by_name = {str(row.get("name") or ""): row for row in previous}
    leader_goals = max(int(row.get("goals") or 0) for row in current)
    previous_leader_goals = max((int(row.get("goals") or 0) for row in previous), default=0)
    previous_leaders = {
        str(row.get("name") or "")
        for row in previous
        if int(row.get("goals") or 0) == previous_leader_goals
    }

    block_scorers: dict[str, dict] = {}
    scorer_matches = (scorer_data or {}).get("matches", {})
    for match in matches:
        match_scorers = scorer_matches.get(match.get("url", ""), {})
        for side in ("home", "away"):
            for scorer in match_scorers.get(side, []):
                name = str(scorer.get("name") or "").strip()
                if not name or scorer.get("own_goal"):
                    continue
                item = block_scorers.setdefault(name, {"team": match.get(side, ""), "goals_in_block": 0})
                item["goals_in_block"] += int(scorer.get("goals") or 1)

    candidates = []
    for player, block in block_scorers.items():
        row = current_by_name.get(player)
        if not row:
            continue
        goals = int(row.get("goals") or 0)
        previous_goals = int(previous_by_name.get(player, {}).get("goals") or 0)
        gap = leader_goals - goals
        if gap > maximum_gap or goals <= previous_goals:
            continue
        candidates.append({
            "player": player,
            "team": str(row.get("team") or block["team"]),
            "goals": goals,
            "goals_in_block": block["goals_in_block"],
            "gap": gap,
            "previous_leader": player in previous_leaders,
        })
    if not candidates:
        return None

    best = min(candidates, key=lambda item: (item["gap"], item["previous_leader"], -item["goals_in_block"], item["player"]))
    leaders = [str(row.get("name") or "") for row in current if int(row.get("goals") or 0) == leader_goals]
    rivals = [name for name in leaders if name != best["player"]]
    other_rows = [row for row in current if str(row.get("name") or "") != best["player"]]
    closest_goals = max((int(row.get("goals") or 0) for row in other_rows), default=0)
    closest_rivals = [
        str(row.get("name") or "")
        for row in other_rows
        if int(row.get("goals") or 0) == closest_goals
    ]
    if best["gap"] == 0 and not best["previous_leader"]:
        if rivals:
            label = "ARTILHARIA EMPATADA"
            text = f"{best['player']} chegou a {best['goals']} gols • mesma marca de {_join_pt(rivals)}"
            caption = f"Artilharia empatada: {best['player']} marcou pelo {best['team']} e chegou a {best['goals']} gols, mesma marca de {_join_pt(rivals)}."
        else:
            label = "NOVO ARTILHEIRO"
            text = f"{best['player']} • {best['goals']} gols • liderança isolada"
            caption = f"Novo artilheiro: {best['player']} marcou pelo {best['team']}, chegou a {best['goals']} gols e assumiu sozinho a liderança da corrida."
    elif best["gap"] == 0:
        label = "ARTILHEIRO MARCOU"
        text = f"{best['player']} • {best['goals']} gols no Brasileirão"
        caption = f"Artilheiro marcou: {best['player']} balançou a rede pelo {best['team']} e chegou a {best['goals']} gols no campeonato."
    else:
        label = "NA COLA DO ARTILHEIRO"
        text = f"{best['player']} • {best['goals']} gols • a 1 do topo"
        caption = f"Na cola da artilharia: {best['player']} marcou pelo {best['team']}, chegou a {best['goals']} gols e ficou a um de {_join_pt(leaders)}."
    return {
        "kind": "scorer_race",
        "label": label,
        "text": text,
        "caption": caption,
        "rivals": rivals or closest_rivals,
        **best,
    }


def collective_attack_spotlight(
    matches: list[dict],
    scorer_data: dict | None,
    minimum_scorers: int = 3,
) -> dict | None:
    """Destaca uma equipe que distribuiu seus gols entre vários jogadores no mesmo jogo."""
    scorer_matches = (scorer_data or {}).get("matches", {})
    candidates = []
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score:
            continue
        match_scorers = scorer_matches.get(match.get("url", ""), {})
        for side_index, side in enumerate(("home", "away")):
            team_goals = score[side_index]
            scorers = []
            for scorer in match_scorers.get(side, []):
                name = str(scorer.get("name") or "").strip()
                if scorer.get("own_goal") or not name or name in scorers:
                    continue
                scorers.append(name)
            if len(scorers) < minimum_scorers:
                continue
            candidates.append({
                "team": match.get(side, ""),
                "team_goals": team_goals,
                "scorers": scorers,
                "scorer_count": len(scorers),
                "home": match.get("home", ""),
                "away": match.get("away", ""),
                "score": match.get("score", ""),
            })
    if not candidates:
        return None

    best = min(
        candidates,
        key=lambda item: (-item["scorer_count"], -item["team_goals"], item["team"]),
    )
    scorer_word = "autores" if best["scorer_count"] != 1 else "autor"
    return {
        "kind": "collective_attack",
        "label": "ATAQUE COLETIVO",
        "text": f"{best['team']} • {best['team_goals']} gols, {best['scorer_count']} {scorer_word}",
        "caption": (
            f"Ataque coletivo: {_join_pt(best['scorers'])} marcaram pelo {best['team']} em "
            f"{best['home']} {best['score']} {best['away']}."
        ),
        **best,
    }


def rout_wave_spotlight(
    matches: list[dict],
    minimum_matches: int = 4,
    minimum_routs: int = 2,
    minimum_margin: int = 3,
    minimum_share: float = 0.40,
) -> dict | None:
    """Destaca blocos com várias goleadas, não apenas o maior placar isolado."""
    completed = []
    routs = []
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score:
            continue
        completed.append(match)
        home_goals, away_goals = score
        margin = abs(home_goals - away_goals)
        if margin < minimum_margin:
            continue
        winner = match.get("home", "") if home_goals > away_goals else match.get("away", "")
        routs.append({
            "winner": winner,
            "home": match.get("home", ""),
            "away": match.get("away", ""),
            "score": match.get("score", ""),
            "margin": margin,
        })

    if len(completed) < minimum_matches or len(routs) < minimum_routs:
        return None
    share = len(routs) / len(completed)
    if share < minimum_share:
        return None

    percentage = round(share * 100)
    period = _period_noun(completed)
    results = [f"{item['home']} {item['score']} {item['away']}" for item in routs]
    return {
        "kind": "rout_wave",
        "label": "GOLEADAS EM SÉRIE",
        "text": f"{len(routs)} de {len(completed)} jogos decididos por {minimum_margin}+ gols • {percentage}% do {period}",
        "caption": (
            f"Goleadas em série: {'; '.join(results)}. Foram {len(routs)} das {len(completed)} partidas "
            f"do {period} decididas por {minimum_margin} ou mais gols de diferença ({percentage}%)."
        ),
        "routs": routs,
        "matches": len(completed),
        "share": share,
        "minimum_margin": minimum_margin,
    }


def bounce_back_spotlight(
    insights: dict,
    matches: list[dict],
    minimum_previous_margin: int = 2,
    minimum_current_margin: int = 2,
) -> dict | None:
    """Destaca uma resposta forte após derrota clara no jogo anterior."""
    profiles = {
        profile.get("team"): profile
        for profile in insights.get("team_profiles", {}).values()
        if profile.get("team")
    }
    candidates = []

    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score or score[0] == score[1]:
            continue
        current_margin = abs(score[0] - score[1])
        if current_margin < minimum_current_margin:
            continue

        home_win = score[0] > score[1]
        winner_side = "home" if home_win else "away"
        winner = match.get(winner_side, "")
        opponent = match.get("away" if home_win else "home", "")
        current_round = int(match.get("round") or 0)
        profile = profiles.get(winner, {})
        previous_games = [
            game for game in profile.get("last_five", [])
            if int(game.get("round") or 0) < current_round
        ]
        if not previous_games:
            continue
        previous = max(previous_games, key=lambda game: int(game.get("round") or 0))
        previous_score = instagram_daily._score(previous.get("score", ""))
        if previous.get("result") != "D" or not previous_score:
            continue

        previous_margin = abs(previous_score[0] - previous_score[1])
        if previous_margin < minimum_previous_margin:
            continue

        if previous.get("venue") == "Casa":
            previous_team_goals, previous_opponent_goals = previous_score
        else:
            previous_opponent_goals, previous_team_goals = previous_score
        current_team_goals = score[0] if home_win else score[1]
        current_opponent_goals = score[1] if home_win else score[0]
        candidates.append({
            "team": winner,
            "opponent": opponent,
            "previous_opponent": previous.get("opponent", ""),
            "previous_score": f"{previous_team_goals} x {previous_opponent_goals}",
            "current_score": f"{current_team_goals} x {current_opponent_goals}",
            "previous_margin": previous_margin,
            "current_margin": current_margin,
            "position": int(profile.get("current", {}).get("position") or 99),
        })

    if not candidates:
        return None

    best = max(
        candidates,
        key=lambda item: (
            item["previous_margin"] + item["current_margin"],
            item["current_margin"],
            -item["position"],
            item["team"],
        ),
    )
    return {
        "kind": "bounce_back",
        "label": "RESPOSTA IMEDIATA",
        "text": f"{best['team']} • de {best['previous_score']} para {best['current_score']}",
        "caption": (
            f"Resposta imediata — {best['team']}: depois de perder por {best['previous_score']} "
            f"para {best['previous_opponent']}, venceu {best['opponent']} por {best['current_score']}."
        ),
        **best,
    }


def winless_run_ended_spotlight(
    insights: dict,
    matches: list[dict],
    minimum_winless: int = 3,
) -> dict | None:
    """Destaca uma vitória que encerrou uma sequência relevante sem vencer."""
    profiles = {
        profile.get("team"): profile
        for profile in insights.get("team_profiles", {}).values()
        if profile.get("team")
    }
    candidates = []

    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score or score[0] == score[1]:
            continue
        home_win = score[0] > score[1]
        team = match.get("home" if home_win else "away", "")
        opponent = match.get("away" if home_win else "home", "")
        match_round = int(match.get("round") or 0)
        profile = profiles.get(team, {})
        recent = profile.get("last_five", [])
        if not any(
            int(game.get("round") or 0) == match_round and game.get("result") == "V"
            for game in recent
        ):
            continue

        previous = sorted(
            (game for game in recent if int(game.get("round") or 0) < match_round),
            key=lambda game: int(game.get("round") or 0),
            reverse=True,
        )
        winless = 0
        earlier_win_found = False
        for game in previous:
            if game.get("result") == "V":
                earlier_win_found = True
                break
            winless += 1
        if winless < minimum_winless:
            continue

        team_goals, opponent_goals = score if home_win else (score[1], score[0])
        candidates.append({
            "team": team,
            "opponent": opponent,
            "score": f"{team_goals} x {opponent_goals}",
            "winless_matches": winless,
            "at_least": not earlier_win_found,
            "position": int(profile.get("current", {}).get("position") or 99),
        })

    if not candidates:
        return None
    best = max(
        candidates,
        key=lambda item: (item["winless_matches"], -item["position"], item["team"]),
    )
    duration = (
        f"pelo menos {best['winless_matches']} jogos"
        if best["at_least"]
        else f"{best['winless_matches']} jogos"
    )
    return {
        "kind": "winless_run_ended",
        "label": "FIM DO JEJUM",
        "text": f"{best['team']} • venceu após {duration} sem vitória",
        "caption": (
            f"Fim do jejum: {best['team']} voltou a vencer após {duration} sem vitória; "
            f"bateu o {best['opponent']} por {best['score']}."
        ),
        **best,
    }


def scoring_surge_spotlight(insights: dict, minimum_matches: int = 5, history_rounds: int = 5, minimum_lift: float = 0.35, minimum_rate: float = 3.0) -> dict | None:
    rounds = insights.get("rounds", [])
    if len(rounds) < history_rounds + 1:
        return None
    current = rounds[-1]
    current_matches, current_goals = int(current.get("matches") or 0), int(current.get("goals") or 0)
    if current_matches < minimum_matches:
        return None
    history = [row for row in rounds[:-1] if int(row.get("matches") or 0) >= 8 and row.get("goals") is not None][-history_rounds:]
    if len(history) < history_rounds:
        return None
    history_matches = sum(int(row["matches"]) for row in history)
    history_goals = sum(int(row["goals"]) for row in history)
    if history_matches <= 0 or history_goals <= 0:
        return None
    current_rate, history_rate = current_goals / current_matches, history_goals / history_matches
    lift = current_rate / history_rate - 1
    if current_rate < minimum_rate or lift < minimum_lift:
        return None
    percentage = round(lift * 100)
    return {"kind":"scoring_surge","label":"RODADA OFENSIVA","text":f"{current_rate:.1f} gols/jogo • {percentage}% acima das últimas {history_rounds}","caption":f"Rodada ofensiva: são {current_rate:.1f} gols por jogo até aqui, {percentage}% acima da média das últimas {history_rounds} rodadas ({history_rate:.1f}).","rate":current_rate,"history_rate":history_rate,"lift":lift,"history_rounds":history_rounds}


def scoring_drought_spotlight(insights: dict, minimum_matches: int = 5, history_rounds: int = 5, minimum_drop: float = 0.25, maximum_rate: float = 1.8) -> dict | None:
    """Destaca uma rodada realmente travada comparando-a ao ritmo recente do campeonato."""
    rounds = insights.get("rounds", [])
    if len(rounds) < history_rounds + 1:
        return None
    current = rounds[-1]
    current_matches, current_goals = int(current.get("matches") or 0), int(current.get("goals") or 0)
    if current_matches < minimum_matches:
        return None
    history = [row for row in rounds[:-1] if int(row.get("matches") or 0) >= 8 and row.get("goals") is not None][-history_rounds:]
    if len(history) < history_rounds:
        return None
    history_matches = sum(int(row["matches"]) for row in history)
    history_goals = sum(int(row["goals"]) for row in history)
    if history_matches <= 0 or history_goals <= 0:
        return None
    current_rate, history_rate = current_goals / current_matches, history_goals / history_matches
    drop = 1 - current_rate / history_rate
    if current_rate > maximum_rate or drop < minimum_drop:
        return None
    percentage = round(drop * 100)
    return {"kind":"scoring_drought","label":"RODADA TRAVADA","text":f"{current_rate:.1f} gols/jogo • {percentage}% abaixo das últimas {history_rounds}","caption":f"Rodada travada: são só {current_rate:.1f} gols por jogo até aqui, {percentage}% abaixo da média das últimas {history_rounds} rodadas ({history_rate:.1f}).","rate":current_rate,"history_rate":history_rate,"drop":drop,"history_rounds":history_rounds}


def both_teams_scored_spotlight(matches: list[dict], minimum_matches: int = 4, minimum_share: float = 0.75) -> dict | None:
    """Destaca dias abertos em que os dois lados marcaram na maioria dos jogos."""
    scored = [score for match in matches if (score := instagram_daily._score(match.get("score", "")))]
    if len(scored) < minimum_matches:
        return None
    both_scored = sum(home > 0 and away > 0 for home, away in scored)
    share = both_scored / len(scored)
    if share < minimum_share:
        return None
    percentage = round(share * 100)
    period = _period_noun(matches)
    return {
        "kind":"both_teams_scored",
        "label":"LÁ E CÁ",
        "text":f"{both_scored} de {len(scored)} jogos com gols dos dois times • {percentage}% do {period}",
        "caption":f"Lá e cá: {both_scored} das {len(scored)} partidas do {period} tiveram gols dos dois times ({percentage}%).",
        "both_scored":both_scored,
        "matches":len(scored),
        "share":share,
    }


def clean_sheet_wave_spotlight(matches: list[dict], minimum_matches: int = 4, minimum_share: float = 0.75) -> dict | None:
    """Destaca blocos em que ao menos uma defesa saiu zerada na maioria dos jogos."""
    completed = []
    teams = []
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score:
            continue
        completed.append(score)
        home_goals, away_goals = score
        if away_goals == 0 and match.get("home"):
            teams.append(match["home"])
        if home_goals == 0 and match.get("away"):
            teams.append(match["away"])
    if len(completed) < minimum_matches:
        return None
    clean_sheet_matches = sum(home == 0 or away == 0 for home, away in completed)
    share = clean_sheet_matches / len(completed)
    if share < minimum_share:
        return None
    percentage = round(share * 100)
    period = _period_noun(matches)
    teams = list(dict.fromkeys(teams))
    team_context = f" Saíram sem sofrer: {_join_pt(teams)}." if teams else ""
    return {
        "kind":"clean_sheet_wave",
        "label":"REDE ZERADA",
        "text":f"{clean_sheet_matches} de {len(completed)} jogos com ao menos uma defesa zerada • {percentage}% do {period}",
        "caption":f"Rede zerada: {clean_sheet_matches} das {len(completed)} partidas do {period} tiveram ao menos um time sem sofrer gol ({percentage}%).{team_context}",
        "clean_sheet_matches":clean_sheet_matches,
        "matches":len(completed),
        "share":share,
        "teams":teams,
    }


def away_dominance_spotlight(matches: list[dict], minimum_matches: int = 4, minimum_share: float = 0.75) -> dict | None:
    scored = [score for match in matches if (score := instagram_daily._score(match.get("score", "")))]
    if len(scored) < minimum_matches:
        return None
    away_wins = sum(away > home for home, away in scored)
    share = away_wins / len(scored)
    if share < minimum_share:
        return None
    percentage = round(share * 100)
    period = _period_noun(matches)
    return {"kind":"away_dominance","label":"VISITANTES MANDARAM","text":f"{away_wins} vitórias fora em {len(scored)} jogos • {percentage}% do {period}","caption":f"Visitantes mandaram: quem jogou fora venceu {away_wins} das {len(scored)} partidas do {period} ({percentage}%).","away_wins":away_wins,"matches":len(scored),"share":share}


def fortress_breached_spotlight(
    insights: dict,
    matches: list[dict],
    minimum_home_matches: int = 8,
    minimum_home_ppg: float = 2.0,
    minimum_home_win_rate: float = 0.60,
) -> dict | None:
    """Destaca vitória visitante contra um mandante de campanha caseira comprovadamente forte."""
    profiles = {
        profile.get("team"): profile
        for profile in insights.get("team_profiles", {}).values()
        if profile.get("team")
    }
    candidates = []
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score or score[1] <= score[0]:
            continue

        home_team, away_team = match.get("home", ""), match.get("away", "")
        profile = profiles.get(home_team, {})
        home_stats = profile.get("home", {})
        round_number = int(match.get("round") or 0)
        included = any(
            int(game.get("round") or 0) == round_number
            and game.get("venue") == "Casa"
            and game.get("opponent") == away_team
            and game.get("result") == "D"
            for game in profile.get("last_five", [])
        )
        if not included:
            continue

        previous_played = int(home_stats.get("played") or 0) - 1
        previous_points = int(home_stats.get("points") or 0)
        previous_wins = int(home_stats.get("wins") or 0)
        if previous_played < minimum_home_matches:
            continue
        points_per_game = previous_points / previous_played
        win_rate = previous_wins / previous_played
        if points_per_game < minimum_home_ppg or win_rate < minimum_home_win_rate:
            continue
        candidates.append({
            "winner": away_team,
            "home_team": home_team,
            "score": f"{score[1]} x {score[0]}",
            "home_played": previous_played,
            "home_points": previous_points,
            "home_wins": previous_wins,
            "home_ppg": points_per_game,
            "home_win_rate": win_rate,
        })

    if not candidates:
        return None
    best = max(
        candidates,
        key=lambda item: (item["home_ppg"], item["home_win_rate"], item["home_played"], item["winner"]),
    )
    return {
        "kind": "fortress_breached",
        "label": "FORTALEZA INVADIDA",
        "text": (
            f"{best['winner']} venceu fora • {best['home_team']} tinha "
            f"{best['home_wins']} vitórias em {best['home_played']} jogos em casa"
        ),
        "caption": (
            f"Fortaleza invadida: {best['winner']} venceu o {best['home_team']} fora por {best['score']}; "
            f"antes do jogo, o mandante somava {best['home_points']} pontos em {best['home_played']} "
            f"partidas em casa ({best['home_ppg']:.1f} por jogo)."
        ),
        **best,
    }


def home_dominance_spotlight(matches: list[dict], minimum_matches: int = 4, minimum_share: float = 0.75) -> dict | None:
    """Destaca dias em que o mando de campo realmente dominou os resultados."""
    scored = [score for match in matches if (score := instagram_daily._score(match.get("score", "")))]
    if len(scored) < minimum_matches:
        return None
    home_wins = sum(home > away for home, away in scored)
    share = home_wins / len(scored)
    if share < minimum_share:
        return None
    percentage = round(share * 100)
    period = _period_noun(matches)
    return {"kind":"home_dominance","label":"MANDO PESOU","text":f"{home_wins} vitórias em casa em {len(scored)} jogos • {percentage}% do {period}","caption":f"Mando pesou: os mandantes venceram {home_wins} das {len(scored)} partidas do {period} ({percentage}%).","home_wins":home_wins,"matches":len(scored),"share":share}


def draw_dominance_spotlight(matches: list[dict], minimum_matches: int = 4, minimum_share: float = 0.75) -> dict | None:
    """Destaca um recorte amplo de jogos em que ninguém conseguiu abrir vantagem."""
    scored = [score for match in matches if (score := instagram_daily._score(match.get("score", "")))]
    if len(scored) < minimum_matches:
        return None
    draws = sum(home == away for home, away in scored)
    share = draws / len(scored)
    if share < minimum_share:
        return None
    percentage = round(share * 100)
    period = _period_noun(matches)
    return {"kind":"draw_dominance","label":"EMPATE EM ALTA","text":f"{draws} empates em {len(scored)} jogos • {percentage}% do {period}","caption":f"Empate em alta: {draws} das {len(scored)} partidas do {period} terminaram iguais ({percentage}%).","draws":draws,"matches":len(scored),"share":share}


def drawless_day_spotlight(matches: list[dict], minimum_matches: int = 4) -> dict | None:
    scored = [score for match in matches if (score := instagram_daily._score(match.get("score", "")))]
    if len(scored) < minimum_matches or any(home == away for home, away in scored):
        return None
    period = _period_noun(matches)
    label = "BLOCO SEM EMPATES" if period == "bloco" else "DIA SEM EMPATES"
    caption_lead = "Bloco sem empates" if period == "bloco" else "Dia sem empates"
    return {"kind":"drawless_day","label":label,"text":f"{len(scored)} jogos, {len(scored)} vencedores • nenhum empate","caption":f"{caption_lead}: as {len(scored)} partidas disputadas terminaram com vencedor.","matches":len(scored)}


def winning_streak_spotlight(insights: dict, matches: list[dict], minimum_wins: int = 3) -> dict | None:
    """Destaca uma sequência de vitórias renovada por um vencedor do bloco publicado."""
    winners = set()
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score or score[0] == score[1]:
            continue
        winners.add(match.get("home") if score[0] > score[1] else match.get("away"))

    candidates = []
    for profile in insights.get("team_profiles", {}).values():
        team = profile.get("team")
        current = profile.get("current", {})
        streak = int(profile.get("streaks", {}).get("current_wins") or 0)
        if team not in winners or streak < minimum_wins:
            continue
        candidates.append({
            "team": team,
            "wins": streak,
            "position": int(current.get("position") or 99),
            "points": int(current.get("points") or 0),
        })

    if not candidates:
        return None
    best = max(candidates, key=lambda item: (item["wins"], -item["position"], item["team"]))
    return {
        "kind": "winning_streak",
        "label": "VITÓRIAS EM SÉRIE",
        "text": f"{best['team']} • {best['wins']} vitórias seguidas • {best['position']}º lugar",
        "caption": (
            f"Vitórias em série: {best['team']} venceu os últimos {best['wins']} jogos e ocupa "
            f"o {best['position']}º lugar, com {best['points']} pontos."
        ),
        **best,
    }


def unbeaten_run_spotlight(insights: dict, matches: list[dict], minimum_matches: int = 5) -> dict | None:
    """Destaca uma série invicta renovada por um time que não perdeu no bloco."""
    unbeaten_teams = set()
    for match in matches:
        score = instagram_daily._score(match.get("score", ""))
        if not score:
            continue
        if score[0] >= score[1]:
            unbeaten_teams.add(match.get("home"))
        if score[1] >= score[0]:
            unbeaten_teams.add(match.get("away"))

    candidates = []
    for profile in insights.get("team_profiles", {}).values():
        team = profile.get("team")
        current = profile.get("current", {})
        streaks = profile.get("streaks", {})
        unbeaten = int(streaks.get("current_unbeaten") or 0)
        wins = int(streaks.get("current_wins") or 0)
        # Uma série composta só por vitórias já tem um destaque mais específico.
        if team not in unbeaten_teams or unbeaten < minimum_matches or unbeaten == wins:
            continue
        candidates.append({
            "team": team,
            "unbeaten_matches": unbeaten,
            "position": int(current.get("position") or 99),
            "points": int(current.get("points") or 0),
        })

    if not candidates:
        return None
    best = max(
        candidates,
        key=lambda item: (item["unbeaten_matches"], -item["position"], item["team"]),
    )
    return {
        "kind": "unbeaten_run",
        "label": "SÉRIE INVICTA",
        "text": (
            f"{best['team']} • {best['unbeaten_matches']} jogos sem perder • "
            f"{best['position']}º lugar"
        ),
        "caption": (
            f"Série invicta: {best['team']} chegou a {best['unbeaten_matches']} jogos sem perder "
            f"e ocupa o {best['position']}º lugar, com {best['points']} pontos."
        ),
        **best,
    }


def clinched_status_spotlight(insights: dict, total_rounds: int = 38) -> dict | None:
    """Destaca objetivos matematicamente confirmados apenas quando acabam de ocorrer."""
    snapshots = insights.get("snapshots", [])
    if len(snapshots) < 2:
        return None

    def status_flags(table: list[dict]) -> dict[str, set[str]]:
        if len(table) != 20 or any("played" not in row for row in table):
            return {}
        maximum = {
            row["team"]: int(row["points"]) + 3 * max(0, total_rounds - int(row["played"]))
            for row in table
        }
        flags = {}
        for row in table:
            team = row["team"]
            points = int(row["points"])
            opponents = [other for other in table if other["team"] != team]
            team_flags = set()
            if all(maximum[other["team"]] < points for other in opponents):
                team_flags.add("champion")
            if sum(maximum[other["team"]] >= points for other in opponents) <= 3:
                team_flags.add("top_four")
            if sum(maximum[other["team"]] < points for other in opponents) >= 4:
                team_flags.add("safe")
            if sum(int(other["points"]) > maximum[team] for other in opponents) >= 16:
                team_flags.add("relegated")
            flags[team] = team_flags
        return flags

    previous_table = snapshots[-2].get("table", [])
    current_table = snapshots[-1].get("table", [])
    previous = status_flags(previous_table)
    current = status_flags(current_table)
    if not previous or not current:
        return None

    rows = {row["team"]: row for row in current_table}
    status_priority = ("champion", "relegated", "top_four", "safe")
    for status in status_priority:
        candidates = [
            team for team, flags in current.items()
            if status in flags and status not in previous.get(team, set())
        ]
        if not candidates:
            continue
        # Para permanência e rebaixamento, a posição mais próxima do corte é a história mais relevante.
        if status in {"safe", "relegated"}:
            team = max(candidates, key=lambda name: (int(rows[name]["position"]), name))
        else:
            team = min(candidates, key=lambda name: (int(rows[name]["position"]), name))
        row = rows[team]
        points = int(row["points"])
        position = int(row["position"])
        stories = {
            "champion": {
                "kind": "champion_clinched",
                "label": "É CAMPEÃO",
                "text": f"{team} • título garantido com {points} pontos",
                "caption": f"É campeão: {team} chegou a {points} pontos e não pode mais ser alcançado.",
            },
            "top_four": {
                "kind": "top_four_clinched",
                "label": "G4 GARANTIDO",
                "text": f"{team} • vaga matematicamente garantida",
                "caption": f"G4 garantido: {team} não pode mais terminar abaixo do 4º lugar.",
            },
            "safe": {
                "kind": "survival_clinched",
                "label": "PERMANÊNCIA GARANTIDA",
                "text": f"{team} • Série A assegurada para 2027",
                "caption": f"Permanência garantida: {team} não pode mais terminar no Z4.",
            },
            "relegated": {
                "kind": "relegation_clinched",
                "label": "REBAIXAMENTO CONFIRMADO",
                "text": f"{team} • queda matematicamente confirmada",
                "caption": f"Rebaixamento confirmado: {team} já não pode alcançar a 16ª posição.",
                "tone": "danger",
            },
        }
        return {**stories[status], "team": team, "points": points, "position": position}
    return None


def final_day_survival_spotlight(
    insights: dict,
    matches: list[dict],
    total_rounds: int = 38,
) -> dict | None:
    """Conta a troca no corte do Z4 apenas após a última rodada estar completa."""
    snapshots = insights.get("snapshots", [])
    if len(snapshots) < 2:
        return None

    previous_snapshot, current_snapshot = snapshots[-2], snapshots[-1]
    current_round = int(current_snapshot.get("round") or 0)
    match_rounds = {int(match.get("round") or 0) for match in matches}
    if current_round != total_rounds or current_round not in match_rounds:
        return None

    previous_table = previous_snapshot.get("table", [])
    current_table = current_snapshot.get("table", [])
    if len(previous_table) != 20 or len(current_table) != 20:
        return None
    if any(int(row.get("played") or 0) < total_rounds for row in current_table):
        return None

    previous = {row["team"]: row for row in previous_table}
    current = {row["team"]: row for row in current_table}
    escaped = [
        team for team in current
        if int(previous.get(team, {}).get("position") or 0) >= 17
        and int(current[team].get("position") or 99) <= 16
    ]
    dropped = [
        team for team in current
        if int(previous.get(team, {}).get("position") or 99) <= 16
        and int(current[team].get("position") or 0) >= 17
    ]
    if not escaped or not dropped:
        return None

    survivor = min(escaped, key=lambda team: (int(current[team]["position"]), team))
    relegated = min(dropped, key=lambda team: (int(current[team]["position"]), team))
    survivor_row, relegated_row = current[survivor], current[relegated]
    return {
        "kind": "final_day_survival",
        "label": "DRAMA ATÉ O FIM",
        "text": f"{survivor} ficou na Série A • {relegated} caiu",
        "caption": (
            f"Drama até o fim: {survivor} saiu do Z4 e terminou em "
            f"{survivor_row['position']}º, com {survivor_row['points']} pontos; "
            f"{relegated} caiu para {relegated_row['position']}º, com "
            f"{relegated_row['points']} pontos, e foi rebaixado."
        ),
        "survivor": survivor,
        "relegated": relegated,
        "survivor_position": int(survivor_row["position"]),
        "relegated_position": int(relegated_row["position"]),
    }


def season_scoring_milestone_spotlight(
    insights: dict,
    matches: list[dict],
    total_rounds: int = 38,
    minimum_goals: int = 1000,
) -> dict | None:
    """Resume uma temporada de mil gols apenas após a rodada final completa."""
    snapshots = insights.get("snapshots", [])
    if not snapshots:
        return None
    latest = snapshots[-1]
    table = latest.get("table", [])
    match_rounds = {int(match.get("round") or 0) for match in matches}
    if int(latest.get("round") or 0) != total_rounds or total_rounds not in match_rounds:
        return None
    if len(table) != 20 or any(int(row.get("played") or 0) < total_rounds for row in table):
        return None

    rounds = insights.get("rounds", [])
    round_numbers = {int(round_data.get("round") or 0) for round_data in rounds}
    if round_numbers != set(range(1, total_rounds + 1)):
        return None
    total_matches = sum(int(round_data.get("matches") or 0) for round_data in rounds)
    total_goals = sum(int(round_data.get("goals") or 0) for round_data in rounds)
    if total_matches != total_rounds * 10 or total_goals < minimum_goals:
        return None

    average = total_goals / total_matches
    goals_text = f"{total_goals:,}".replace(",", ".")
    average_text = f"{average:.2f}".replace(".", ",")
    return {
        "kind": "season_scoring_milestone",
        "label": "TEMPORADA DE MIL GOLS",
        "text": f"{goals_text} gols em {total_matches} jogos • média de {average_text}",
        "caption": (
            f"Temporada de mil gols: o Brasileirão terminou com {goals_text} gols em "
            f"{total_matches} jogos, média de {average_text} por partida."
        ),
        "goals": total_goals,
        "matches": total_matches,
        "average": average,
    }


def champion_campaign_spotlight(
    insights: dict,
    matches: list[dict],
    total_rounds: int = 38,
) -> dict | None:
    """Resume a campanha do campeão apenas após a tabela final completa."""
    snapshots = insights.get("snapshots", [])
    if not snapshots:
        return None
    latest = snapshots[-1]
    table = latest.get("table", [])
    match_rounds = {int(match.get("round") or 0) for match in matches}
    if int(latest.get("round") or 0) != total_rounds or total_rounds not in match_rounds:
        return None
    if len(table) != 20 or any(int(row.get("played") or 0) < total_rounds for row in table):
        return None

    champion = min(table, key=lambda row: int(row.get("position") or 99))
    runner_up = min(
        (row for row in table if row is not champion),
        key=lambda row: int(row.get("position") or 99),
        default=None,
    )
    required = ("team", "points", "wins", "gd")
    if not runner_up or any(field not in champion for field in required) or "points" not in runner_up:
        return None

    points = int(champion["points"])
    wins = int(champion["wins"])
    goal_difference = int(champion["gd"])
    gap = points - int(runner_up["points"])
    gap_unit = "ponto" if gap == 1 else "pontos"
    goal_difference_text = f"{goal_difference:+d}"
    return {
        "kind": "champion_campaign",
        "label": "CAMPANHA CAMPEÃ",
        "text": (
            f"{champion['team']} • {points} pts • {wins} vitórias • "
            f"saldo {goal_difference_text}"
        ),
        "caption": (
            f"Campanha campeã: o {champion['team']} terminou com {points} pontos, "
            f"{wins} vitórias e saldo {goal_difference_text} — {gap} {gap_unit} "
            f"à frente do vice {runner_up['team']}."
        ),
        "team": champion["team"],
        "runner_up": runner_up["team"],
        "points": points,
        "wins": wins,
        "goal_difference": goal_difference,
        "gap": gap,
    }


def second_half_surge_spotlight(
    insights: dict,
    matches: list[dict],
    total_rounds: int = 38,
    minimum_lift: int = 6,
) -> dict | None:
    """Destaca a maior evolução de pontos entre primeiro e segundo turnos."""
    snapshots = insights.get("snapshots", [])
    first_half = next(
        (snapshot for snapshot in snapshots if int(snapshot.get("round") or 0) == total_rounds // 2),
        None,
    )
    final = next(
        (snapshot for snapshot in snapshots if int(snapshot.get("round") or 0) == total_rounds),
        None,
    )
    match_rounds = {int(match.get("round") or 0) for match in matches}
    if not first_half or not final or total_rounds not in match_rounds:
        return None

    first_table = {row.get("team"): row for row in first_half.get("table", [])}
    final_table = final.get("table", [])
    if len(first_table) != 20 or len(final_table) != 20:
        return None
    if any(int(row.get("played") or 0) < total_rounds for row in final_table):
        return None

    candidates = []
    for row in final_table:
        previous = first_table.get(row.get("team"))
        if not previous:
            continue
        first_turn_points = int(previous.get("points") or 0)
        second_turn_points = int(row.get("points") or 0) - first_turn_points
        lift = second_turn_points - first_turn_points
        candidates.append({
            "team": row["team"],
            "first_turn_points": first_turn_points,
            "second_turn_points": second_turn_points,
            "lift": lift,
            "position": int(row.get("position") or 99),
        })

    if not candidates:
        return None
    best = max(
        candidates,
        key=lambda item: (
            item["lift"],
            item["second_turn_points"],
            -item["position"],
            item["team"],
        ),
    )
    if best["lift"] < minimum_lift:
        return None

    return {
        "kind": "second_half_surge",
        "label": "ARRANCADA NO RETURNO",
        "text": (
            f"{best['team']} • {best['second_turn_points']} pts no returno • "
            f"+{best['lift']} sobre o 1º turno"
        ),
        "caption": (
            f"Arrancada no returno: {best['team']} somou {best['second_turn_points']} pontos "
            f"nos últimos 19 jogos, {best['lift']} a mais que no primeiro turno, e terminou "
            f"em {best['position']}º."
        ),
        **best,
    }


def title_match_point_spotlight(
    insights: dict,
    matches: list[dict],
    total_rounds: int = 38,
    maximum_points_needed: int = 3,
) -> dict | None:
    """Mostra quando o líder está a até uma vitória de garantir o título.

    O cálculo é conservador: não presume critérios de desempate e só considera
    a história no bloco da rodada que produziu a tabela atual.
    """
    try:
        snapshot, latest = instagram_daily.current_snapshot(insights)
    except ValueError:
        return None
    table = snapshot.get("table", [])
    if len(table) != 20 or any("played" not in row for row in table):
        return None

    latest_round = int(latest.get("round") or snapshot.get("round") or 0)
    match_rounds = {int(match.get("round") or 0) for match in matches}
    if latest_round <= 0 or latest_round not in match_rounds:
        return None

    leader = min(table, key=lambda row: int(row.get("position", 99)))
    leader_points = int(leader["points"])
    leader_remaining_points = 3 * max(0, total_rounds - int(leader["played"]))
    rivals = []
    for row in table:
        if row["team"] == leader["team"]:
            continue
        maximum = int(row["points"]) + 3 * max(0, total_rounds - int(row["played"]))
        rivals.append((maximum, int(row["points"]), -int(row.get("position", 99)), row["team"]))
    if not rivals:
        return None

    rival_maximum, _, _, rival = max(rivals)
    points_needed = rival_maximum - leader_points + 1
    if not 1 <= points_needed <= min(maximum_points_needed, leader_remaining_points):
        return None

    unit = "ponto" if points_needed == 1 else "pontos"
    return {
        "kind": "title_match_point",
        "label": "TÍTULO À VISTA",
        "text": f"{leader['team']} • {points_needed} {unit} garante o título sem desempate",
        "caption": (
            f"Título à vista: {leader['team']} precisa de mais {points_needed} {unit} "
            "para garantir o campeonato sem depender dos critérios de desempate. "
            f"{rival} ainda pode chegar a {rival_maximum}."
        ),
        "team": leader["team"],
        "points_needed": points_needed,
        "rival": rival,
        "rival_maximum": rival_maximum,
    }


def defensive_streak_spotlight(insights: dict, rounds: int = 3, minimum_points: int = 7) -> dict | None:
    snapshots = insights.get("snapshots", [])
    if len(snapshots) < rounds + 1:
        return None
    start, latest = snapshots[-(rounds + 1)], snapshots[-1]
    start_by_team = {row["team"]: row for row in start.get("table", [])}
    candidates = []
    for row in latest.get("table", []):
        previous = start_by_team.get(row["team"])
        if previous is None or "ga" not in row or "ga" not in previous:
            continue
        goals_against, points = int(row["ga"]) - int(previous["ga"]), int(row["points"]) - int(previous["points"])
        if goals_against == 0 and points >= minimum_points:
            candidates.append({"team":row["team"],"points":points,"position":int(row.get("position",99))})
    if not candidates:
        return None
    best = max(candidates, key=lambda item:(item["points"],-item["position"],item["team"]))
    return {"kind":"defensive_streak","label":"MURALHA","text":f"{best['team']} • {rounds} rodadas sem sofrer gol • {best['points']} pts","caption":f"Muralha: {best['team']} não sofreu gols nas últimas {rounds} rodadas e somou {best['points']} pontos no período.","team":best["team"],"rounds":rounds,"points":best["points"]}


def title_race_spotlight(insights: dict, maximum_gap: int = 3, minimum_teams: int = 3, minimum_round: int = 5) -> dict | None:
    snapshot, latest = instagram_daily.current_snapshot(insights)
    round_number, table = int(latest.get("round") or snapshot.get("round") or 0), snapshot.get("table", [])
    if round_number < minimum_round or len(table) < minimum_teams:
        return None
    leader_points = table[0]["points"]
    contenders = [row for row in table if 0 <= leader_points - row["points"] <= maximum_gap]
    if len(contenders) < minimum_teams:
        return None
    spread, teams = leader_points - contenders[-1]["points"], [row["team"] for row in contenders]
    gap_text = f"{spread} {'ponto' if spread == 1 else 'pontos'}"
    return {"kind":"title_cluster","label":"TÍTULO EMBOLADO","text":f"{len(contenders)} times separados por só {gap_text} no topo","caption":f"Briga pelo título: {len(contenders)} times estão separados por apenas {gap_text}; {', '.join(teams)} formam o pelotão da frente.","count":len(contenders),"spread":spread,"teams":teams}


def editorial_spotlight(insights: dict, matches: list[dict], scorer_data: dict | None = None) -> dict:
    base = instagram_matchday.matchday_spotlight(insights, matches)
    final_day_survival = final_day_survival_spotlight(insights, matches)
    if final_day_survival:
        return final_day_survival
    season_milestone = season_scoring_milestone_spotlight(insights, matches)
    if season_milestone:
        return season_milestone
    second_half_surge = second_half_surge_spotlight(insights, matches)
    if second_half_surge:
        return second_half_surge
    champion_campaign = champion_campaign_spotlight(insights, matches)
    if champion_campaign:
        return champion_campaign
    clinched = clinched_status_spotlight(insights)
    if clinched:
        return clinched
    match_point = title_match_point_spotlight(insights, matches)
    if match_point:
        return match_point
    if base.get("kind") in HIGH_PRIORITY_KINDS or base.get("kind") == "delayed_match":
        return base
    return derby_day_spotlight(matches) or multi_goal_scorer_spotlight(matches, scorer_data) or scorer_race_spotlight(insights, matches, scorer_data) or collective_attack_spotlight(matches, scorer_data) or rout_wave_spotlight(matches) or high_scoring_match_spotlight(matches) or title_rivals_win_spotlight(insights, matches) or bounce_back_spotlight(insights, matches) or winless_run_ended_spotlight(insights, matches) or unbeaten_run_spotlight(insights, matches) or fortress_breached_spotlight(insights, matches) or scoring_surge_spotlight(insights) or scoring_drought_spotlight(insights) or winning_streak_spotlight(insights, matches) or both_teams_scored_spotlight(matches) or clean_sheet_wave_spotlight(matches) or away_dominance_spotlight(matches) or home_dominance_spotlight(matches) or draw_dominance_spotlight(matches) or drawless_day_spotlight(matches) or defensive_streak_spotlight(insights) or title_race_spotlight(insights) or base


def _spotlight_sentence(spotlight: dict) -> str:
    caption = (spotlight.get("caption") or "").strip()
    if caption:
        return caption
    text = (spotlight.get("text") or "").strip().rstrip(".")
    if not text:
        return ""
    label = (spotlight.get("label") or "Destaque").strip().capitalize()
    return f"{label}: {text}."


def _standings_context(table: list[dict]) -> list[str]:
    """Acrescenta contexto de distância nos cortes mais disputados da tabela."""
    if len(table) < 17:
        return []
    title_gap = int(table[0]["points"]) - int(table[1]["points"])
    z4_gap = int(table[15]["points"]) - int(table[16]["points"])
    return [
        f"Topo: {table[0]['team']} {table[0]['points']} x {table[1]['points']} {table[1]['team']} • {title_gap} {'pt' if title_gap == 1 else 'pts'} de diferença.",
        f"Corte do Z4: {table[15]['team']} {table[15]['points']} x {table[16]['points']} {table[16]['team']} • {z4_gap} {'pt' if z4_gap == 1 else 'pts'}.",
    ]


def build_caption(insights: dict, matches: list[dict], scorer_data: dict | None = None) -> str:
    snapshot, latest = instagram_daily.current_snapshot(insights)
    table = snapshot["table"]
    spotlight = editorial_spotlight(insights, matches, scorer_data)
    story = _spotlight_sentence(spotlight)
    season_milestone = season_scoring_milestone_spotlight(insights, matches)
    season_context = None
    if season_milestone and spotlight.get("kind") != "season_scoring_milestone":
        season_context = season_milestone["caption"]
    champion_campaign = champion_campaign_spotlight(insights, matches)
    champion_context = None
    if champion_campaign and spotlight.get("kind") != "champion_campaign":
        champion_context = champion_campaign["caption"]
    second_half_surge = second_half_surge_spotlight(insights, matches)
    second_half_context = None
    if second_half_surge and spotlight.get("kind") != "second_half_surge":
        second_half_context = second_half_surge["caption"]
    partial = " (parcial)" if latest.get("matches", 10) < 10 else ""
    lines = [story, f"Brasileirão {insights['season']} — rodada {latest['round']}{partial}.", champion_context, second_half_context, season_context, "", f"Líder: {table[0]['team']} — {table[0]['points']} pts.", f"G4: {', '.join(row['team'] for row in table[:4])}.", f"Z4: {', '.join(row['team'] for row in table[-4:])}.", *_standings_context(table), "", f"Mais números e evolução rodada a rodada: {instagram_daily.SITE_URL}", "", "#Brasileirao #Brasileirao2026 #FutebolBrasileiro #SerieA"]
    return "\n".join(line for line in lines if line is not None)[:2200]


def render_card(insights: dict, matches: list[dict], output: Path = instagram_daily.DEFAULT_OUTPUT, now: datetime | None = None, scorer_data: dict | None = None) -> Path:
    output = instagram_matchday.render_card(insights, matches, output, now=now)
    spotlight = editorial_spotlight(insights, matches, scorer_data)
    image = Image.open(output).convert("RGB")
    instagram_matchday.draw_spotlight(image, spotlight)
    image.save(output, "PNG", optimize=True)
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("render", "caption"))
    parser.add_argument("--insights", type=Path, default=instagram_daily.INSIGHTS_FILE)
    parser.add_argument("--matches", type=Path, default=instagram_daily.MATCHES_FILE)
    parser.add_argument("--output", type=Path, default=instagram_daily.DEFAULT_OUTPUT)
    args = parser.parse_args()
    insights = instagram_daily.load_insights(args.insights)
    all_matches = instagram_daily.load_matches(args.matches)
    scorer_data = instagram_daily.load_scorers()
    matches = instagram_matchday.completed_matches_for_date(all_matches, instagram_matchday.publication_date())
    if args.command == "render": print(render_card(insights, matches, args.output, scorer_data=scorer_data))
    else: print(build_caption(insights, matches, scorer_data))


if __name__ == "__main__":
    main()

