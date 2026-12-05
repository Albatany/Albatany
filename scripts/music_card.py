"""Render the macOS-style "Music" card (SVG) from a Last.fm profile.

Since 1 December 2026 Last.fm only answers API reads when the key's owner has
Pro, so the card reads the public Last.fm Recently Played widget instead
(github.com/JeffreyCA/lastfm-recently-played-readme, MIT), which still sees the
profile live: the track playing now, the ones before it, and the totals.
Sharper covers come from the iTunes Search API when artist and title match.

The card is served live by music_api.py on Vercel, so it changes as songs play.
Usage for a local copy: python3 scripts/music_card.py out/music.svg
"""
import base64
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

USER = "AceBreaker420"
WIDGET = "https://lastfm-recently-played.jeffreyca.workers.dev/svg"
ITUNES = "https://itunes.apple.com/search"
UA = {"User-Agent": "github-profile-music-card"}
UI = "-apple-system, 'SF Pro Text', 'Segoe UI', Helvetica, Arial, sans-serif"
W = 680
LIST = 5  # recent tracks under the one on top

# One track in the widget: an optional cover right before the link, whose
# <title> reads "name\nby artist\nfrom album".
TRACK = re.compile(
    r'(?:<image\b[^>]*\bhref="(data:image/[^"]+)"[^>]*/>\s*)?'
    r'<a\b[^>]*\bhref="(https://www\.last\.fm/music/[^"]+)"[^>]*>\s*<text\b[^>]*>\s*<title>([^<]*)</title>',
    re.S,
)
WHEN = re.compile(r"<title>Scrobbled ([^<]+?) UTC</title>")
STAT = re.compile(r">(SCROBBLES|ARTISTS|TRACKS|ALBUMS)</text>\s*<text\b[^>]*>([\d,]+)</text>")


def parse_widget(svg):
    """Tracks (newest first) and profile totals from the widget's SVG."""
    found = list(TRACK.finditer(svg))
    tracks = []
    for i, m in enumerate(found):
        after = svg[m.end():found[i + 1].start() if i + 1 < len(found) else len(svg)]
        lines = html.unescape(m.group(3)).split("\n")
        artist = next((l[3:] for l in lines[1:] if l.startswith("by ")), "")
        album = next((l[5:] for l in lines[1:] if l.startswith("from ")), "")
        when = WHEN.search(after)
        tracks.append({
            "name": lines[0].strip(),
            "artist": artist.strip(),
            "album": album.strip(),
            "url": html.unescape(m.group(2)),
            "cover": m.group(1),
            "now_playing": "Scrobbling now" in after,
            "when": dt.datetime.strptime(when.group(1), "%b %d, %Y at %H:%M").replace(tzinfo=dt.timezone.utc) if when else None,
        })
    if not tracks:
        raise ValueError("the Last.fm widget came back without tracks")
    stats = {k: int(v.replace(",", "")) for k, v in STAT.findall(svg)}
    return {"tracks": tracks, "stats": stats}


def same(a, b):
    return a.casefold().strip() == b.casefold().strip()


def itunes_artwork(results, track):
    """A 300px cover URL from iTunes results when artist and title match, else None."""
    for r in results.get("results", []):
        title = r.get("trackName", "")
        if same(r.get("artistName", ""), track["artist"]) and (same(title, track["name"]) or title.casefold().startswith(track["name"].casefold() + " (")):
            art = r.get("artworkUrl100", "")
            if art:
                return art.replace("100x100bb", "300x300bb")
    return None


