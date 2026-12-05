import unittest
import xml.etree.ElementTree as ET

from stats_card import parse, render, short

CARD = """<svg><title id="titleId">what am i doing in my life?, Rank: A</title>
<desc id="descId">Total Stars Earned: 408, Total Commits  : 1080001, Total PRs: 1040, Total Issues: 1, Contributed to (last year): 4</desc>
<style>@keyframes rankAnimation { from { stroke-dashoffset: 251.32741228718345; } to { stroke-dashoffset: 55.01408599411315; } }</style></svg>"""


class ParseTest(unittest.TestCase):
    def test_reads_totals_rank_and_ring(self):
        stats = parse(CARD)
        self.assertEqual(stats["title"], "what am i doing in my life?")
        self.assertEqual(stats["rank"], "A")
        self.assertAlmostEqual(stats["progress"], 0.781, places=3)
        self.assertEqual([v for _, _, v in stats["rows"]], [408, 1080001, 1040, 1, 4])

    def test_rejects_an_error_card(self):
        with self.assertRaises(ValueError):
            parse("<svg><title>Something went wrong</title><desc>Maximum retries exceeded</desc></svg>")


class RenderTest(unittest.TestCase):
    def test_macos_window_with_short_numbers(self):
        svg = render(parse(CARD))
        root = ET.fromstring(svg)
        self.assertEqual((root.get("width"), root.get("height")), ("467", "195"))
        self.assertIn("#ff5f57", svg)          # traffic lights
        self.assertIn(">1.1M<", svg)
        self.assertIn(">408<", svg)
        self.assertIn("RANK A", svg)

    def test_short(self):
        self.assertEqual([short(n) for n in (4, 999, 1000, 770212, 1080001, None)], ["4", "999", "1k", "770.2k", "1.1M", "–"])


if __name__ == "__main__":
    unittest.main()
