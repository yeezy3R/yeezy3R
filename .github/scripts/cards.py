"""Generates profile/stats.svg and profile/top-langs.svg from public GitHub data.

Uses only the REST API with the workflow's GITHUB_TOKEN, so no personal
token is needed. Run by .github/workflows/profile-cards.yml.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from html import escape

USER = os.environ.get("GH_USER", "yeezy3R")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT_DIR", "profile")

BG, TITLE, TEXT, MUTED, BORDER = "#0d1117", "#f2c14e", "#c9d1d9", "#8b949e", "#30363d"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Sans-Serif"
LANG_COLORS = {
    "C#": "#178600", "Kotlin": "#A97BFF", "HTML": "#e34c26", "CSS": "#663399",
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#3572A5",
    "C++": "#f34b7d", "C": "#555555", "Java": "#b07219", "ShaderLab": "#222c37",
    "HLSL": "#aace60", "SCSS": "#c6538c", "PowerShell": "#012456",
}


def api(path):
    url = path if path.startswith("http") else f"https://api.github.com{path}"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-cards",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def collect():
    user = api(f"/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]

    langs = {}
    for r in own:
        if r["name"].lower() == USER.lower():
            continue  # the profile repo itself
        for lang, size in api(r["languages_url"]).items():
            langs[lang] = langs.get(lang, 0) + size

    try:
        q = urllib.parse.quote(f"author:{USER}")
        commits = api(f"/search/commits?q={q}&per_page=1")["total_count"]
    except Exception as e:  # search can be rate-limited; don't fail the card
        print("commit search failed:", e, file=sys.stderr)
        commits = None

    return {
        "repos": len(own),
        "stars": sum(r["stargazers_count"] for r in own),
        "followers": user["followers"],
        "commits": commits,
        "langs": langs,
    }


def stats_svg(d):
    rows = [
        ("Public repositories", d["repos"]),
        ("Commits (public)", d["commits"] if d["commits"] is not None else "-"),
        ("Stars earned", d["stars"]),
        ("Followers", d["followers"]),
        ("Languages used", len(d["langs"])),
    ]
    w, h = 400, 60 + 27 * len(rows)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub stats for {USER}">',
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="6" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="25" y="38" fill="{TITLE}" font-family="{FONT}" font-size="18" font-weight="600">{escape(USER)}\'s GitHub stats</text>',
    ]
    for i, (label, value) in enumerate(rows):
        y = 72 + i * 27
        out.append(f'<circle cx="31" cy="{y-5}" r="4" fill="{TITLE}"/>')
        out.append(f'<text x="45" y="{y}" fill="{TEXT}" font-family="{FONT}" font-size="14">{label}</text>')
        out.append(f'<text x="{w-25}" y="{y}" fill="{TEXT}" font-family="{FONT}" font-size="14" font-weight="700" text-anchor="end">{value}</text>')
    out.append("</svg>")
    return "\n".join(out)


def langs_svg(langs, top=6):
    items = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:top]
    total = sum(v for _, v in items) or 1
    w = 340
    rows = (len(items) + 1) // 2
    h = 95 + 25 * max(rows, 1)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Most used languages">',
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="6" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="25" y="38" fill="{TITLE}" font-family="{FONT}" font-size="18" font-weight="600">Most used languages</text>',
    ]
    if not items:
        out.append(f'<text x="25" y="75" fill="{MUTED}" font-family="{FONT}" font-size="13">No public code yet</text>')
    else:
        out.append(f'<clipPath id="bar"><rect x="25" y="55" width="{w-50}" height="8" rx="4"/></clipPath>')
        out.append('<g clip-path="url(#bar)">')
        x = 25.0
        for lang, size in items:
            seg = (w - 50) * size / total
            out.append(f'<rect x="{x:.2f}" y="55" width="{seg + 0.5:.2f}" height="8" fill="{LANG_COLORS.get(lang, TITLE)}"/>')
            x += seg
        out.append("</g>")
        for i, (lang, size) in enumerate(items):
            col, row = i % 2, i // 2
            x, y = 25 + col * 150, 95 + row * 25
            out.append(f'<circle cx="{x+5}" cy="{y-4}" r="5" fill="{LANG_COLORS.get(lang, TITLE)}"/>')
            out.append(f'<text x="{x+16}" y="{y}" fill="{TEXT}" font-family="{FONT}" font-size="12">{escape(lang)} {100*size/total:.1f}%</text>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    d = collect() if "--demo" not in sys.argv else {
        "repos": 7, "stars": 3, "followers": 5, "commits": 180,
        "langs": {"C#": 900000, "Kotlin": 120000, "HTML": 80000, "CSS": 40000, "JavaScript": 9000, "ShaderLab": 5000},
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(d))
    with open(os.path.join(OUT, "top-langs.svg"), "w", encoding="utf-8") as f:
        f.write(langs_svg(d["langs"]))
    print(json.dumps({k: v for k, v in d.items() if k != "langs"}), sorted(d["langs"], key=d["langs"].get, reverse=True)[:6])


if __name__ == "__main__":
    main()
