import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from export_schedule import export, parse_utc, windows_for, MAX_WINDOWS, MAX_BYTES

NAME = "Brasileirão Série A 2026"
AS_OF = parse_utc("2026-12-03T18:55:00-03:00")
STAMPS = parse_utc("2026-12-03T17:00:00-03:00")


def game(home, away, date, time, score="-", **args):
    return {"round": 38, "home": home, "away": away, "date": date, "time": time, "score": score, **args}


class CalendarPlans(unittest.TestCase):
    def plan(self, matches, *, snapshot=STAMPS, as_of=AS_OF):
        return export({"name": NAME, "rounds": 38, "matches": matches},
                      season=2026, snapshot_at=snapshot, as_of=as_of)

    def test_timezone_grouped_windows_no_guessed_or_passed_times(self):
        plan = self.plan([
            game("A", "B", "04/12/2026", "21:30"),
            game("C", "D", "04/12/2026", "21:45"),
            game("E", "F", "04/12/2026", ""),
            game("G", "H", "04/12/2026", "00:00"),
            game("I", "J", "03/12/2026", "18:00"),
            game("K", "L", "30/11/2026", "16:00", "2 x 1"),
            game("M", "N", "31/11/2026", "18:00"),
            game("O", "P", "05/12/2026", "21:00", status="postponed"),
        ])
        self.assertTrue(plan["seed_required"])
        self.assertEqual(plan["calendar"]["generated_at"], "2026-12-03T20:00:00Z")
        self.assertEqual(plan["stats"]["future_games_in_horizon"], 2)
        self.assertEqual(plan["stats"]["finished_rows"], 1)
        self.assertEqual(plan["stats"]["unconfirmed_rows"], 5)
        self.assertEqual(json.loads(plan["sportapi_windows_json"]), [
            {"start":"2026-12-05T00:15:00Z", "end":"2026-12-05T03:15:00Z", "dates":["2026-12-04","2026-12-05"]},
        ])

    def test_exhausted_or_stale_calendar_no_seed(self):
        historical = self.plan([game("A", "B", "02/12/2026", "21:30", "2 x 1")])
        self.assertEqual(historical["stats"]["finished_rows"], 1)
        self.assertEqual(historical["status"], "no-future-confirmed-kickoffs")
        self.assertFalse(historical["seed_required"])
        self.assertIsNone(historical["calendar"])
        self.assertEqual(historical["sportapi_windows_json"], "[]")
        stale = self.plan([game("A", "B", "04/12/2026", "20:00")], snapshot=parse_utc("2026-11-20T10:00:00Z"))
        self.assertEqual(stale["status"], "stale-calendar")
        self.assertFalse(stale["seed_required"])

    def test_dont_promote_midgame_score_or_ambiguous_pairs(self):
        plan = self.plan([
            game("A", "B", "02/12/2026", "21:30", "1 x 0"),
            game("Atlético-MG", "D", "04/12/2026", "21:30"),
            game("Atletico Mineiro", "D", "04/12/2026", "21:30"),
            game("E", "F", "04/12/2026", "21:30"),
        ], snapshot=parse_utc("2026-12-03T01:00:00Z"))
        self.assertTrue(plan["seed_required"])
        self.assertEqual(plan["stats"]["ambiguous_rows"], 2)
        rows = {m["home"]: m for m in plan["calendar"]["matches"]}
        self.assertIsNone(rows["A"]["home_score"])
        self.assertEqual(rows["A"]["status"], "unknown")
        self.assertNotIn("Atlético-MG", rows)

    def test_limit_windows_matches_worker(self):
        from datetime import timedelta
        starts = [AS_OF + timedelta(hours=3 * n) for n in range(1, 61)]
        windows, omitted = windows_for(starts, AS_OF)
        self.assertGreater(omitted, 0)
        self.assertLessEqual(len(windows), MAX_WINDOWS)
        self.assertLessEqual(len(json.dumps(windows, separators=(",", ":"))), MAX_BYTES)
        self.assertTrue(all(len(row["dates"]) <= 2 for row in windows))


if __name__ == "__main__":
    unittest.main()
