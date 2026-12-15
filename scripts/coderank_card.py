"""Draw the CodersRank card as a macOS window, like the Music, stats and terminal cards.

The numbers come from CodersRank's public API:
  /v2/users/albatany
  /v2/users/albatany/languages
  /v2/users/albatany/badges

The avatar and language icons are embedded as data URIs, so the card is one
self-contained SVG. The README wraps it in a link to the profile.

Usage: python3 scripts/coderank_card.py dist/coderank.svg
"""
import base64
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USER = "albatany"
API = "https://api.codersrank.io/v2/users"
PROFILE = f"profile.codersrank.io/user/{USER}"
UA = {"User-Agent": "github-profile-coderank-card"}
ROOT = Path(__file__).resolve().parent.parent

W, H = 760, 340
UI = "-apple-system, 'SF Pro Text', 'Segoe UI', Helvetica, Arial, sans-serif"
FG, DIM, SOFT, LINE, BG = "#f5f5f7", "#8e8e93", "#a1a1a6", "#3d3d3d", "#1e1e1e"
TEAL, TEAL_DIM = "#5eead4", "#99f6e4"
HERO_TOP, HERO_BOTTOM = "#1b5a54", "#0f3b38"
BOX, BOX_LINE, ICON_FRAME = "#242426", "#3a3a3c", "#303032"
RANKS = (1, 5, 10, 50, 100)

# The same icon set the Stack table uses (skillicons.dev), plus the repo's ASM icon.
SLUG = {
    "Assembly": None, "Bash": "bash", "Batchfile": "bash", "C": "c", "C#": "cs",
    "C++": "cpp", "CSS": "css", "Electron": "electron", "Go": "go", "HTML": "html",
    "Java": "java", "JavaScript": "js", "JSON": "json", "Kotlin": "kotlin",
    "NodeJS": "nodejs", "PHP": "php", "PLpgSQL": "postgres", "Python": "py",
    "ReactJS": "react", "Ruby": "ruby", "Rust": "rust", "Shell": "bash",
    "Spring": "spring", "SQL": "mysql", "TSQL": "mysql", "TypeScript": "ts",
    "Unity3D": "unity", "Zig": "zig",
}


def get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read(), r.headers.get_content_type()


