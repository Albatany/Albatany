"""Vercel function that serves the Music card live, so it follows Last.fm as songs play.

Deployed as api/music.py with music_card.py beside the api folder; locally both
sit in scripts/. Live at https://albatany-cards.vercel.app/api/music (Vercel
project albatany-cards), which the README's music image points at.
"""
import os
import sys
from http.server import BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import music_card  # noqa: E402

FRESH = "public, max-age=60, s-maxage=60, stale-while-revalidate=600"
RETRY = "public, max-age=0, s-maxage=30"


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            svg, cache = music_card.card(os.environ.get("LASTFM_USER", music_card.USER)), FRESH
        except Exception as e:  # show the window anyway, and try again soon
            print(f"music card failed: {e}", file=sys.stderr)
            svg, cache = music_card.render({"tracks": []}, note="Last.fm is not answering right now"), RETRY
        body = svg.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
