import collections
import datetime
import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("cdb_2027", ROOT / "copa_do_brasil_2027/main.py")
cdb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cdb)


class FixturesParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.games = []
        self.times = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article" and attrs.get("id", "").startswith("jogo-"):
            self.games.append(attrs["id"][5:])
        if tag == "time":
            self.times.append(attrs["datetime"])
        if tag == "a":
            self.links.append(attrs.get("href"))


class Copa2027Tests(unittest.TestCase):
    def test_fixture_snapshot_and_render(self):
        page = (ROOT / "copa-do-brasil-2027/index.html").read_text()
        self.assertEqual(page, cdb.render())
        parser = FixturesParser()
        parser.feed(page)
        self.assertEqual(sorted(parser.games), [f"{i:03}" for i in range(1, 21)])
        expected = {
            (5, "19:30"): {"010", "012", "016", "020"}, (5, "21:30"): {"014"},
            (6, "19:30"): {"001", "004", "005", "006", "008", "009", "011", "013", "017"},
            (6, "21:30"): {"018"}, (7, "19:30"): {"007", "015", "019"},
            (7, "21:30"): {"002", "003"},
        }
        observed = collections.defaultdict(set)
        for ref, stamp in zip(parser.games, parser.times):
            dt = datetime.datetime.fromisoformat(stamp)
            self.assertEqual(dt.utcoffset(), datetime.timedelta(hours=-3))
            observed[(dt.day, dt.strftime("%H:%M"))].add(ref)
            utc = dt.astimezone(datetime.timezone.utc)
            if dt.hour == 21:
                self.assertEqual((utc.day, utc.hour, utc.minute), (dt.day + 1, 0, 30))
        self.assertEqual(dict(observed), expected)
        self.assertEqual(page.count("Agendado"), 20)
        self.assertIn("../copa-do-brasil/", parser.links)
        self.assertIn(cdb.CBF, parser.links)
        self.assertIn(cdb.PDF, parser.links)
        self.assertEqual({row[0] for row in cdb.FIXTURES if row[-1]},
                         {"016", "020", "014", "001", "004", "008", "009", "013", "007", "015", "003"})
        self.assertEqual(page.count("Laudos técnicos pendentes (CBF)"), 11)
        self.assertEqual(len({team for row in cdb.FIXTURES for team in row[3:5]}), 40)

    def test_discoverability(self):
        parser = FixturesParser()
        parser.feed((ROOT / "index.html").read_text())
        self.assertIn("copa-do-brasil-2027/", parser.links)
        self.assertIn("copa-do-brasil/", parser.links)
        urls = [loc.text for loc in ET.parse(ROOT / "sitemap.xml").findall("{*}url/{*}loc")]
        self.assertIn(cdb.URL, urls)
        self.assertIn("https://brasileiraoemrodadas.com.br/copa-do-brasil/", urls)
