"""Render the "Most Used Languages" card as a heartbeat (ECG) trace.

Each beat is one language: the taller the spike, the more code in it.
The numbers come from the github-stats-extended top-langs card the profile
already used (it counts private repos too), so only the drawing changes.
The style matches that service's onedark stats card, which sits next to it.

Usage: python3 scripts/langs_card.py dist/langs.svg
"""
import html
import os
import re
import sys
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

SOURCE = "https://github-stats-extended.vercel.app/api/top-langs"
ROW = re.compile(
    r'<circle[^>]*fill="(#[0-9A-Fa-f]{3,8})"[^>]*/>\s*'
    r"<text[^>]*lang-name[^>]*>\s*(.+?)\s+([\d.]+)%\s*</text>",
    re.S,
)
COUNT = 12
W, H = 420, 195          # same height as the stats card, so both scale alike in the README
X0, X1 = 20, W - 20      # trace area
BASE, PEAK = 100, 52     # baseline and highest spike
BEAT_S = 0.6             # seconds per beat (100 bpm)
FONT = "'Segoe UI', Ubuntu, Sans-Serif"
TITLE, TEXT, BG, BORDER = "#e4bf7a", "#df6d74", "#282c34", "#e4e2e2"   # onedark
FALLBACK = "#9aa0a6"
SHORT = {"Jupyter Notebook": "Jupyter", "Visual Basic .NET": "VB.NET", "Vim Script": "Vim"}


def parse(svg):
    """Read name, colour and share of each language from the compact top-langs card."""
    langs = [{"name": html.unescape(n).strip(), "color": c, "pct": float(p)} for c, n, p in ROW.findall(svg)]
    if not langs:
        raise ValueError("no languages found in the top-langs card")
    return langs


def _lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def legible(color, floor=0.18):
    """Lighten colours that would vanish on the dark card (3:1 contrast or better)."""
    try:
        rgb = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return FALLBACK
    for step in range(0, 101, 5):
        mixed = tuple(round(v + (255 - v) * step / 100) for v in rgb)
        if _lum(mixed) >= floor:
            return "#%02x%02x%02x" % mixed
    return "#ffffff"


def beat(x, w, height):
    """One PQRST complex starting at x, w wide, with an R spike `height` tall."""
    shape = [(0, 0), (.12, 0), (.16, -3), (.20, -4), (.24, 0), (.34, 0), (.38, 4),
             (.45, -height), (.52, 8), (.58, 0), (.66, -4), (.72, -6), (.78, -4), (.86, 0), (1, 0)]
    return [(round(x + fx * w, 2), round(BASE + dy, 2)) for fx, dy in shape]


def short(name, limit=12):
    name = SHORT.get(name, name)
    return name if len(name) <= limit else name[: limit - 1] + "…"


def esc(text):
    return escape(text, {'"': "&quot;"})


