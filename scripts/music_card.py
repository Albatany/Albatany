"""Render a macOS-style "Music" card (SVG) from a Last.fm profile.

The top of the card spotlights a random artist from the listener's all-time
library (Last.fm now needs a paid Pro account for recent tracks), and the
bottom lists the five most played artists of all time.

Usage: LASTFM_API_KEY=... python3 scripts/music_card.py dist/music.svg
"""
import base64
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

API = "https://ws.audioscrobbler.com/2.0/"
UA = {"User-Agent": "github-profile-music-card"}
PLACEHOLDER = "2a96cbd8b46e442fc41c2b86b821562f"  # Last.fm's grey star image
POOL = 50  # how many artists the spotlight picks from
# Where the artist list can come from, best first. Last.fm put user.gettopartists
# (and recent tracks) behind its paid Pro plan, so the free methods follow.
SOURCES = [
    ("user.gettopartists", {"period": "overall"}, "topartists", "ALL TIME"),
    ("library.getartists", {}, "artists", "ALL TIME"),
    ("user.getweeklyartistchart", {}, "weeklyartistchart", "THIS WEEK"),
]
UI = "-apple-system, 'SF Pro Text', 'Segoe UI', Helvetica, Arial, sans-serif"
W = 680


class LastfmError(Exception):
    pass


def parse(top, info=None, key="topartists", period="ALL TIME"):
    for payload in (top, info or {}):
        if "error" in payload:
            raise ValueError(f"Last.fm error {payload['error']}: {payload.get('message', '')}")

    artists = top.get(key, {}).get("artist", [])
    artists = [artists] if isinstance(artists, dict) else artists
    artists = sorted(artists, key=lambda a: int(a["playcount"]), reverse=True)
    ranked = [{"name": a["name"], "plays": int(a["playcount"]), "rank": i + 1} for i, a in enumerate(artists)]
    scrobbles = (info or {}).get("user", {}).get("playcount")
    return {"top": ranked[:5], "pool": ranked, "period": period,
            "scrobbles": int(scrobbles) if scrobbles is not None else None}


def pick(data, rng=random):
    """A random artist from the library, skipping the five already listed below it."""
    pool = data["pool"][len(data["top"]):] or data["pool"]
    return rng.choice(pool) if pool else None


def album_cover(albums):
    """First real cover among an artist's top albums, or None."""
    items = albums.get("topalbums", {}).get("album", [])
    for album in [items] if isinstance(items, dict) else items:
        images = {i.get("size"): i.get("#text", "") for i in album.get("image", [])}
        url = images.get("extralarge") or images.get("large") or ""
        if url and PLACEHOLDER not in url:
            return url
    return None


def cut(text, limit):
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def esc(text):
    return escape(text, {'"': "&quot;"})


def render(data, spot, cover):
    top = data["top"]
    name = cut(spot["name"], 40) if spot else "Nothing played yet"
    span = "of all time" if data.get("period", "ALL TIME") == "ALL TIME" else "this week"
    sub = f'{spot["plays"]:,} plays · #{spot["rank"]} {span}' if spot else ""
    title = f"Last.fm: on shuffle, {name}" + (f" ({sub})" if sub else "")

    rows_y = 184
    rows = max(len(top), 1)
    height = rows_y + (rows - 1) * 26 + 24
    best = max((a["plays"] for a in top), default=1) or 1

    if cover:
        art = f'<image href="{esc(cover)}" x="20" y="44" width="72" height="72" preserveAspectRatio="xMidYMid slice" clip-path="url(#cov)"/>'
    else:
        art = ('<rect x="20" y="44" width="72" height="72" rx="8" fill="url(#ph)"/>'
               '<text x="56" y="88" text-anchor="middle" font-size="26" fill="#8e8e93">♪</text>')

    label_x = 108
    eq = ""
    if spot:
        bars = "".join(f'<rect x="{108 + i * 4}" y="53" width="2" height="10" rx="1"/>' for i in range(4))
        eq = f'<g class="eq" fill="#ff9f0a">{bars}</g>'
        label_x = 130
    scrobbles = (f'<text x="660" y="160" class="cap" fill="#8e8e93" text-anchor="end">{data["scrobbles"]:,} SCROBBLES</text>'
                 if data.get("scrobbles") is not None else "")

    if top:
        lines = []
        for i, a in enumerate(top):
            y = rows_y + i * 26
            bar = max(4, round(340 * a["plays"] / best))
            lines.append(
                f'<text x="20" y="{y}" class="dim">{i + 1}</text>'
                f'<text x="44" y="{y}" class="fg">{esc(cut(a["name"], 28))}</text>'
                f'<rect x="260" y="{y - 6}" width="{bar}" height="4" rx="2" fill="#ff9f0a" opacity=".85"/>'
                f'<text x="660" y="{y}" class="dim" text-anchor="end">{a["plays"]:,}</text>'
            )
        stat_rows = "".join(lines)
    else:
        stat_rows = f'<text x="20" y="{rows_y}" class="dim">No top artists yet</text>'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img" aria-labelledby="t">
