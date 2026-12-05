"""Draw the "Most Used Languages" card as a heartbeat (ECG) trace.

Each beat is one language and its spike height is that language's share, so
the shape always follows the real numbers. The animation is a hospital
monitor: a gap sweeps across the line and a bright dot redraws it, 100 bpm.

It is drawn as a macOS window, like the Music, terminal and stats cards.
See github_cards.py for where the numbers come from.
"""
import html
import re
from xml.sax.saxutils import escape

ROW = re.compile(
    r'<circle[^>]*fill="(#[0-9A-Fa-f]{3,8})"[^>]*/>\s*'
    r"<text[^>]*lang-name[^>]*>\s*(.+?)\s+([\d.]+)%\s*</text>",
    re.S,
)
COUNT = 12
W, H = 420, 195          # same height as the stats card, so both scale alike in the README
X0, X1 = 20, W - 20      # trace area
SPAN = X1 - X0
BASE, PEAK = 94, 46      # baseline and highest spike
R_AT = 0.45              # where the R spike sits inside a beat
BEAT_S = 0.6             # seconds per beat (100 bpm)
UI = "-apple-system, 'SF Pro Text', 'Segoe UI', Helvetica, Arial, sans-serif"
FG, DIM, SOFT, BG, LINE = "#ececec", "#8e8e93", "#a1a1a6", "#1e1e1e", "#3d3d3d"   # macOS window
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
             (R_AT, -height), (.52, 8), (.58, 0), (.66, -4), (.72, -6), (.78, -4), (.86, 0), (1, 0)]
    return [(round(x + fx * w, 2), round(BASE + dy, 2)) for fx, dy in shape]


def short(name, limit=12):
    name = SHORT.get(name, name)
    return name if len(name) <= limit else name[: limit - 1] + "…"


def esc(text):
    return escape(text, {'"': "&quot;"})


def follow(points):
    """@keyframes that walk the dot along the trace at a constant horizontal speed."""
    frames = " ".join(f"{100 * (x - X0) / SPAN:.3f}% {{ transform: translate({x}px, {y}px); }}" for x, y in points)
    return f"@keyframes follow {{ {frames} }}"


def render(langs):
    n = max(len(langs), 1)
    bw = SPAN / n
    best = max((l["pct"] for l in langs), default=1) or 1
    dur = BEAT_S * n

    segs, points = [], []
    for lang in langs:
        pts = beat(X0 + len(segs) * bw, bw, 8 + (BASE - PEAK - 8) * lang["pct"] / best)
        segs.append((pts, legible(lang["color"])))
        points += pts if not points else pts[1:]
    if not langs:
        pts = beat(X0, SPAN, 0)
        segs, points = [(pts, FALLBACK)], pts

    trace = "".join(
        f'<polyline class="seg s{i}" points="{" ".join(f"{x},{y}" for x, y in pts)}" stroke="{color}"/>'
        for i, (pts, color) in enumerate(segs)
    )

    grid = "".join(f'<path d="M{x} 38V110"/>' for x in range(X0, X1 + 1, 20))
    grid += "".join(f'<path d="M{X0} {y}H{X1}"/>' for y in range(42, 111, 17))

    cols, cw = 3, (W - 50 + 14) / 3   # last column's percentages end 25px from the edge
    legend = []
    for i, lang in enumerate(langs):
        x, y = 25 + (i % cols) * cw, 130 + (i // cols) * 16
        legend.append(
            f'<g class="stagger" style="animation-delay: {450 + i * 60}ms">'
            f'<circle cx="{x + 5:.1f}" cy="{y - 4}" r="4.5" fill="{legible(lang["color"])}"/>'
            f'<text x="{x + 15:.1f}" y="{y}" class="lang">{esc(short(lang["name"]))}</text>'
            f'<text x="{x + cw - 14:.1f}" y="{y}" class="lang pct" text-anchor="end">{lang["pct"]:.1f}%</text>'
            "</g>"
        )
    if not langs:
        legend.append('<text x="25" y="136" class="lang">No languages yet</text>')

    summary = ", ".join(f'{l["name"]} {l["pct"]:.1f}%' for l in langs) or "none yet"
    peak = 100 * R_AT

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" role="img" aria-labelledby="t">
<title id="t">Most used languages: {esc(summary)}</title>
<style>
  text {{ font-family: {UI}; }}
  .lang {{ font-size: 11px; fill: {FG}; }}
  .pct {{ fill: {DIM}; font-variant-numeric: tabular-nums; }}
  .stagger {{ opacity: 0; animation: fade .3s ease-in-out forwards; }}
  .grid path {{ stroke: #ffffff; stroke-opacity: .05; }}
  polyline {{ fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }}
  .gap {{ animation: sweep {dur:.2f}s linear infinite; }}
  .cursor {{ animation: follow {dur:.2f}s linear infinite; }}
  .heart {{ transform-box: fill-box; transform-origin: center; animation: pulse {BEAT_S}s ease-out infinite; }}
  @keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  @keyframes pulse {{ 0%, {peak - 8:.0f}% {{ transform: scale(1); }} {peak:.0f}% {{ transform: scale(1.22); }} {peak + 25:.0f}%, 100% {{ transform: scale(1); }} }}
  @keyframes sweep {{ from {{ transform: translateX(0); }} to {{ transform: translateX({SPAN}px); }} }}
  {follow(points)}
  @media (prefers-reduced-motion: reduce) {{
    .fx {{ display: none; }}
    * {{ animation: none !important; opacity: 1 !important; }}
  }}
</style>
<defs>
  <clipPath id="win"><rect width="{W}" height="{H}" rx="10"/></clipPath>
  <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#2e2e2e"/></linearGradient>
  <linearGradient id="fadegap" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{BG}"/><stop offset=".45" stop-color="{BG}"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/>
  </linearGradient>
  <clipPath id="screen"><rect x="{X0 - 4}" y="34" width="{SPAN + 8}" height="80"/></clipPath>
</defs>
<g clip-path="url(#win)">
  <rect width="{W}" height="{H}" fill="{BG}"/>
  <rect width="{W}" height="28" fill="url(#bar)"/>
  <line x1="0" y1="28.5" x2="{W}" y2="28.5" stroke="{LINE}"/>
  <circle cx="20" cy="14" r="6" fill="#ff5f57"/><circle cx="40" cy="14" r="6" fill="#febc2e"/><circle cx="60" cy="14" r="6" fill="#28c840"/>
  <text x="{W // 2}" y="18" text-anchor="middle" font-size="12" font-weight="500" fill="{SOFT}">Most Used Languages</text>
  <g transform="translate({W - 30} 7)"><path class="heart" d="M8 14.5S1 10.2 1 5.4A3.7 3.7 0 0 1 8 3.6a3.7 3.7 0 0 1 7 1.8c0 4.8-7 9.1-7 9.1z" fill="#ff5f57"/></g>
  <g class="grid">{grid}</g>
  <g class="trace">{trace}</g>
  <g class="fx" clip-path="url(#screen)">
    <rect class="gap" x="{X0 + 3}" y="38" width="34" height="72" fill="url(#fadegap)"/>
    <g class="cursor"><circle r="6" fill="#ffffff" opacity=".18"/><circle r="2.6" fill="#ffffff"/></g>
  </g>
  {"".join(legend)}
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="{LINE}"/>
</svg>
"""