def api(path="", attempts=3):
    url = f"{API}/{USER}{path}"
    err = None
    for attempt in range(attempts):
        try:
            body, _ = get(url)
            return json.loads(body.decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            err = e
            print(f"attempt {attempt + 1}: {path or '/'}: {e}", file=sys.stderr)
            if attempt < attempts - 1:
                time.sleep(5 * (attempt + 1))
    raise RuntimeError(err)


def top_percent(position, total):
    """2502 / 628595 -> 1 (CodersRank shows the bucket, not 0.4%)."""
    if not position or not total or total <= 0:
        return 1
    return max(1, math.ceil(100 * position / total))


def bucket(rank):
    """A country rank of 18 is shown as a Top 50 badge, 4 as Top 5, and so on."""
    try:
        rank = int(rank)
    except (TypeError, ValueError):
        return RANKS[-1]
    return next((r for r in RANKS if r >= rank), RANKS[-1])


def pick_badges(badges, languages, country, count=3):
    """The highlighted language badges first, then the best of the rest."""
    score = {name: float(info.get("score") or 0) for name, info in languages.items()}
    found = []
    for badge in badges:
        name = badge.get("language")
        if badge.get("version") != "v1" or name not in score:
            continue
        found.append({
            "language": name,
            "rank": bucket(badge.get("rank")),
            "country": badge.get("location_name") or country,
            "highlighted": badge.get("visibility") == "highlighted",
            "score": score[name],
        })
    found.sort(key=lambda b: (not b["highlighted"], b["rank"], -b["score"], b["language"]))
    picked = found[:count]
    if len(picked) < count:
        used = {b["language"] for b in picked}
        rest = sorted(
            ((name, info) for name, info in languages.items() if name not in used),
            key=lambda item: (-(item[1].get("score") or 0), item[0]),
        )
        for name, info in rest:
            picked.append({
                "language": name,
                "rank": bucket(info.get("country_rank")),
                "country": country,
                "highlighted": False,
                "score": float(info.get("score") or 0),
            })
            if len(picked) == count:
                break
    return picked


def parse(user, languages, badges):
    name = " ".join(p for p in (user.get("first_name"), user.get("last_name")) if p) or USER.title()
    country = (user.get("location") or {}).get("country") or "Worldwide"
    return {
        "name": name,
        "score": float(user.get("total_score") or 0),
        "top": top_percent(user.get("position"), user.get("total_users")),
        "country": country,
        "badges": pick_badges(badges, languages, country),
        "avatar": user.get("avatar_url") or "",
    }


def fmt_score(score):
    return f"{score:,.1f}"


def cut(text, limit=14):
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def esc(text):
    return escape(str(text), {'"': "&quot;"})


def svg_uri(text):
    return "data:image/svg+xml;base64," + base64.b64encode(text.encode("utf-8")).decode("ascii")


def image_uri(body, kind="image/png"):
    return f"data:{kind};base64,{base64.b64encode(body).decode('ascii')}"


def avatar_uri(url):
    if not url:
        return None
    sep = "&" if "?" in url else "?"
    try:
        body, kind = get(f"{url}{sep}s=160", 15)
        return image_uri(body, kind)
    except Exception as e:  # the card must render even if GitHub's avatar is slow
        print(f"avatar skipped: {e}", file=sys.stderr)
        return None


def icon_uri(language):
    if language == "Assembly":
        path = ROOT / "assets" / "icons" / "asm.svg"
        try:
            return svg_uri(path.read_text(encoding="utf-8"))
        except OSError as e:
            print(f"icon skipped for {language}: {e}", file=sys.stderr)
            return None
    slug = SLUG.get(language)
    if not slug:
        return None
    try:
        body, _ = get(f"https://skillicons.dev/icons?i={slug}", 15)
        text = body.decode("utf-8")
        if "<svg" in text:
            return svg_uri(text)
    except Exception as e:
        print(f"icon skipped for {language}: {e}", file=sys.stderr)
    return None


def render(data, avatar=None, icons=None):
    icons = icons or {}
    badges = data.get("badges") or []
    name = data.get("name") or "CodersRank"
    top = data.get("top") or 1
    score = data.get("score") or 0
    summary = "; ".join(f"Top {b['rank']} {b['language']} {b['country']}" for b in badges) or "no badges yet"
    title = f"CodersRank: {name}, Top {top}% worldwide, {fmt_score(score)} score; {summary}"
    cx, cy, r = W - 92, 114, 50
    ring = 2 * math.pi * r
    arc = ring * max(0.0, min(1.0, 1 - top / 100))  # Top 1% fills 99% of the ring

    if avatar:
        avatar_art = (f'<image href="{avatar}" x="44" y="66" width="96" height="96" '
                      f'preserveAspectRatio="xMidYMid slice" clip-path="url(#cr-av)"/>')
    else:
        initials = "".join(p[0] for p in name.split()[:2]).upper() or "CR"
        avatar_art = (f'<circle cx="92" cy="114" r="48" fill="#2a4f4c"/>'
                      f'<text x="92" y="124" text-anchor="middle" font-size="28" font-weight="700" fill="{TEAL_DIM}">{esc(initials)}</text>')

    cw = (W - 40 - 24) / 3
    boxes = []
    for i, badge in enumerate(badges[:3]):
        x, y = 20 + i * (cw + 12), 216
        lang = badge["language"]
        icon = icons.get(lang)
        if icon:
            icon_art = (f'<image href="{icon}" x="{x + 14:.1f}" y="{y + 26}" width="48" height="48" '
                        f'preserveAspectRatio="xMidYMid meet"/>')
        else:
            icon_art = (f'<rect x="{x + 14:.1f}" y="{y + 26}" width="48" height="48" rx="11" fill="{ICON_FRAME}"/>'
                        f'<text x="{x + 38:.1f}" y="{y + 58}" text-anchor="middle" font-size="22" font-weight="700" fill="{TEAL_DIM}">{esc(lang[0].upper())}</text>')
        boxes.append(
            f'<g class="box" style="animation-delay: {420 + i * 80}ms">'
            f'<rect x="{x:.1f}" y="{y}" width="{cw:.1f}" height="100" rx="12" fill="{BOX}" stroke="{BOX_LINE}"/>'
            f'<line x1="{x + 16:.1f}" y1="{y + 1:.1f}" x2="{x + cw - 16:.1f}" y2="{y + 1:.1f}" stroke="#ffffff" stroke-opacity=".05"/>'
            f'<rect x="{x + 12:.1f}" y="{y + 24}" width="52" height="52" rx="12" fill="{ICON_FRAME}"/>'
            f'{icon_art}'
            f'<text x="{x + 76:.1f}" y="{y + 38}" class="cap">TOP {badge["rank"]}</text>'
            f'<text x="{x + 76:.1f}" y="{y + 62}" class="lang">{esc(cut(lang))}</text>'
            f'<text x="{x + 76:.1f}" y="{y + 82}" class="where">{esc(cut(badge["country"], 18))}</text>'
            f'</g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="cr-t">
<title id="cr-t">{esc(title)}</title>
<style>
  text {{ font-family: {UI}; }}
  .name {{ font-size: 24px; font-weight: 700; fill: #ffffff; opacity: 0; animation: rise .45s ease-out .18s forwards; }}
  .score {{ font-variant-numeric: tabular-nums; opacity: 0; animation: rise .45s ease-out .34s forwards; }}
  .cap {{ font-size: 10px; font-weight: 700; letter-spacing: 1.2px; fill: {DIM}; }}
  .lang {{ font-size: 16px; font-weight: 600; fill: {FG}; }}
  .where {{ font-size: 12px; fill: {DIM}; }}
  .avatar {{ opacity: 0; transform-box: fill-box; transform-origin: center; animation: pop .55s cubic-bezier(.22,1,.36,1) .1s forwards; }}
  .rank {{ opacity: 0; animation: rise .45s ease-out .26s forwards; }}
  .rank-cap {{ font-size: 8.5px; font-weight: 700; letter-spacing: 1px; fill: {TEAL_DIM}; }}
  .rank-big {{ font-size: 34px; font-weight: 700; fill: #ffffff; font-variant-numeric: tabular-nums; }}
  .ring {{ animation: sweep 1.2s ease-out .3s both; }}
  .box {{ opacity: 0; animation: rise .45s ease-out forwards; }}
  .dot {{ transform-box: fill-box; transform-origin: center; animation: pulse 2.4s ease-in-out infinite; }}
  .foot {{ font-size: 10px; fill: #6e6e73; }}
  @keyframes rise {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: translateY(0); }} }}
  @keyframes pop {{ from {{ opacity: 0; transform: scale(.85); }} to {{ opacity: 1; transform: scale(1); }} }}
  @keyframes pulse {{ 0%, 100% {{ transform: scale(1); opacity: 1; }} 50% {{ transform: scale(1.5); opacity: .55; }} }}
  @keyframes sweep {{ from {{ stroke-dashoffset: {ring:.2f}; }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .avatar, .name, .rank, .score, .box {{ opacity: 1; transform: none !important; }} }}
</style>
<defs>
  <clipPath id="cr-win"><rect width="{W}" height="{H}" rx="10"/></clipPath>
  <clipPath id="cr-av"><circle cx="92" cy="114" r="48"/></clipPath>
  <linearGradient id="cr-bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3a3a"/><stop offset="1" stop-color="#2e2e2e"/></linearGradient>
  <linearGradient id="cr-hero" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{HERO_TOP}"/><stop offset="1" stop-color="{HERO_BOTTOM}"/></linearGradient>
  <radialGradient id="cr-glow" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="{TEAL}" stop-opacity=".22"/><stop offset="1" stop-color="{TEAL}" stop-opacity="0"/></radialGradient>
</defs>
<g clip-path="url(#cr-win)">
  <rect width="{W}" height="{H}" fill="{BG}"/>
  <rect width="{W}" height="28" fill="url(#cr-bar)"/>
  <line x1="0" y1="28.5" x2="{W}" y2="28.5" stroke="{LINE}"/>
  <circle cx="20" cy="14" r="6" fill="#ff5f57"/><circle cx="40" cy="14" r="6" fill="#febc2e"/><circle cx="60" cy="14" r="6" fill="#28c840"/>
  <text x="{W // 2}" y="18" text-anchor="middle" font-size="12" font-weight="500" fill="{SOFT}">CodersRank</text>
  <rect x="0" y="28" width="{W}" height="172" fill="url(#cr-hero)"/>
  <circle cx="92" cy="114" r="150" fill="url(#cr-glow)"/>
  <g class="avatar">
    <circle cx="92" cy="114" r="52" fill="#0b2927" opacity=".45"/>
    <circle cx="92" cy="114" r="52" fill="none" stroke="#ffffff" stroke-opacity=".22" stroke-width="1.5"/>
    {avatar_art}
  </g>
  <text x="164" y="84" class="name">{esc(name)}</text>
  <text x="164" y="108" class="cap">CODERSRANK SCORE</text>
  <text x="164" y="150" class="score" font-size="32" font-weight="700" fill="#ffffff">{esc(fmt_score(score))}</text>
  <g class="rank">
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="#0b2927" opacity=".45"/>
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#ffffff" stroke-opacity=".14" stroke-width="5"/>
    <circle class="ring" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{TEAL}" stroke-width="5" stroke-linecap="round" stroke-dasharray="{ring:.2f}" stroke-dashoffset="{ring - arc:.2f}" transform="rotate(-90 {cx} {cy})"/>
    <text x="{cx}" y="{cy - 18}" text-anchor="middle" class="rank-cap">TOP</text>
    <text x="{cx}" y="{cy + 12}" text-anchor="middle" class="rank-big">{top}%</text>
    <text x="{cx}" y="{cy + 28}" text-anchor="middle" class="rank-cap">WORLDWIDE</text>
  </g>
  <text x="{W - 20}" y="188" text-anchor="end" font-size="11" fill="{TEAL_DIM}" opacity=".85">view profile ↗</text>
  <line x1="0" y1="200.5" x2="{W}" y2="200.5" stroke="{LINE}"/>
  {"".join(boxes)}
  <circle class="dot" cx="23" cy="326.5" r="3" fill="{TEAL}"/>
  <text x="33" y="330" class="foot">{PROFILE}</text>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="{LINE}"/>
</svg>
"""


def card():
    """Fetch the live profile and draw the card; returns the SVG and the data it used."""
    data = parse(api(""), api("/languages"), api("/badges").get("badges", []))
    avatar = avatar_uri(data["avatar"])
    icons = {b["language"]: icon_uri(b["language"]) for b in data["badges"]}
    return render(data, avatar, icons), data


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "coderank.svg"
    svg, data = card()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out}: {data['name']}, top {data['top']}%, {fmt_score(data['score'])}, " +
          ", ".join(f"top {b['rank']} {b['language']} {b['country']}" for b in data["badges"]))


if __name__ == "__main__":
    main()
