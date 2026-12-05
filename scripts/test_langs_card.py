import unittest
import xml.etree.ElementTree as ET

from langs_card import legible, parse, render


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
    NS = "{http://www.w3.org/2000/svg}"

    def beats(self, svg):
        return [p for p in ET.fromstring(svg).iter(f"{self.NS}polyline") if "seg" in p.get("class").split()]

    def test_one_beat_per_language(self):
        langs = [{"name": f"L{i}", "color": "#f34b7d", "pct": 100 / 12} for i in range(12)]
        svg = render(langs)
        self.assertEqual(len(self.beats(svg)), 12)
        self.assertEqual(ET.fromstring(svg).get("height"), "195")

    def test_uses_the_original_monitor_sweep(self):
        langs = [{"name": f"L{i}", "color": "#f34b7d", "pct": 100 / 12} for i in range(12)]
        svg = render(langs)
        self.assertIn("animation: sweep 7.20s linear infinite", svg)   # 0.6 s per beat, 12 beats
        self.assertIn('class="cursor"', svg)
        self.assertIn("animation: pulse 0.6s", svg)
        self.assertNotIn("data-variant", svg)

    def test_same_every_time(self):
        langs = [{"name": "A", "color": "#f34b7d", "pct": 60}, {"name": "B", "color": "#b07219", "pct": 30}]
        self.assertEqual(render(langs), render(langs))

    def test_spike_heights_follow_the_shares(self):
        langs = [{"name": "A", "color": "#f34b7d", "pct": 60}, {"name": "B", "color": "#b07219", "pct": 30}]
        peaks = [min(float(xy.split(",")[1]) for xy in p.get("points").split()) for p in self.beats(render(langs))]
        self.assertEqual(peaks, [46.0, 66.0])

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
