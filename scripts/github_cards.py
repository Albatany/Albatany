"""Write the profile's GitHub and CodersRank cards with fresh numbers.

- stats.svg: the github-stats-extended stats numbers, drawn as a macOS window (stats_card.py).
- langs.svg: the same service's top languages, drawn as a heartbeat (langs_card.py).
- github.svg: both of them side by side in one image, which the README shows
  full width under the Music card so the edges line up.
- coderank.svg: the CodersRank score, rank and language badges, drawn as a
  macOS window (coderank_card.py) and shown after the Stack table.

The service reads GitHub with the owner's own sign-in, so private repositories
count, but it caches each URL for about three days. Every request here carries
a throwaway `v` parameter, which makes it read GitHub again.

Usage: python3 scripts/github_cards.py dist
"""
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import coderank_card
import langs_card
import stats_card

SERVICE = "https://github-stats-extended.vercel.app/api"
STATS = {"rank_icon": "github", "custom_title": "what am i doing in my life?", "show_icons": "true",
         "include_all_commits": "true", "theme": "onedark"}
LANGS = {"layout": "compact", "langs_count": langs_card.COUNT, "theme": "onedark"}
GAP = 12  # space between the two cards in github.svg


def fresh(path, user, params, attempts=3):
    query = urllib.parse.urlencode({"username": user, **params, "v": time.time_ns()})
    req = urllib.request.Request(f"{SERVICE}{path}?{query}", headers={"User-Agent": "github-profile-cards"})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError) as e:
            err = f"{path or '/'}: {e}"
            print(f"attempt {attempt + 1}: {err}", file=sys.stderr)
            if attempt < attempts - 1:
                time.sleep(10 * (attempt + 1))
    raise RuntimeError(err)


def _size(svg):
    m = re.match(r'\s*<svg\b[^>]*?\bwidth="(\d+)"[^>]*?\bheight="(\d+)"', svg)
    return int(m.group(1)), int(m.group(2))


def _title(svg):
    m = re.search(r"<title[^>]*>(.*?)</title>", svg, re.S)
    return m.group(1).strip() if m else ""


def _nest(svg, prefix, x):
    """The card as a nested <svg> at x, its ids renamed so the two cards never clash."""
    for name in set(re.findall(r'\bid="([\w-]+)"', svg)):
        svg = re.sub(rf'(\bid="|url\(#|aria-labelledby="){re.escape(name)}(?=[")])', rf"\g<1>{prefix}-{name}", svg)
    return re.sub(r"^<svg\b", f'<svg x="{x}" y="0"', svg.strip(), count=1)


def combine(left, right, gap=GAP):
    """Both cards in one SVG, side by side and top-aligned."""
    (lw, lh), (rw, rh) = _size(left), _size(right)
    w, h = lw + gap + rw, max(lh, rh)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="cards-t">\n'
            f'<title id="cards-t">{_title(left)}; {_title(right)}</title>\n'
            f"{_nest(left, 'stats', 0)}\n{_nest(right, 'langs', lw + gap)}\n</svg>\n")


def main():
    user = os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "Albatany"
    out = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out, exist_ok=True)

    stats = stats_card.parse(fresh("", user, STATS))
    langs = langs_card.parse(fresh("/top-langs", user, LANGS))
    coderank, coderank_data = coderank_card.card()
    cards = {"stats.svg": stats_card.render(stats), "langs.svg": langs_card.render(langs), "coderank.svg": coderank}
    cards["github.svg"] = combine(cards["stats.svg"], cards["langs.svg"])

    for name, svg in cards.items():
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(svg)
    print(f"wrote {out}/stats.svg (" + ", ".join(f"{l} {v}" for _, l, v in stats["rows"]) + f", rank {stats['rank']})")
    print(f"wrote {out}/langs.svg: " + ", ".join(f'{l["name"]} {l["pct"]:.1f}%' for l in langs))
    print(f"wrote {out}/coderank.svg: top {coderank_data['top']}%, {coderank_card.fmt_score(coderank_data['score'])}, " +
          ", ".join(f"top {b['rank']} {b['language']} {b['country']}" for b in coderank_data["badges"]))
    print(f"wrote {out}/github.svg (both, side by side)")


if __name__ == "__main__":
    main()
