"""Write the profile's two GitHub cards with fresh numbers.

- stats.svg: the github-stats-extended stats card, mirrored as is.
- langs.svg: the same service's top languages, drawn as a heartbeat (langs_card.py).

The service reads GitHub with the owner's own sign-in, so private repositories
count, but it caches each URL for about three days. Every request here carries
a throwaway `v` parameter, which makes it read GitHub again.

Usage: python3 scripts/github_cards.py dist
"""
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from langs_card import COUNT, parse, render

SERVICE = "https://github-stats-extended.vercel.app/api"
STATS = {"rank_icon": "github", "custom_title": "what am i doing in my life?", "show_icons": "true",
         "include_all_commits": "true", "theme": "onedark"}
LANGS = {"layout": "compact", "langs_count": COUNT, "theme": "onedark"}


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


def check_stats(svg):
    """The service answers errors with an SVG too; never publish one of those."""
    if "Total Stars Earned" not in svg or "<svg" not in svg:
        raise ValueError("the stats card came back without stats")
    return svg


def main():
    user = os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "Albatany"
    out = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out, exist_ok=True)

    stats = check_stats(fresh("", user, STATS))
    langs = parse(fresh("/top-langs", user, LANGS))
    variant = os.environ.get("LANGS_VARIANT") or None
    svg = render(langs, variant)

    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats)
    with open(os.path.join(out, "langs.svg"), "w", encoding="utf-8") as f:
        f.write(svg)
    picked = svg.split('data-variant="', 1)[1].split('"', 1)[0]
    print(f"wrote {out}/stats.svg and {out}/langs.svg ({picked}): "
          + ", ".join(f'{l["name"]} {l["pct"]:.1f}%' for l in langs))


if __name__ == "__main__":
    main()
