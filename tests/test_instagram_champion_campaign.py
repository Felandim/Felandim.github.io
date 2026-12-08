import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import instagram_editorial
import instagram_engagement


def final_insights(complete=True):
    teams = ["Flamengo", "Palmeiras"] + [f"Time {number:02d}" for number in range(3, 21)]
    table = []
    for position, team in enumerate(teams, 1):
        table.append(
            {
                "team": team,
                "position": position,
                "points": 82 if position == 1 else 75 if position == 2 else 76 - position,
                "played": 38 if complete else 37,
                "wins": 24 if position == 1 else max(5, 23 - position),
                "gd": 43 if position == 1 else 35 if position == 2 else 20 - position,
            }
        )
    return {
        "season": 2026,
        "snapshots": [{"round": 38, "table": table}],
        "rounds": [{"round": 38, "matches": 10, "goals": 27}],
    }


MATCHES = [{"round": 38, "home": "Flamengo", "away": "Palmeiras", "score": "0 x 0"}]


class ChampionCampaignTests(unittest.TestCase):
    def test_summarizes_the_champion_campaign_and_runner_up_gap(self):
        spotlight = instagram_editorial.champion_campaign_spotlight(
            final_insights(), MATCHES
        )

        self.assertEqual(spotlight["kind"], "champion_campaign")
        self.assertEqual(spotlight["team"], "Flamengo")
        self.assertEqual(spotlight["runner_up"], "Palmeiras")
        self.assertEqual(spotlight["gap"], 7)
        self.assertIn("82 pts • 24 vitórias • saldo +43", spotlight["text"])
        self.assertIn("7 pontos à frente do vice Palmeiras", spotlight["caption"])

    def test_requires_complete_final_round_data(self):
        self.assertIsNone(
            instagram_editorial.champion_campaign_spotlight(
                final_insights(complete=False), MATCHES
            )
        )
        self.assertIsNone(
            instagram_editorial.champion_campaign_spotlight(
                final_insights(), [{**MATCHES[0], "round": 37}]
            )
        )

    def test_is_finale_fallback_when_no_stronger_story_exists(self):
        with patch.object(
            instagram_editorial,
            "final_day_survival_spotlight",
            return_value=None,
        ), patch.object(
            instagram_editorial,
            "season_scoring_milestone_spotlight",
            return_value=None,
        ), patch.object(
            instagram_editorial.instagram_matchday,
            "matchday_spotlight",
            return_value={"kind": "form", "label": "FORMA", "text": "recorte"},
        ):
            spotlight = instagram_editorial.editorial_spotlight(
                final_insights(), MATCHES
            )

        self.assertEqual(spotlight["kind"], "champion_campaign")

    def test_caption_keeps_campaign_beside_another_finale_story(self):
        milestone = {
            "kind": "season_scoring_milestone",
            "label": "TEMPORADA DE MIL GOLS",
            "text": "1.011 gols em 380 jogos",
            "caption": "Temporada de mil gols.",
        }
        with patch.object(
            instagram_editorial,
            "editorial_spotlight",
            return_value=milestone,
        ):
            caption = instagram_editorial.build_caption(final_insights(), MATCHES)

        self.assertTrue(caption.startswith(milestone["caption"]))
        self.assertIn("Campanha campeã: o Flamengo", caption)
        self.assertEqual(caption.count("82 pontos"), 1)

    def test_has_a_campaign_specific_engagement_question(self):
        question = instagram_engagement.engagement_question(
            {
                "kind": "champion_campaign",
                "team": "Flamengo",
                "points": 82,
                "wins": 24,
                "goal_difference": 43,
            }
        )
        self.assertEqual(
            question,
            "Qual número melhor resume o título do Flamengo: 82 pontos, 24 vitórias ou saldo +43?",
        )


if __name__ == "__main__":
    unittest.main()
