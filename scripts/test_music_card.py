import datetime as dt
import unittest
import xml.etree.ElementTree as ET

from music_card import ago, itunes_artwork, parse_widget, render

NOW = dt.datetime(2026, 12, 5, 2, 20, tzinfo=dt.timezone.utc)
FONT = "font-family=\"-apple-system, 'Segoe UI'\""


def widget(*tracks, stats=True):
    """Mimic the Last.fm Recently Played widget's markup."""
    head = ('<svg><a class="x-a" href="https://www.last.fm/user/AceBreaker420"><image href="data:image/png;base64,AVATAR"/></a>'
            '<text>Recently Played</text>')
    if stats:
        head += (f'<text {FONT} font-size="10">SCROBBLES</text><text {FONT} font-size="15">71,321</text>'
                 f'<text {FONT} font-size="10">ARTISTS</text><text {FONT} font-size="15">1,663</text>')
    body = ""
    for name, artist, album, status, cover in tracks:
        tip = f"{name}\nby {artist}" + (f"\nfrom {album}" if album else "")
        if cover:
            body += f'<clipPath id="c"><rect/></clipPath><image x="16" y="53" width="32" height="32" href="{cover}" clip-path="url(#c)"/>'
        body += (f'<a class="x-a" href="https://www.last.fm/music/{artist}/_/{name}" target="_blank">'
                 f'<text class="x-t" x="60" {FONT}><title>{tip}</title>{name}</text></a>'
                 f'<text x="60"><title>{tip}</title>{artist}</text>')
        body += ('<text fill="#d51007">Scrobbling now</text>' if status == "now"
                 else f'<text x="384"><title>Scrobbled {status} UTC</title>6m ago</text>')
        body += '<rect x="16" height="1"/>'
    return head + body + "</svg>"


LIVE = widget(
    ("Lebur", "Supple", "Nothing Can Explain", "now", "data:image/jpeg;base64,LEBUR"),
    ("A Sad Cartoon", "Loathe", "I Let It In", "Dec 5, 2026 at 02:12", "data:image/jpeg;base64,SAD"),
    ("Tom &amp; Jerry", "Harum Manis", "", "Dec 5, 2026 at 02:04", None),
    ("Bloom In Time", "Eastcape", "Bloom In Time", "Dec 4, 2026 at 23:01", "data:image/jpeg;base64,BLOOM"),
)


class ParseTest(unittest.TestCase):
    def test_reads_tracks_status_covers_and_totals(self):
        d = parse_widget(LIVE)
        first, second, third = d["tracks"][:3]
        self.assertEqual((first["name"], first["artist"], first["album"]), ("Lebur", "Supple", "Nothing Can Explain"))
        self.assertTrue(first["now_playing"])
        self.assertIsNone(first["when"])
        self.assertEqual(first["cover"], "data:image/jpeg;base64,LEBUR")   # not the avatar in the header
        self.assertFalse(second["now_playing"])
        self.assertEqual(second["when"], dt.datetime(2026, 12, 5, 2, 12, tzinfo=dt.timezone.utc))
        self.assertEqual(third["name"], "Tom & Jerry")
        self.assertIsNone(third["cover"])
        self.assertEqual(third["album"], "")
        self.assertEqual(d["stats"], {"SCROBBLES": 71321, "ARTISTS": 1663})

    def test_rejects_a_widget_without_tracks(self):
        with self.assertRaises(ValueError):
            parse_widget("<svg><text>User not found</text></svg>")


class CoverTest(unittest.TestCase):
    def test_itunes_needs_the_same_artist_and_title(self):
        track = {"name": "Lebur", "artist": "Supple"}
        hit = {"trackName": "Lebur", "artistName": "supple", "artworkUrl100": "https://x/a.png/100x100bb.jpg"}
        miss = {"trackName": "Lebur", "artistName": "Someone Else", "artworkUrl100": "https://x/b.png/100x100bb.jpg"}
        self.assertEqual(itunes_artwork({"results": [miss, hit]}, track), "https://x/a.png/300x300bb.jpg")
        self.assertIsNone(itunes_artwork({"results": [miss]}, track))
        live = {"trackName": "Lebur (Live)", "artistName": "Supple", "artworkUrl100": "https://x/c/100x100bb.jpg"}
        self.assertEqual(itunes_artwork({"results": [live]}, track), "https://x/c/300x300bb.jpg")


class RenderTest(unittest.TestCase):
    def test_now_playing_with_recent_tracks(self):
        svg = render(parse_widget(LIVE), now=NOW)
        ET.fromstring(svg)
        self.assertIn("NOW PLAYING", svg)
        self.assertIn('class="eq"', svg)
        self.assertIn("Last.fm: Now playing Lebur by Supple", svg)
        self.assertIn('href="data:image/jpeg;base64,LEBUR"', svg)
        self.assertIn("71,321 SCROBBLES · 1,663 ARTISTS", svg)
        self.assertIn(">8m ago<", svg)
        self.assertIn(">3h ago<", svg)
        self.assertIn("Tom &amp; Jerry", svg)

    def test_recently_played_shows_when(self):
        d = parse_widget(LIVE)
        d["tracks"] = d["tracks"][1:]
        svg = render(d, "data:image/jpeg;base64,SHARP", now=NOW)
        self.assertIn("RECENTLY PLAYED", svg)
        self.assertNotIn('class="eq"', svg)
        self.assertIn("Loathe · 8m ago", svg)
        self.assertIn('href="data:image/jpeg;base64,SHARP"', svg)

    def test_empty_and_failure_cards(self):
        svg = render({"tracks": []}, note="Last.fm is not answering right now")
        ET.fromstring(svg)
        self.assertIn("Last.fm is not answering right now", svg)
        self.assertIn("No earlier tracks yet", svg)

    def test_ago(self):
        mins = lambda m: NOW - dt.timedelta(minutes=m)
        self.assertEqual([ago(mins(m), NOW) for m in (0.5, 8, 190, 3000, 20000)],
                         ["just now", "8m ago", "3h ago", "2d ago", "Nov 21"])
        self.assertEqual(ago(None, NOW), "")


if __name__ == "__main__":
    unittest.main()
