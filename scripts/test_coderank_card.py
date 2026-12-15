import re
import unittest
import xml.etree.ElementTree as ET

from coderank_card import bucket, cut, fmt_score, parse, pick_badges, render, top_percent

USER = {
    "first_name": "Aziz",
    "last_name": "Albatany",
    "total_score": 1230.7256,
    "position": 2502,
    "total_users": 628595,
    "location": {"country": "Indonesia"},
    "avatar_url": "",
}
LANGS = {
    "Assembly": {"country_rank": 1, "score": 43.6},
    "Rust": {"country_rank": 4, "score": 75.2},
    "Zig": {"country_rank": 1, "score": 32.8},
    "C": {"country_rank": 5, "score": 75.6},
    "Java": {"country_rank": 18, "score": 89.9},
}
BADGES = [
    {"version": "v1", "language": "Assembly", "rank": 1, "location_name": "Indonesia", "visibility": "highlighted"},
    {"version": "v1", "language": "Rust", "rank": 5, "location_name": "Indonesia", "visibility": "highlighted"},
    {"version": "v1", "language": "Zig", "rank": 1, "location_name": "Indonesia", "visibility": "public"},
    {"version": "v1", "language": "C", "rank": 5, "location_name": "Indonesia", "visibility": "public"},
    {"version": "v1", "language": "Electron", "rank": 50, "location_name": "Indonesia", "visibility": "public"},
    {"version": "v2", "badgeFamily": "Seniority", "language": "JavaScript", "visibility": "highlighted"},
]


class ParseTest(unittest.TestCase):
    def test_reads_name_score_rank_and_badges(self):
        data = parse(USER, LANGS, BADGES)
        self.assertEqual(data["name"], "Aziz Albatany")
        self.assertEqual(data["top"], 1)
        self.assertEqual(data["country"], "Indonesia")
        self.assertAlmostEqual(data["score"], 1230.7256)
        self.assertEqual([b["language"] for b in data["badges"]], ["Assembly", "Rust", "Zig"])

    def test_highlighted_badges_win_then_rank(self):
        picked = pick_badges(BADGES, LANGS, "Indonesia")
        self.assertEqual([(b["language"], b["rank"]) for b in picked], [("Assembly", 1), ("Rust", 5), ("Zig", 1)])

    def test_falls_back_to_best_languages(self):
        picked = pick_badges([], LANGS, "Indonesia")
        self.assertEqual([b["language"] for b in picked], ["Java", "C", "Rust"])

    def test_missing_location_and_name(self):
        data = parse({"total_users": 0}, {}, [])
        self.assertEqual(data["name"], "Albatany")
        self.assertEqual(data["country"], "Worldwide")
        self.assertEqual(data["top"], 1)


class FormatTest(unittest.TestCase):
    def test_score(self):
        self.assertEqual([fmt_score(n) for n in (0, 1127.4, 1230.7256)], ["0.0", "1,127.4", "1,230.7"])

    def test_top_percent(self):
        self.assertEqual(top_percent(2502, 628595), 1)
        self.assertEqual(top_percent(5000, 100000), 5)
        self.assertEqual(top_percent(100000, 100000), 100)
        self.assertEqual(top_percent(0, 100), 1)

    def test_bucket(self):
        self.assertEqual([bucket(n) for n in (1, 4, 5, 18, 50, 99, 100, 1000, None)], [1, 5, 5, 50, 50, 100, 100, 100, 100])

    def test_cut(self):
        self.assertEqual(cut("Rust"), "Rust")
        self.assertEqual(cut("Entity Framework"), "Entity Framew…")


class RenderTest(unittest.TestCase):
    def test_macos_window_and_content(self):
        svg = render(parse(USER, LANGS, BADGES))
        root = ET.fromstring(svg)
        self.assertEqual((root.get("width"), root.get("height")), ("760", "340"))
        self.assertIn("#ff5f57", svg)          # traffic lights
        self.assertIn("Aziz Albatany", svg)
        self.assertIn("1,230.7", svg)
        self.assertIn("Top 1% worldwide", svg)
        self.assertIn("CODERSRANK SCORE", svg)
        self.assertIn(">1%<", svg)
        self.assertIn("WORLDWIDE", svg)
        self.assertIn("@keyframes sweep", svg)
        self.assertIn("TOP 1", svg)
        self.assertIn("Assembly", svg)
        self.assertIn("Rust", svg)
        self.assertIn("Zig", svg)
        self.assertIn("profile.codersrank.io/user/albatany", svg)
        self.assertIn("CodersRank", svg)
        ids = [e.get("id") for e in root.iter() if e.get("id")]
        self.assertEqual(len(ids), len(set(ids)))
        refs = set(re.findall(r"url\(#([\w-]+)\)", svg)) | set(re.findall(r'aria-labelledby="([\w-]+)"', svg))
        self.assertLessEqual(refs, set(ids))

    def test_fallback_avatar_and_icons(self):
        svg = render(parse(USER, LANGS, BADGES))
        self.assertIn(">AA<", svg)             # initials when the avatar is missing
        self.assertIn('fill="#303032"', svg)   # letter tiles when icons are missing


if __name__ == "__main__":
    unittest.main()
