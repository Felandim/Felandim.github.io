import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import instagram_editorial
import instagram_engagement


def final_insights(complete=True):
    teams = ["Flamengo", "Palmeiras", "Cruzeiro"] + [f"Time {number:02d}" for number in range(4, 21)]
    first_table = []
    final_table = []
    for position, team in enumerate(teams, 1):
        first_points = 27 if team == "Cruzeiro" else 44 if team == "Palmeiras" else 40 if team == "Flamengo" else 30 - position
        final_points = 72 if team == "Cruzeiro" else 82 if team == "Flamengo" else 75 if team == "Palmeiras" else first_points + 25
        final_position = 3 if team == "Cruzeiro" else position
        first_table.append({"team": team, "position": position, "points": first_points, "played": 19})
        final_table.append({
            "team": team,
            "position": final_position,
            "points": final_points,
            "played": 38 if complete else 37,
            "wins": 24 if team == "Flamengo" else 20,
            "gd": 43 if team == "Flamengo" else 20,
        })
    return {
        "season": 2026,
        "snapshots": [
            {"round": 19, "table": first_table},
            {"round": 38, "table": final_table},
        ],
        "rounds": [{"round": 38, "matches": 10, "goals": 27}],
    }


MATCHES = [{"round": 38, "home": "Flamengo", "away": "Palmeiras", "score": "0 x 0"}]


class SecondHalfSurgeTests(unittest.TestCase):
    def test_highlights_the_biggest_second_half_improvement(self):
        spotlight = instagram_editorial.second_half_surge_spotlight(final_insights(), MATCHES)

        self.assertEqual(spotlight["kind"], "second_half_surge")
        self.assertEqual(spotlight["team"], "Cruzeiro")
        self.assertEqual(spotlight["first_turn_points"], 27)
        self.assertEqual(spotlight["second_turn_points"], 45)
        self.assertEqual(spotlight["lift"], 18)
        self.assertIn("45 pts no returno • +18", spotlight["text"])
        self.assertIn("terminou em 3º", spotlight["caption"])

    def test_requires_complete_final_round_data(self):
        self.assertIsNone(
            instagram_editorial.second_half_surge_spotlight(final_insights(complete=False), MATCHES)
        )
        self.assertIsNone(
            instagram_editorial.second_half_surge_spotlight(
                final_insights(), [{**MATCHES[0], "round": 37}]
            )
        )

    def test_beats_the_generic_champion_campaign_when_stronger_finale_stories_are_absent(self):
        with patch.object(instagram_editorial, "final_day_survival_spotlight", return_value=None), patch.object(
            instagram_editorial, "season_scoring_milestone_spotlight", return_value=None
        ):
            spotlight = instagram_editorial.editorial_spotlight(final_insights(), MATCHES)

        self.assertEqual(spotlight["kind"], "second_half_surge")

    def test_caption_keeps_the_surge_beside_a_stronger_finale_story(self):
        stronger = {
            "kind": "final_day_survival",
            "caption": "Drama até o fim.",
            "label": "DRAMA ATÉ O FIM",
            "text": "troca no Z4",
        }
        with patch.object(instagram_editorial, "editorial_spotlight", return_value=stronger):
            caption = instagram_editorial.build_caption(final_insights(), MATCHES)

        self.assertTrue(caption.startswith("Drama até o fim."))
        self.assertIn("Arrancada no returno: Cruzeiro", caption)
        self.assertEqual(caption.count("45 pontos"), 1)

    def test_has_a_specific_engagement_question(self):
        question = instagram_engagement.engagement_question(
            {"kind": "second_half_surge", "team": "Cruzeiro", "lift": 18}
        )
        self.assertEqual(
            question,
            "O que explica os 18 pontos de evolução do Cruzeiro no returno?",
        )


if __name__ == "__main__":
    unittest.main()