def ago(when, now):
    if when is None:
        return ""
    s = (now - when).total_seconds()
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{int(s // 60)}m ago"
    if s < 86400:
        return f"{int(s // 3600)}h ago"
    if s < 7 * 86400:
        return f"{int(s // 86400)}d ago"
    return f"{when:%b} {when.day}"


def cut(text, limit):
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def esc(text):
    return escape(text, {'"': "&quot;"})


def render(data, cover=None, now=None, note="Nothing played yet"):
    now = now or dt.datetime.now(dt.timezone.utc)
    tracks, stats = data["tracks"], data.get("stats", {})
    track = tracks[0] if tracks else None
    rest = tracks[1:1 + LIST]
    playing = bool(track and track["now_playing"])
    label = "Now playing" if playing else "Recently played"
    name = cut(track["name"], 40) if track else note
    artist = cut(track["artist"], 48) if track else ""
    sub = artist + (f" · {ago(track['when'], now)}" if track and not playing and track["when"] else "")
    title = f"Last.fm: {label} {name}" + (f" by {artist}" if artist else "")
    cover = cover or (track and track["cover"])

    rows_y = 184
    height = rows_y + (max(len(rest), 1) - 1) * 26 + 24

    if cover:
        art = f'<image href="{esc(cover)}" x="20" y="44" width="72" height="72" preserveAspectRatio="xMidYMid slice" clip-path="url(#cov)"/>'
    else:
        art = ('<rect x="20" y="44" width="72" height="72" rx="8" fill="url(#ph)"/>'
               '<text x="56" y="88" text-anchor="middle" font-size="26" fill="#8e8e93">♪</text>')

    label_x = 108
    eq = ""
    if playing:
        bars = "".join(f'<rect x="{108 + i * 4}" y="53" width="2" height="10" rx="1"/>' for i in range(4))
        eq = f'<g class="eq" fill="#ff9f0a">{bars}</g>'
        label_x = 130

    totals = " · ".join(f"{stats[k]:,} {k}" for k in ("SCROBBLES", "ARTISTS") if k in stats)
    if rest:
        rows = "".join(
            f'<text x="20" y="{rows_y + i * 26}" class="dim">{i + 1}</text>'
            f'<text x="44" y="{rows_y + i * 26}" class="fg">{esc(cut(t["name"], 30))}</text>'
            f'<text x="290" y="{rows_y + i * 26}" class="dim">{esc(cut(t["artist"], 28))}</text>'
            f'<text x="660" y="{rows_y + i * 26}" class="dim" text-anchor="end">{"now" if t["now_playing"] else ago(t["when"], now)}</text>'
            for i, t in enumerate(rest)
        )
    else:
        rows = f'<text x="20" y="{rows_y}" class="dim">No earlier tracks yet</text>'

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
  <text x="{label_x}" y="62" class="cap" fill="{'#ff9f0a' if playing else '#8e8e93'}">{label.upper()}</text>
  <text x="108" y="87" font-size="16" font-weight="600" fill="#f5f5f7">{esc(name)}</text>
  <text x="108" y="108" font-size="13" fill="#8e8e93">{esc(sub)}</text>
  <line x1="20" y1="136.5" x2="{W - 20}" y2="136.5" stroke="#3d3d3d"/>
  <text x="20" y="160" class="cap" fill="#8e8e93">RECENT TRACKS</text>
  <text x="660" y="160" class="cap" fill="#8e8e93" text-anchor="end">{totals}</text>
  {rows}
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="10" fill="none" stroke="#3d3d3d"/>
</svg>
"""


def get(url, timeout):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read(), r.headers.get_content_type()


def sharp_cover(track):
    """The track's cover as a 300px data URI from iTunes, or None (the widget's 64px one is used then)."""
    try:
        query = urllib.parse.urlencode({"term": f'{track["artist"]} {track["name"]}', "entity": "song", "limit": 5})
        url = itunes_artwork(json.loads(get(f"{ITUNES}?{query}", 4)[0]), track)
        if not url:
            return None
        body, kind = get(url, 4)
        return f"data:{kind or 'image/jpeg'};base64,{base64.b64encode(body).decode()}"
    except Exception as e:  # a cover must never block the card
        print(f"cover skipped: {e}", file=sys.stderr)
        return None


def card(user=USER, now=None):
    """Fetch the live profile and draw the card."""
    query = urllib.parse.urlencode({"user": user, "count": 1 + LIST, "stats": "block"})
    data = parse_widget(get(f"{WIDGET}?{query}", 8)[0].decode("utf-8"))
    return render(data, sharp_cover(data["tracks"][0]), now)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "music.svg"
    svg = card()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out}: " + svg.split('<title id="t">', 1)[1].split("<", 1)[0])


if __name__ == "__main__":
    main()