<title id="t">{esc(title)}</title>
<style>
  text {{ font-family: {UI}; }}
  .fg {{ fill: #ececec; font-size: 13px; }}
  .dim {{ fill: #8e8e93; font-size: 13px; font-variant-numeric: tabular-nums; }}
  .cap {{ font-size: 10px; font-weight: 600; letter-spacing: 1px; }}
  .eq rect {{ transform-box: fill-box; transform-origin: 50% 100%; animation: eq 1s ease-in-out infinite; }}
  .eq rect:nth-child(2) {{ animation-delay: -.3s; }}
  .eq rect:nth-child(3) {{ animation-delay: -.6s; }}
  .eq rect:nth-child(4) {{ animation-delay: -.15s; }}
  @keyframes eq {{ 0%, 100% {{ transform: scaleY(.3); }} 50% {{ transform: scaleY(1); }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>
<defs>
  <clipPath id="win"><rect width="{W}" height="{height}" rx="10"/></clipPath>
  <clipPath id="cov"><rect x="20" y="44" width="72" height="72" rx="8"/></clipPath>
  <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#2e2e2e"/></linearGradient>
  <linearGradient id="ph" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3a3a3c"/><stop offset="1" stop-color="#6e6e73"/></linearGradient>
</defs>
<g clip-path="url(#win)">
  <rect width="{W}" height="{height}" fill="#1e1e1e"/>
  <rect width="{W}" height="28" fill="url(#bar)"/>
  <line x1="0" y1="28.5" x2="{W}" y2="28.5" stroke="#3d3d3d"/>
  <circle cx="20" cy="14" r="6" fill="#ff5f57"/><circle cx="40" cy="14" r="6" fill="#febc2e"/><circle cx="60" cy="14" r="6" fill="#28c840"/>
  <text x="{W // 2}" y="18" text-anchor="middle" font-size="12" font-weight="500" fill="#a1a1a6">Music</text>
  {art}
  {eq}
  <text x="{label_x}" y="62" class="cap" fill="{'#ff9f0a' if spot else '#8e8e93'}">ON SHUFFLE</text>
  <text x="108" y="87" font-size="16" font-weight="600" fill="#f5f5f7">{esc(name)}</text>
  <text x="108" y="108" font-size="13" fill="#8e8e93">{esc(sub)}</text>
  <line x1="20" y1="136.5" x2="{W - 20}" y2="136.5" stroke="#3d3d3d"/>
  <text x="20" y="160" class="cap" fill="#8e8e93">TOP ARTISTS · {data.get("period", "ALL TIME")}</text>
  {scrobbles}
  {stat_rows}
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="10" fill="none" stroke="#3d3d3d"/>
</svg>
"""


def api(method, key, attempts=3, **params):
    query = urllib.parse.urlencode({"method": method, "api_key": key, "format": "json", **params})
    req = urllib.request.Request(f"{API}?{query}", headers=UA)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            # Last.fm puts the real reason (bad key, Pro only, rate limit) in the body.
            err = f"Last.fm {method}: HTTP {e.code} {e.read(300).decode('utf-8', 'replace')}"
            if 400 <= e.code < 500 and e.code != 429:
                break  # a refusal, not a hiccup: asking again will not help
        except urllib.error.URLError as e:
            err = f"Last.fm {method}: {e.reason}"
        print(f"attempt {attempt + 1}: {err}", file=sys.stderr)
        if attempt < attempts - 1:
            time.sleep(15 * (attempt + 1))
    raise LastfmError(err)


def artists_from_first_free_source(key, user):
    """Try each source in turn and log why the refused ones were skipped."""
    for method, params, list_key, period in SOURCES:
        try:
            payload = api(method, key, user=user, limit=POOL, **params)
        except LastfmError as e:
            print(f"skip {method}: {e}", file=sys.stderr)
            continue
        if "error" in payload or list_key not in payload:
            print(f"skip {method}: {str(payload)[:200]}", file=sys.stderr)
            continue
        print(f"using {method} ({period.lower()})")
        return payload, list_key, period
    sys.exit("every Last.fm source refused; see the skip lines above")


def optional(method, key, **params):
    """Extras the card can live without: one try, and None if Last.fm refuses."""
    try:
        return api(method, key, attempts=1, **params)
    except LastfmError:
        return None


def cover_data_uri(url):
    if not url:
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
            kind = r.headers.get_content_type() or "image/jpeg"
            return f"data:{kind};base64,{base64.b64encode(r.read()).decode()}"
    except Exception as e:  # a missing cover must not block the card
        print(f"cover skipped: {e}", file=sys.stderr)
        return None


def main():
    key = os.environ.get("LASTFM_API_KEY")
    if not key:
        sys.exit("LASTFM_API_KEY is not set")
    user = os.environ.get("LASTFM_USER", "AceBreaker420")
    out = sys.argv[1] if len(sys.argv) > 1 else "dist/music.svg"

    top, list_key, period = artists_from_first_free_source(key, user)
    data = parse(top, optional("user.getinfo", key, user=user), list_key, period)
    spot = pick(data)
    cover = None
    if spot:
        cover = cover_data_uri(album_cover(optional("artist.gettopalbums", key, artist=spot["name"], limit=3) or {}))

    svg = render(data, spot, cover)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out}: spotlight {spot and spot['name']!r}, cover {'yes' if cover else 'no'}, scrobbles {data['scrobbles']}")


if __name__ == "__main__":
    main()
