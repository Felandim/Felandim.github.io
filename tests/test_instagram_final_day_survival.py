import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import instagram_editorial
import instagram_engagement


def table(order, points, played):
    return [
        {
            "team": team,
            "position": position,
            "points": points.get(team, 50 - position),
            "played": played,
        }
        for position, team in enumerate(order, 1)
    ]


class FinalDaySurvivalTests(unittest.TestCase):
    def setUp(self):
        self.teams = [f"Time {number:02d}" for number in range(1, 21)]
        previous_order = list(self.teams)
        final_order = list(self.teams)
        final_order[15], final_order[16] = final_order[16], final_order[15]
        points = {"Time 17": 43, "Time 16": 42}
        self.insights = {
            "snapshots": [
                {"round": 37, "table": table(previous_order, points, 37)},
                {"round": 38, "table": table(final_order, points, 38)},
            ]
        }
        self.matches = [{"round": 38, "home": "Time 17", "away": "Time 16", "score": "1 x 0"}]

    def test_combines_escape_and_relegation_in_one_final_day_story(self):
        spotlight = instagram_editorial.final_day_survival_spotlight(self.insights, self.matches)

        self.assertEqual(spotlight["kind"], "final_day_survival")
        self.assertEqual(spotlight["survivor"], "Time 17")
        self.assertEqual(spotlight["relegated"], "Time 16")
        self.assertIn("Time 17 ficou na Série A", spotlight["text"])
        self.assertIn("Time 16 caiu para 17º", spotlight["caption"])

    def test_requires_last_round_and_complete_final_table(self):
        before_final = [{**match, "round": 37} for match in self.matches]
        self.assertIsNone(instagram_editorial.final_day_survival_spotlight(self.insights, before_final))

        self.insights["snapshots"][-1]["table"][0]["played"] = 37
        self.assertIsNone(instagram_editorial.final_day_survival_spotlight(self.insights, self.matches))

    def test_requires_an_actual_change_across_the_z4_cut(self):
        unchanged = list(self.teams)
        self.insights["snapshots"][-1]["table"] = table(unchanged, {}, 38)
        self.assertIsNone(instagram_editorial.final_day_survival_spotlight(self.insights, self.matches))

    def test_final_day_story_outweighs_single_status_story(self):
        with patch.object(
            instagram_editorial,
            "clinched_status_spotlight",
            return_value={"kind": "relegation_clinched", "team": "Time 16"},
        ), patch.object(
            instagram_editorial.instagram_matchday,
            "matchday_spotlight",
            return_value={"kind": "z4", "label": "Z4", "text": "troca"},
        ):
            spotlight = instagram_editorial.editorial_spotlight(self.insights, self.matches)
        self.assertEqual(spotlight["kind"], "final_day_survival")

    def test_uses_a_specific_engagement_question(self):
        question = instagram_engagement.engagement_question({
            "kind": "final_day_survival",
            "survivor": "Time 17",
            "relegated": "Time 16",
        })
        self.assertEqual(question, "O que decidiu a permanência do Time 17 sobre o Time 16?")


if __name__ == "__main__":
    unittest.main()
