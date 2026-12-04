import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import instagram_editorial
import instagram_engagement


def final_insights(total_goals=1011, complete=True):
    teams = [f"Time {number:02d}" for number in range(1, 21)]
    table = [
        {
            "team": team,
            "position": position,
            "points": 80 - position,
            "played": 38 if complete else 37,
        }
        for position, team in enumerate(teams, 1)
    ]
    rounds = [
        {"round": number, "matches": 10, "goals": 26}
        for number in range(1, 39)
    ]
    rounds[-1]["goals"] += total_goals - sum(item["goals"] for item in rounds)
    return {
        "season": 2026,
        "snapshots": [{"round": 38, "table": table}],
        "rounds": rounds,
    }


MATCHES = [{"round": 38, "home": "Time 01", "away": "Time 02", "score": "2 x 1"}]


class SeasonScoringMilestoneTests(unittest.TestCase):
    def test_summarizes_the_complete_thousand_goal_season(self):
        spotlight = instagram_editorial.season_scoring_milestone_spotlight(
            final_insights(), MATCHES
        )

        self.assertEqual(spotlight["kind"], "season_scoring_milestone")
        self.assertEqual(spotlight["goals"], 1011)
        self.assertEqual(spotlight["matches"], 380)
        self.assertAlmostEqual(spotlight["average"], 1011 / 380)
        self.assertIn("1.011 gols em 380 jogos", spotlight["text"])
        self.assertIn("média de 2,66", spotlight["caption"])

    def test_requires_complete_final_data_and_threshold(self):
        self.assertIsNone(
            instagram_editorial.season_scoring_milestone_spotlight(
                final_insights(999), MATCHES
            )
        )
        self.assertIsNone(
            instagram_editorial.season_scoring_milestone_spotlight(
                final_insights(complete=False), MATCHES
            )
        )
        self.assertIsNone(
            instagram_editorial.season_scoring_milestone_spotlight(
                final_insights(), [{**MATCHES[0], "round": 37}]
            )
        )

    def test_is_fallback_story_when_no_final_day_survival_exists(self):
        with patch.object(
            instagram_editorial,
            "final_day_survival_spotlight",
            return_value=None,
        ), patch.object(
            instagram_editorial.instagram_matchday,
            "matchday_spotlight",
            return_value={"kind": "form", "label": "FORMA", "text": "recorte"},
        ):
            spotlight = instagram_editorial.editorial_spotlight(final_insights(), MATCHES)
        self.assertEqual(spotlight["kind"], "season_scoring_milestone")

    def test_caption_keeps_milestone_beside_higher_priority_final_story(self):
        final_story = {
            "kind": "final_day_survival",
            "label": "DRAMA ATÉ O FIM",
            "text": "Time 17 ficou na Série A • Time 16 caiu",
            "caption": "Drama até o fim: a luta contra o Z4 mudou na rodada final.",
        }
        with patch.object(
            instagram_editorial,
            "editorial_spotlight",
            return_value=final_story,
        ):
            caption = instagram_editorial.build_caption(final_insights(), MATCHES)

        self.assertTrue(caption.startswith(final_story["caption"]))
        self.assertIn("Temporada de mil gols", caption)
        self.assertEqual(caption.count("1.011 gols"), 1)

    def test_has_a_season_specific_engagement_question(self):
        question = instagram_engagement.engagement_question(
            {"kind": "season_scoring_milestone"}
        )
        self.assertEqual(question, "Qual foi o gol mais marcante do seu Brasileirão?")


if __name__ == "__main__":
    unittest.main()
