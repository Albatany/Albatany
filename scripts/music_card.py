"""Render a macOS-style "Music" card (SVG) from Last.fm or ListenBrainz.

The top of the card spotlights a random artist from the listener's library,
and the bottom lists the five most played artists.

Last.fm moved its listening-history methods behind the paid Pro plan, so every
Last.fm list that can name the listener's artists is tried in turn, and the
refused ones are logged. ListenBrainz (free and open) is used first when the
LISTENBRAINZ_USER variable is set. When no source answers because of a paywall
or missing stats, the last published card stays up and the run only warns.

Usage: LASTFM_API_KEY=... [LISTENBRAINZ_USER=...] python3 scripts/music_card.py dist/music.svg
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

LASTFM = "https://ws.audioscrobbler.com/2.0/"
LISTENBRAINZ = "https://api.listenbrainz.org/1"
UA = {"User-Agent": "github-profile-music-card"}
PLACEHOLDER = "2a96cbd8b46e442fc41c2b86b821562f"  # Last.fm's grey star image
POOL = 50  # how many artists the spotlight picks from
PRO_ONLY = 33  # Last.fm error code: "Pro Required"
# Last.fm lists that can name the listener's artists, best first:
# (method, extra params, list key, item key, path to the artist's name, period).
# Tracks and albums are added up per artist, so their play counts are close, not exact.
LASTFM_SOURCES = [
    ("user.gettopartists", {"period": "overall"}, "topartists", "artist", ("name",), "ALL TIME"),
    ("library.getartists", {}, "artists", "artist", ("name",), "ALL TIME"),
    ("user.gettoptracks", {"period": "overall", "limit": 1000}, "toptracks", "track", ("artist", "name"), "ALL TIME"),
    ("user.gettopalbums", {"period": "overall", "limit": 1000}, "topalbums", "album", ("artist", "name"), "ALL TIME"),
    ("user.getweeklyartistchart", {}, "weeklyartistchart", "artist", ("name",), "THIS WEEK"),
    ("user.getweeklytrackchart", {}, "weeklytrackchart", "track", ("artist", "#text"), "THIS WEEK"),
    ("user.getweeklyalbumchart", {}, "weeklyalbumchart", "album", ("artist", "#text"), "THIS WEEK"),
]
UI = "-apple-system, 'SF Pro Text', 'Segoe UI', Helvetica, Arial, sans-serif"
W = 680


class Refused(Exception):
    """A source said no. `known` marks refusals no code change can fix (Pro only, stats not ready)."""

    def __init__(self, reason, known=False):
        super().__init__(reason)
        self.known = known


def tally(payload, list_key, item_key="artist", name_path=("name",)):
    """Plays per artist from a Last.fm list; tracks or albums by the same artist are added up."""
    if "error" in payload:
        raise ValueError(f"Last.fm error {payload['error']}: {payload.get('message', '')}")
    items = payload.get(list_key, {}).get(item_key, [])
    plays = {}
    for item in [items] if isinstance(items, dict) else items:
        name = item
        for step in name_path:
            name = name.get(step, "") if isinstance(name, dict) else ""
        if name:
            plays[name] = plays.get(name, 0) + int(item.get("playcount") or 0)
    return plays


def listenbrainz_plays(stats):
    """Plays per artist from ListenBrainz's /stats/user/<name>/artists answer."""
    plays = {}
    for a in stats.get("payload", {}).get("artists", []):
        plays[a["artist_name"]] = plays.get(a["artist_name"], 0) + int(a["listen_count"])
    return plays