def render(langs):
    n = max(len(langs), 1)
    bw = (X1 - X0) / n
    best = max((l["pct"] for l in langs), default=1) or 1
    dur = round(BEAT_S * n, 2)

    segments, points = [], []
    for i, lang in enumerate(langs):
        pts = beat(X0 + i * bw, bw, 8 + (BASE - PEAK - 8) * lang["pct"] / best)
        points += pts if not points else pts[1:]
        d = " ".join(f"{x},{y}" for x, y in pts)
        segments.append(f'<polyline points="{d}" stroke="{legible(lang["color"])}"/>')
    if not langs:
        points = [(X0, BASE), (X1, BASE)]
        segments.append(f'<polyline points="{X0},{BASE} {X1},{BASE}" stroke="{FALLBACK}"/>')

    # The cursor moves at a constant horizontal speed, so keyframes are spaced by x.
    span = X1 - X0
    frames = "".join(
        f"{100 * (x - X0) / span:.3f}% {{ transform: translate({x}px, {y}px); }}" for x, y in points
    )

    grid = "".join(f'<path d="M{x} 44V116"/>' for x in range(X0, X1 + 1, 20))
    grid += "".join(f'<path d="M{X0} {y}H{X1}"/>' for y in range(48, 117, 17))

    cols, cw = 3, (W - 50 + 14) / 3   # last column's percentages end 25px from the edge
    legend = []
    for i, lang in enumerate(langs):
        x, y = 25 + (i % cols) * cw, 133 + (i // cols) * 16
        legend.append(
            f'<g class="stagger" style="animation-delay: {450 + i * 60}ms">'
            f'<circle cx="{x + 5:.1f}" cy="{y - 4}" r="4.5" fill="{legible(lang["color"])}"/>'
            f'<text x="{x + 15:.1f}" y="{y}" class="lang">{esc(short(lang["name"]))}</text>'
            f'<text x="{x + cw - 14:.1f}" y="{y}" class="lang pct" text-anchor="end">{lang["pct"]:.1f}%</text>'
            "</g>"
        )
    if not langs:
        legend.append(f'<text x="25" y="140" class="lang">No languages yet</text>')

    summary = ", ".join(f'{l["name"]} {l["pct"]:.1f}%' for l in langs) or "none yet"
    r_at = 0.45  # where the R spike sits inside a beat, for the heart pulse

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" role="img" aria-labelledby="t">
<title id="t">Most used languages: {esc(summary)}</title>
<style>
  .header {{ font: 600 18px {FONT}; fill: {TITLE}; animation: fade .8s ease-in-out forwards; }}
  @supports (-moz-appearance: auto) {{ .header {{ font-size: 15.5px; }} }}
  .lang {{ font: 400 11px {FONT}; fill: {TEXT}; }}
  .pct {{ opacity: .75; font-variant-numeric: tabular-nums; }}
  .stagger {{ opacity: 0; animation: fade .3s ease-in-out forwards; }}
  .grid path {{ stroke: {TITLE}; stroke-opacity: .07; }}
  .trace polyline {{ fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }}
  .gap {{ animation: sweep {dur}s linear infinite; }}
  .cursor {{ animation: follow {dur}s linear infinite; }}
  .heart {{ transform-box: fill-box; transform-origin: center; animation: pulse {BEAT_S}s ease-out infinite; }}
  @keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  @keyframes sweep {{ from {{ transform: translateX(0); }} to {{ transform: translateX({span}px); }} }}
  @keyframes follow {{ {frames} }}
  @keyframes pulse {{ 0%, {r_at * 100 - 8:.0f}% {{ transform: scale(1); }} {r_at * 100:.0f}% {{ transform: scale(1.22); }} {r_at * 100 + 25:.0f}%, 100% {{ transform: scale(1); }} }}
  @media (prefers-reduced-motion: reduce) {{
    .gap, .cursor {{ display: none; }}
    * {{ animation: none !important; opacity: 1 !important; }}
  }}
</style>
<defs>
  <linearGradient id="fadegap" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{BG}"/><stop offset=".45" stop-color="{BG}"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/>
  </linearGradient>
  <clipPath id="screen"><rect x="{X0 - 4}" y="40" width="{span + 8}" height="80"/></clipPath>
</defs>
<rect x=".5" y=".5" rx="4.5" width="{W - 1}" height="{H - 1}" fill="{BG}" stroke="{BORDER}"/>
<text x="25" y="35" class="header">Most Used Languages</text>
<g transform="translate({W - 41} 21)"><path class="heart" d="M8 14.5S1 10.2 1 5.4A3.7 3.7 0 0 1 8 3.6a3.7 3.7 0 0 1 7 1.8c0 4.8-7 9.1-7 9.1z" fill="{TEXT}"/></g>
<g class="grid">{grid}</g>
<g class="trace">{"".join(segments)}</g>
<g clip-path="url(#screen)">
  <rect class="gap" x="{X0 + 3}" y="44" width="34" height="72" fill="url(#fadegap)"/>
  <g class="cursor"><circle r="6" fill="#ffffff" opacity=".18"/><circle r="2.6" fill="#ffffff"/></g>
</g>
{"".join(legend)}
</svg>
"""


def fetch(user, count=COUNT):
    query = urllib.parse.urlencode({"username": user, "layout": "compact", "langs_count": count, "theme": "onedark"})
    req = urllib.request.Request(f"{SOURCE}?{query}", headers={"User-Agent": "github-profile-langs-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def main():
    user = os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "Albatany"
    out = sys.argv[1] if len(sys.argv) > 1 else "dist/langs.svg"

    langs = parse(fetch(user))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(langs))
    print(f"wrote {out}: " + ", ".join(f'{l["name"]} {l["pct"]:.1f}%' for l in langs))


if __name__ == "__main__":
    main()
