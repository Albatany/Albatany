import re
import unittest
import xml.etree.ElementTree as ET

import langs_card
import stats_card
from github_cards import combine
from test_stats_card import CARD

NS = "{http://www.w3.org/2000/svg}"
LANGS = [{"name": "C++", "color": "#f34b7d", "pct": 60.0}, {"name": "Java", "color": "#b07219", "pct": 40.0}]


class CombineTest(unittest.TestCase):
    def setUp(self):
        self.svg = combine(stats_card.render(stats_card.parse(CARD)), langs_card.render(LANGS))
        self.root = ET.fromstring(self.svg)

    def test_both_cards_side_by_side_at_the_same_height(self):
        self.assertEqual((self.root.get("width"), self.root.get("height")), ("899", "195"))
        self.assertEqual(self.root.get("viewBox"), "0 0 899 195")
        cards = self.root.findall(f"{NS}svg")
        self.assertEqual([(c.get("x"), c.get("width")) for c in cards], [("0", "467"), ("479", "420")])

    def test_ids_are_unique_and_every_reference_resolves(self):
        ids = [e.get("id") for e in self.root.iter() if e.get("id")]
        self.assertEqual(len(ids), len(set(ids)))
        refs = set(re.findall(r"url\(#([\w-]+)\)", self.svg)) | set(re.findall(r'aria-labelledby="([\w-]+)"', self.svg))
        self.assertTrue(refs)
        self.assertLessEqual(refs, set(ids))

    def test_title_names_both_cards_and_animations_survive(self):
        title = self.root.find(f"{NS}title").text
        self.assertIn("what am i doing in my life?", title)
        self.assertIn("Most used languages: C++ 60.0%, Java 40.0%", title)
        self.assertIn("@keyframes sweep", self.svg)
        self.assertIn("@keyframes fill", self.svg)

    def test_empty_language_list_still_combines(self):
        ET.fromstring(combine(stats_card.render(stats_card.parse(CARD)), langs_card.render([])))


if __name__ == "__main__":
    unittest.main()
