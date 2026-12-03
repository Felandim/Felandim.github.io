#!/usr/bin/env python3
"""Export a reviewable local input plan. Never write KV, secrets, routes or Cron."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "data/serie_a_2026.json"
ZONE = ZoneInfo("America/Sao_Paulo")
UTC = timezone.utc
MAX_WINDOWS = 40
MAX_WINDOW = timedelta(hours=8)
MAX_BYTES = 4900
HORIZON = timedelta(days=14)
PRE = timedelta(minutes=15)
POST = timedelta(minutes=150)
FINAL_GUARD = timedelta(hours=4)
ALIASES = {
    "athletico paranaense": "athletico pr", "atletico mineiro": "atletico mg",
    "red bull bragantino": "bragantino", "rb bragantino": "bragantino", "vasco da gama": "vasco",
}
UNKNOWN_TIME = {"", "-", "00:00", "a definir", "TBD"}


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_utc(value: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ValueError("expected an ISO timestamp with an explicit time zone") from exc
    if dt.tzinfo is None:
        raise ValueError("expected an ISO timestamp with an explicit time zone")
    return dt.astimezone(UTC).replace(microsecond=0)


def kickoff_for(row: dict, season: int) -> datetime | None:
    d, t = row.get("date"), row.get("time")
    if (not isinstance(d, str) or not isinstance(t, str) or t in UNKNOWN_TIME
            or not re.fullmatch(r"\d{2}/\d{2}/\d{4}", d) or not re.fullmatch(r"\d{2}:\d{2}", t)):
        return None
    try:
        naive = datetime.strptime(d + " " + t, "%d/%m/%Y %H:%M")
    except ValueError:
        return None
    if naive.year != season:
        return None
    # Do not resolve a nonexistent or ambiguous DST time by guessing the offset.
    candidates = {naive.replace(tzinfo=ZONE, fold=fold).astimezone(UTC) for fold in (0, 1)}
    exact = {dt for dt in candidates if dt.astimezone(ZONE).replace(tzinfo=None) == naive}
    return next(iter(exact)) if len(exact) == 1 else None


def team_key(value: str) -> str:
    folded = "".join(c for c in unicodedata.normalize("NFD", value)
                     if not unicodedata.category(c).startswith("M"))
    key = re.sub(r"[^a-z0-9]+", " ", folded.lower()).strip()
    return ALIASES.get(key, key)


def score_for(value: object) -> tuple[int, int] | None:
    if not isinstance(value, str):
        return None
    hit = re.fullmatch(r"([0-9]{1,2})\s*[xX]\s*([0-9]{1,2})", value.strip())
    return (int(hit[1]), int(hit[2])) if hit else None


def windows_for(kickoffs: list[datetime], as_of: datetime) -> tuple[list[dict], int]:
    events: dict[datetime, Counter] = {}
    for kickoff in kickoffs:
        dates = {kickoff.date().isoformat(), kickoff.astimezone(ZONE).date().isoformat()}
        start = max(as_of, kickoff - PRE)
        for timestamp, count in ((start, 1), (kickoff + POST, -1)):
            events.setdefault(timestamp, Counter()).update({d: count for d in dates})
    active: Counter = Counter()
    prior = None
    merged: list[tuple[datetime, datetime, tuple[str, ...]]] = []
    for timestamp, changes in sorted(events.items()):
        dates = tuple(sorted(key for key, count in active.items() if count > 0))
        if prior is not None and prior < timestamp and dates:
            if len(dates) > 2:
                raise ValueError("overlap would require more than two provider date queries; cannot export safely")
            if merged and merged[-1][1] == prior and merged[-1][2] == dates:
                start, _, dates = merged[-1]
                merged[-1] = (start, timestamp, dates)
            else:
                merged.append((prior, timestamp, dates))
        active.update(changes)
        prior = timestamp

    bounded = []
    for start, end, dates in merged:
        while start < end:
            upper = min(start + MAX_WINDOW, end)
            bounded.append({"start": iso(start), "end": iso(upper), "dates": dates})
            start = upper
    selected = bounded[:MAX_WINDOWS]
    while selected and len(json.dumps(selected, separators=(",", ":"))) > MAX_BYTES:
        selected.pop()
    return selected, len(bounded) - len(selected)


def export(data: dict, *, season: int, snapshot_at: datetime, as_of: datetime) -> dict:
    if type(season) is not int or not 2026 <= season <= 2100 or not isinstance(data, dict):
        raise ValueError("invalid season or calendar")
    if not isinstance(data.get("name"), str) or not data["name"].endswith(" " + str(season)):
        raise ValueError("season does not match canonical calendar name")
    if data.get("rounds") != 38 or not isinstance(data.get("matches"), list) or len(data["matches"]) > 400:
        raise ValueError("invalid Série A canonical calendar shape")
    if snapshot_at.tzinfo is None or as_of.tzinfo is None or snapshot_at > as_of:
        raise ValueError("calendar timestamp is missing or later than export time")
    freshness = as_of - snapshot_at <= timedelta(days=7)
    records = []
    seen = set()
    duplicate = set()
    counts: Counter = Counter()
    for row in data["matches"]:
        if not isinstance(row, dict):
            counts["invalid_rows"] += 1
            continue
        home, away, round_ = row.get("home"), row.get("away"), row.get("round")
        if (not isinstance(home, str) or not isinstance(away, str) or not home.strip() or not away.strip()
                or type(round_) is not int or not 1 <= round_ <= 38):
            counts["invalid_rows"] += 1
            continue
        pair = (team_key(home), team_key(away))
        if not all(pair) or pair[0] == pair[1]:
            counts["invalid_rows"] += 1
            continue
        if pair in seen:
            duplicate.add(pair)
        seen.add(pair)
        kickoff = kickoff_for(row, season)
        score = score_for(row.get("score"))
        state = str(row.get("status") or "").casefold()
        if state in {"cancelled", "canceled", "postponed", "suspended", "adiado", "cancelado"}:
            status = "unknown"
        elif (kickoff is not None and score is not None and
              kickoff + FINAL_GUARD <= snapshot_at and state in {"", "finished", "final", "ft", "encerrado"}):
            # Canonical feed has no final flag. A score from a source snapshot too close
            # to kickoff is not proof of a final, even if this export runs days later.
            status = "finished"
        elif (kickoff is not None and kickoff > as_of and freshness and
              row.get("score") in (None, "", "-") and state in {"", "scheduled", "agendado"}):
            status = "scheduled"
        else:
            status = "unknown"
        entry = {"round": round_, "home": home, "away": away,
                 "kickoff_at": iso(kickoff) if kickoff else None, "status": status,
                 "home_score": score[0] if status == "finished" else None,
                 "away_score": score[1] if status == "finished" else None}
        records.append((pair, entry, kickoff))
    trusted = []
    future = []
    for pair, entry, kickoff in records:
        if pair in duplicate:
            counts["ambiguous_rows"] += 1
            continue
        trusted.append(entry)
        counts[entry["status"]] += 1
        if entry["status"] == "scheduled" and as_of < kickoff <= as_of + HORIZON:
            future.append(kickoff)
    plan, omitted = windows_for(future, as_of)
    windows_json = json.dumps(plan, separators=(",", ":"))
    status = ("ready" if plan else "stale-calendar" if not freshness and
              counts["finished"] != len(data["matches"]) else "no-kickoffs-in-horizon" if counts["scheduled"]
              else "no-future-confirmed-kickoffs")
    baseline = {"season": season, "generated_at": iso(snapshot_at), "matches": trusted} if plan else None
    return {"status": status, "season": season, "time_zone": ZONE.key,
            "calendar_snapshot_at": iso(snapshot_at), "as_of": iso(as_of), "seed_required": bool(plan),
            "calendar": baseline, "sportapi_windows_json": windows_json,
            "stats": {"calendar_rows": len(data["matches"]), "finished_rows": counts["finished"],
                      "scheduled_rows": counts["scheduled"], "unconfirmed_rows": counts["unknown"],
                      "ambiguous_rows": counts["ambiguous_rows"], "invalid_rows": counts["invalid_rows"],
                      "future_games_in_horizon": len(future), "windows": len(plan), "windows_omitted": omitted}}


def git_snapshot(source: Path, repo: Path) -> datetime:
    name = str(source.resolve().relative_to(repo.resolve()))
    command = ["git", "-C", str(repo)]
    dirty = subprocess.run(command + ["status", "--porcelain", "--", name], capture_output=True,
                           check=True, text=True).stdout.strip()
    if dirty:
        raise ValueError("calendar is not committed; cannot infer an authoritative snapshot timestamp")
    stamp = subprocess.run(command + ["log", "-1", "--format=%cI", "--", name], capture_output=True,
                           check=True, text=True).stdout.strip()
    if not stamp:
        raise ValueError("calendar timestamp unavailable; supply the verified --snapshot-at explicitly")
    return parse_utc(stamp)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--season", type=int, default=2026)
    parser.add_argument("--snapshot-at", help="verified source snapshot ISO timestamp; defaults to last Git commit touching input")
    parser.add_argument("--as-of", help="test/planning override for current time, ISO with timezone")
    args = parser.parse_args(argv)
    try:
        as_of = parse_utc(args.as_of) if args.as_of else datetime.now(UTC).replace(microsecond=0)
        snapshot_at = parse_utc(args.snapshot_at) if args.snapshot_at else git_snapshot(args.input, ROOT)
        with args.input.open(encoding="utf-8") as source:
            raw = json.load(source)
        plan = export(raw, season=args.season, snapshot_at=snapshot_at, as_of=as_of)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, "calendar export refused: " + str(exc) + "\n")
    json.dump(plan, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
