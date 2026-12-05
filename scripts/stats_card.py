"""Draw the GitHub stats card as a macOS window, like the Music and terminal cards.

The numbers come from the github-stats-extended stats card, fetched fresh by
github_cards.py: its <desc> lists the totals, its <title> carries the rank, and
its rank ring animation says how far round the ring the rank reaches.
Icons are GitHub Octicons (MIT licence).
"""
import re
from xml.sax.saxutils import escape

W, H = 467, 195          # the same size as the service's card, so the README layout stays put
UI = "-apple-system, 'SF Pro Text', 'Segoe UI', Helvetica, Arial, sans-serif"
FG, DIM, SOFT, BLUE, ORANGE = "#f5f5f7", "#8e8e93", "#a1a1a6", "#64d2ff", "#ff9f0a"
ROWS = [  # (icon, label as the service's <desc> spells it)
    ("stars", "Total Stars Earned"),
    ("commits", "Total Commits"),
    ("prs", "Total PRs"),
    ("issues", "Total Issues"),
    ("contribs", "Contributed to (last year)"),
]
ICONS = {
    "github": "M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z",
    "stars": "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75.75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z",
    "commits": "M1.643 3.143L.427 1.927A.25.25 0 000 2.104V5.75c0 .138.112.25.25.25h3.646a.25.25 0 00.177-.427L2.715 4.215a6.5 6.5 0 11-1.18 4.458.75.75 0 10-1.493.154 8.001 8.001 0 101.6-5.684zM7.75 4a.75.75 0 01.75.75v2.992l2.028.812a.75.75 0 01-.557 1.392l-2.5-1A.75.75 0 017 8.25v-3.5A.75.75 0 017.75 4z",
    "prs": "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z",
    "issues": "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z",
    "contribs": "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8zM5 12.25v3.25a.25.25 0 00.4.2l1.45-1.087a.25.25 0 01.3 0L8.6 15.7a.25.25 0 00.4-.2v-3.25a.25.25 0 00-.25-.25h-3.5a.25.25 0 00-.25.25z",
}


def parse(svg):
    """Totals, rank and ring progress from the service's stats card."""
    desc = re.search(r"<desc[^>]*>([^<]*)</desc>", svg)
    if not desc or "Total Stars Earned" not in desc.group(1):
        raise ValueError("the stats card came back without stats")
    totals = {}
    for part in desc.group(1).split(","):
        label, _, number = part.rpartition(":")
        if number.strip().isdigit():
            totals[" ".join(label.split())] = int(number)
    head = re.search(r"<title[^>]*>([^<]*)</title>", svg)
    head = head.group(1) if head else ""
    rank = re.search(r"Rank:\s*([A-Z][+-]*)", head)
    offsets = [float(v) for v in re.findall(r"stroke-dashoffset:\s*([\d.]+)", svg)]
    progress = 1 - offsets[1] / offsets[0] if len(offsets) >= 2 and offsets[0] else None
    return {
        "title": head.rsplit(", Rank:", 1)[0].strip() or "GitHub stats",
        "rank": rank.group(1) if rank else None,
        "progress": progress,
        "rows": [(icon, label, totals.get(label)) for icon, label in ROWS],
    }


def short(n):
    """1234 -> 1.2k, 1080001 -> 1.1M, like the service prints them."""
    if n is None:
        return "–"
    for size, unit in ((1_000_000, "M"), (1_000, "k")):
        if n >= size:
            return f"{n / size:.1f}".rstrip("0").rstrip(".") + unit
    return str(n)


def esc(text):
    return escape(text, {'"': "&quot;"})


def render(stats):
    rows = []
    for i, (icon, label, value) in enumerate(stats["rows"]):
        y = 60 + i * 25
        rows.append(
            f'<g class="row" style="animation-delay: {300 + i * 120}ms">'
            f'<path transform="translate(22 {y - 12})" d="{ICONS[icon]}" fill="{BLUE}" fill-rule="evenodd"/>'
            f'<text x="48" y="{y}" class="label">{esc(label)}:</text>'
            f'<text x="290" y="{y}" class="value" text-anchor="end">{short(value)}</text>'
            "</g>"
        )

    cx, cy, r = 386, 104, 40
    ring = 2 * 3.141592653589793 * r
    progress = stats["progress"] if stats["progress"] is not None else 0
    target = ring * (1 - progress)
    rank = stats["rank"]
    caption = f'<text x="{cx}" y="{cy + r + 26}" class="cap" text-anchor="middle">RANK {esc(rank)}</text>' if rank else ""
    summary = ", ".join(f"{label}: {value}" for _, label, value in stats["rows"] if value is not None)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">
<title id="t">{esc(stats["title"])}{f", rank {esc(rank)}" if rank else ""}: {esc(summary)}</title>
<style>
  text {{ font-family: {UI}; }}
  .label {{ fill: {SOFT}; font-size: 13px; }}
  .value {{ fill: {FG}; font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; }}
  .cap {{ fill: {DIM}; font-size: 10px; font-weight: 600; letter-spacing: 1px; }}
  .row {{ opacity: 0; animation: fade .4s ease-in-out forwards; }}
  .ring {{ stroke-dasharray: {ring:.2f}; stroke-dashoffset: {target:.2f}; transform: rotate(-90deg); transform-origin: {cx}px {cy}px;
           animation: fill 1.2s ease-in-out forwards; }}
  @keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  @keyframes fill {{ from {{ stroke-dashoffset: {ring:.2f}; }} to {{ stroke-dashoffset: {target:.2f}; }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .row {{ opacity: 1; }} }}
</style>
<defs>
  <clipPath id="win"><rect width="{W}" height="{H}" rx="10"/></clipPath>
  <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#2e2e2e"/></linearGradient>
</defs>
<g clip-path="url(#win)">
  <rect width="{W}" height="{H}" fill="#1e1e1e"/>
  <rect width="{W}" height="28" fill="url(#bar)"/>
  <line x1="0" y1="28.5" x2="{W}" y2="28.5" stroke="#3d3d3d"/>
  <circle cx="20" cy="14" r="6" fill="#ff5f57"/><circle cx="40" cy="14" r="6" fill="#febc2e"/><circle cx="60" cy="14" r="6" fill="#28c840"/>
  <text x="{W // 2}" y="18" text-anchor="middle" font-size="12" font-weight="500" fill="{SOFT}">{esc(stats["title"])}</text>
  {"".join(rows)}
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#3d3d3d" stroke-width="6"/>
  <circle class="ring" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ORANGE}" stroke-width="6" stroke-linecap="round"/>
  <path transform="translate({cx - 20} {cy - 20}) scale(2.5)" d="{ICONS["github"]}" fill="{FG}"/>
  {caption}
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="#3d3d3d"/>
</svg>
"""