def parse(plays, scrobbles=None, period="ALL TIME", source="Last.fm"):
    order = sorted(plays.items(), key=lambda kv: -kv[1])[:POOL]  # stable: ties keep the source's order
    ranked = [{"name": n, "plays": p, "rank": i + 1} for i, (n, p) in enumerate(order)]
    return {"top": ranked[:5], "pool": ranked, "period": period, "scrobbles": scrobbles, "source": source}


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
    title = f'{data.get("source", "Last.fm")}: on shuffle, {name}' + (f" ({sub})" if sub else "")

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
    unit = "LISTENS" if data.get("source") == "ListenBrainz" else "SCROBBLES"
    scrobbles = (f'<text x="660" y="160" class="cap" fill="#8e8e93" text-anchor="end">{data["scrobbles"]:,} {unit}</text>'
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


def refusal(method, status, body):
    """Turn a Last.fm HTTP error into Refused; the body carries the real reason."""
    try:
        code = json.loads(body).get("error")
    except (ValueError, AttributeError):
        code = None
    return Refused(f"Last.fm {method}: HTTP {status} {body[:300]}", known=code == PRO_ONLY)


def api(method, key, attempts=3, **params):
    query = urllib.parse.urlencode({"method": method, "api_key": key, "format": "json", **params})
    req = urllib.request.Request(f"{LASTFM}?{query}", headers=UA)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            err = refusal(method, e.code, e.read(300).decode("utf-8", "replace"))
            if 400 <= e.code < 500 and e.code != 429:
                raise err  # a refusal, not a hiccup: asking again will not help
        except urllib.error.URLError as e:
            err = Refused(f"Last.fm {method}: {e.reason}")
        print(f"attempt {attempt + 1}: {err}", file=sys.stderr)
        if attempt < attempts - 1:
            time.sleep(15 * (attempt + 1))
    raise err


def optional(method, key, **params):
    """Extras the card can live without: one try, and None if Last.fm refuses."""
    try:
        return api(method, key, attempts=1, **params)
    except Refused:
        return None


def from_lastfm(key, user):
    """The first Last.fm list that answers, plus a way to find an artist's cover."""
    refused = []
    for method, params, list_key, item_key, name_path, period in LASTFM_SOURCES:
        try:
            plays = tally(api(method, key, user=user, **{"limit": POOL, **params}), list_key, item_key, name_path)
        except (Refused, ValueError) as e:
            print(f"skip {method}: {e}", file=sys.stderr)
            refused.append(e)
            continue
        print(f"using Last.fm {method} ({period.lower()})")
        info = optional("user.getinfo", key, user=user) or {}
        scrobbles = info.get("user", {}).get("playcount")
        data = parse(plays, int(scrobbles) if scrobbles is not None else None, period, "Last.fm")
        return data, lambda artist: album_cover(optional("artist.gettopalbums", key, artist=artist, limit=3) or {})
    raise Refused("every Last.fm list refused", known=all(getattr(e, "known", False) for e in refused))


def listenbrainz(path):
    """GET a ListenBrainz API path; None when it has nothing yet (HTTP 204)."""
    req = urllib.request.Request(f"{LISTENBRAINZ}{path}", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r) if r.status != 204 else None
    except urllib.error.HTTPError as e:
        raise Refused(f"ListenBrainz {path.split('?')[0]}: HTTP {e.code} {e.read(200).decode('utf-8', 'replace')}")
    except urllib.error.URLError as e:
        raise Refused(f"ListenBrainz {path.split('?')[0]}: {e.reason}")


def listenbrainz_cover(release_groups, artist):
    """Cover Art Archive thumbnail of the listener's top album by `artist`, or None."""
    for rg in (release_groups or {}).get("payload", {}).get("release_groups", []):
        if rg.get("artist_name") == artist and rg.get("caa_release_mbid") and rg.get("caa_id"):
            return f"https://coverartarchive.org/release/{rg['caa_release_mbid']}/{rg['caa_id']}-250.jpg"
    return None


def from_listenbrainz(user):
    name = urllib.parse.quote(user)
    stats = listenbrainz(f"/stats/user/{name}/artists?range=all_time&count={POOL}")
    if not stats:
        raise Refused("ListenBrainz has not worked out this user's stats yet", known=True)
    print("using ListenBrainz (all time)")
    try:
        count = (listenbrainz(f"/user/{name}/listen-count") or {}).get("payload", {}).get("count")
    except Refused:
        count = None
    data = parse(listenbrainz_plays(stats), count, "ALL TIME", "ListenBrainz")

    def cover(artist):
        try:
            return listenbrainz_cover(listenbrainz(f"/stats/user/{name}/release-groups?range=all_time&count=100"), artist)
        except Refused:
            return None
    return data, cover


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
    out = sys.argv[1] if len(sys.argv) > 1 else "dist/music.svg"
    key = os.environ.get("LASTFM_API_KEY")
    brainz = os.environ.get("LISTENBRAINZ_USER")
    user = os.environ.get("LASTFM_USER", "AceBreaker420")
    sources = ([lambda: from_listenbrainz(brainz)] if brainz else []) + ([lambda: from_lastfm(key, user)] if key else [])
    if not sources:
        sys.exit("set LASTFM_API_KEY or LISTENBRAINZ_USER")

    refused = []
    for source in sources:
        try:
            data, cover_of = source()
            break
        except Refused as e:
            refused.append(e)
    else:
        why = "; ".join(str(e) for e in refused)
        if all(e.known for e in refused):
            # Nothing to fix in code (a paywall, or stats not ready): keep the last card, warn, stay green.
            print(f"::warning title=Music card not updated::{why}. The last published card stays up.")
            return
        sys.exit(f"no music source answered: {why}")

    spot = pick(data)
    cover = cover_data_uri(cover_of(spot["name"])) if spot else None
    svg = render(data, spot, cover)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out} from {data['source']}: spotlight {spot and spot['name']!r}, "
          f"cover {'yes' if cover else 'no'}, plays in total {data['scrobbles']}")


if __name__ == "__main__":
    main()
