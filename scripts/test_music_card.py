import random
import unittest
import xml.etree.ElementTree as ET

from music_card import album_cover, parse, pick, render

PLACEHOLDER = "https://lastfm.freetls.fastly.net/i/u/300x300/2a96cbd8b46e442fc41c2b86b821562f.png"
COVER = "https://lastfm.freetls.fastly.net/i/u/300x300/abc123.jpg"


def top(*names):
    return {"topartists": {"artist": [{"name": n, "playcount": str(100 - i)} for i, n in enumerate(names)]}}


INFO = {"user": {"playcount": "1284"}}
NAMES = ["Title Fight", "Whirr", "Basement", "Midrift", "Superheaven", "Citizen", "Turnover", "Nothing"]


def data(names=NAMES, scrobbles=1284):
    d = parse(top(*names), {"user": {"playcount": str(scrobbles)}} if scrobbles is not None else None)
    return d


class ParseTest(unittest.TestCase):
    def test_ranks_artists_and_keeps_five_for_the_list(self):
        d = parse(top(*NAMES), INFO)
        self.assertEqual([a["name"] for a in d["top"]], NAMES[:5])
        self.assertEqual(d["pool"][6], {"name": "Turnover", "plays": 94, "rank": 7})
        self.assertEqual(d["scrobbles"], 1284)

    def test_free_sources_use_their_own_list_and_label(self):
        weekly = {"weeklyartistchart": {"artist": [{"name": "B", "playcount": "3"}, {"name": "A", "playcount": "9"}]}}
        d = parse(weekly, None, "weeklyartistchart", "THIS WEEK")
        self.assertEqual([a["name"] for a in d["top"]], ["A", "B"])
        svg = render(d, d["pool"][1], None)
        self.assertIn("TOP ARTISTS · THIS WEEK", svg)
        self.assertIn("3 plays · #2 this week", svg)

    def test_scrobbles_are_optional(self):
        self.assertIsNone(parse(top("A"), None)["scrobbles"])

    def test_raises_on_api_error(self):
        err = {"error": 33, "message": "Pro Required"}
        for args in ((err, INFO), (top("A"), err)):
            with self.assertRaises(ValueError):
                parse(*args)


class PickTest(unittest.TestCase):
    def test_spotlight_skips_the_listed_top_five(self):
        d = data()
        picks = {pick(d, random.Random(seed))["name"] for seed in range(50)}
        self.assertEqual(picks, {"Citizen", "Turnover", "Nothing"})

    def test_small_library_falls_back_to_everyone(self):
        d = data(names=["A", "B"])
        self.assertIn(pick(d, random.Random(1))["name"], {"A", "B"})
        self.assertIsNone(pick(data(names=[])))


class CoverTest(unittest.TestCase):
    def test_skips_placeholder_covers(self):
        albums = {"topalbums": {"album": [
            {"image": [{"#text": PLACEHOLDER, "size": "extralarge"}]},
            {"image": [{"#text": COVER, "size": "extralarge"}]},
        ]}}
        self.assertEqual(album_cover(albums), COVER)
        self.assertIsNone(album_cover({}))


class RenderTest(unittest.TestCase):
    def test_spotlight_and_list(self):
        d = data()
        svg = render(d, d["pool"][6], None)
        ET.fromstring(svg)
        self.assertIn("ON SHUFFLE", svg)
        self.assertIn("Turnover", svg)
        self.assertIn("94 plays · #7 of all time", svg)
        self.assertIn("TOP ARTISTS · ALL TIME", svg)
        self.assertIn("1,284 SCROBBLES", svg)
        self.assertIn('class="eq"', svg)

    def test_escapes_and_truncates(self):
        d = data(names=['Tom & Jerry <3 "live"' + "x" * 80])
        svg = render(d, d["pool"][0], None)
        ET.fromstring(svg)
        self.assertIn("Tom &amp; Jerry &lt;3", svg)
        self.assertIn("…", svg)

    def test_empty_account_and_missing_scrobbles(self):
        svg = render(data(names=[], scrobbles=None), None, None)
        ET.fromstring(svg)
        self.assertIn("Nothing played yet", svg)
        self.assertNotIn("SCROBBLES", svg)
        self.assertNotIn('class="eq"', svg)

    def test_render_cover(self):
        d = data()
        self.assertNotIn("<image", render(d, d["pool"][5], None))
        svg = render(d, d["pool"][5], "data:image/jpeg;base64,AAAA")
        self.assertIn('href="data:image/jpeg;base64,AAAA"', svg)


if __name__ == "__main__":
    unittest.main()
