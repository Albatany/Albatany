import unittest
import xml.etree.ElementTree as ET

import random

from langs_card import VARIANTS, legible, parse, render


def card(*rows):
    """Mimic the compact top-langs card markup."""
    items = "".join(
        f'<g class="stagger"><circle cx="5" cy="6" r="5" fill="{c}" />\n'
        f"      <text data-testid=\"lang-name\" x=\"15\" y=\"10\" class='lang-name'>\n        {n} {p}%\n      </text></g>"
        for n, p, c in rows
    )
    return f"<svg><style>.lang-name {{ fill: #df6d74; }}</style>{items}</svg>"


class ParseTest(unittest.TestCase):
    def test_reads_rows_in_order(self):
        langs = parse(card(("C++", "15.80", "#f34b7d"), ("Jupyter Notebook", "6.00", "#DA5B0B"), ("C#", "5.30", "#178600")))
        self.assertEqual([l["name"] for l in langs], ["C++", "Jupyter Notebook", "C#"])
        self.assertEqual(langs[0], {"name": "C++", "color": "#f34b7d", "pct": 15.8})

    def test_unescapes_names(self):
        self.assertEqual(parse(card(("A&amp;B", "1.00", "#ffffff")))[0]["name"], "A&B")

    def test_raises_when_card_has_no_languages(self):
        with self.assertRaises(ValueError):
            parse("<svg><text>Something went wrong</text></svg>")


class RenderTest(unittest.TestCase):
    def test_every_variant_is_valid_with_one_beat_per_language(self):
        langs = [{"name": f"L{i}", "color": "#f34b7d", "pct": 100 / 12} for i in range(12)]
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                root = ET.fromstring(render(langs, variant))
                ns = "{http://www.w3.org/2000/svg}"
                beats = [p for p in root.iter(f"{ns}polyline") if "seg" in p.get("class").split()]
                self.assertEqual(len(beats), 12)
                self.assertEqual(root.get("height"), "195")
                self.assertEqual(root.get("data-variant"), variant)

    def test_spike_heights_follow_the_shares_in_every_variant(self):
        langs = [{"name": "A", "color": "#f34b7d", "pct": 60}, {"name": "B", "color": "#b07219", "pct": 30}]
        traces = set()
        for variant in VARIANTS:
            svg = render(langs, variant, 0.6)
            traces.add(tuple(p.get("points") for p in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}polyline")
                             if "seg" in p.get("class").split()))
        self.assertEqual(len(traces), 1)

    def test_random_choice_covers_all_variants(self):
        langs = [{"name": "A", "color": "#f34b7d", "pct": 100}]
        seen = {ET.fromstring(render(langs, rng=random.Random(s))).get("data-variant") for s in range(60)}
        self.assertEqual(seen, set(VARIANTS))

    def test_escapes_names_and_shortens_long_ones(self):
        svg = render([{"name": "A&B <lang>", "color": "#ffffff", "pct": 60},
                      {"name": "Jupyter Notebook", "color": "#DA5B0B", "pct": 40}])
        ET.fromstring(svg)
        self.assertIn("A&amp;B &lt;lang&gt;", svg)
        self.assertIn(">Jupyter<", svg)

    def test_empty_profile_still_renders(self):
        svg = render([])
        ET.fromstring(svg)
        self.assertIn("No languages yet", svg)

    def test_dark_colors_are_lightened(self):
        self.assertNotEqual(legible("#6E4C13"), "#6e4c13")
        self.assertEqual(legible("#f1e05a"), "#f1e05a")
        self.assertEqual(legible("nope"), "#9aa0a6")


if __name__ == "__main__":
    unittest.main()
