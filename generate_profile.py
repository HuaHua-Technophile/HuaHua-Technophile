"""Generate the profile graphics with GitHub's public contribution calendar."""
from collections import Counter
from datetime import date
from html import escape
from math import sqrt
from pathlib import Path
import json
import subprocess
import xml.etree.ElementTree as ET

from stars import USER

OUT = Path(__file__).parent / "profile"
OUT.mkdir(exist_ok=True)
QUERY = """
query($login:String!) {
  user(login:$login) {
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar {
        totalContributions weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first:100, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false) {
      totalCount nodes {
        stargazerCount languages(first:100,orderBy:{field:SIZE,direction:DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}"""
CYAN, LILAC, PINK = "#75e8ff", "#bb9aff", "#ff9ad6"
PALETTE = [CYAN, LILAC, PINK, "#89efbe", "#ffcc85", "#a8b7db"]


def text(x, y, label, size=20, color="#f5f6ff", weight=500, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(label))}</text>')


def save(name, width, height, title, body, bg=True):
    base = f'<rect width="{width}" height="{height}" rx="22" fill="url(#bg)"/>' if bg else ''
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<title>{escape(title)}</title>
<defs>
<linearGradient id="bg" x2="1" y2="1"><stop stop-color="#19132d"/><stop offset=".55" stop-color="#0b0e1b"/><stop offset="1" stop-color="#071823"/></linearGradient>
<linearGradient id="shine"><stop stop-color="{CYAN}"/><stop offset=".55" stop-color="{LILAC}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
</defs>
{base}<g font-family="Arial, sans-serif">{''.join(body)}</g></svg>
"""
    ET.fromstring(svg)
    (OUT / (name + ".svg")).write_text(svg, encoding="utf-8")


def calendar(days):
    values = [d["contributionCount"] for d in days]
    run = longest = 0
    for v in values:
        run = run + 1 if v else 0
        longest = max(longest, run)
    body = []
    for i, (label, value) in enumerate([("Active days", sum(v > 0 for v in values)),
                                        ("Current streak", run), ("Longest streak", longest)]):
        x = 170 + 340*i
        body.append(text(x, 65, value, 49, PALETTE[i], 700, "middle"))
        body.append(text(x, 102, label, 22, "#dde1f3", 500, "middle"))
    body.append('<path d="M340 27v79M680 27v79" stroke="#403657"/>')
    save("streak", 1020, 130, "Contribution days and streaks within the last year", body)

    recent = values[-31:]
    peak = max(1, max(recent))
    body = [text(36, 44, "Daily contributions", 26, CYAN, 700),
            text(975, 44, f"{sum(recent):,} in 31 days", 22, "#dee2f8", 500, "end")]
    for i in range(3):
        y = 224 - 72*i
        body.append(f'<path d="M80 {y}H972" stroke="#34314b"/>')
        body.append(text(63, y+6, f"{peak*i/2:g}", 17, "#bac2dc", 500, "end"))
    pts = [(80 + i*29.7, round(224 - v*144/peak, 2)) for i, v in enumerate(recent)]
    path = "M" + " L".join(f"{x:.1f} {y}" for x, y in pts)
    body += [f'<path d="{path} V224 H80Z" fill="url(#shine)" opacity=".12"/>',
             f'<path d="{path}" stroke="url(#shine)" stroke-width="4" stroke-linejoin="round" fill="none"/>']
    for i, (x, y) in enumerate(pts):
        body.append(f'<circle cx="{x:.1f}" cy="{y}" r="4" fill="#ebedff"/>')
        if i % 5 == 0:
            body.append(text(round(x), 258, days[i-31]["date"][5:], 17, "#bac2dc", 500, "middle"))
    save("activity", 1020, 278, "Daily contributions over the last 31 days", body)


def cards(user, c):
    repos = user["repositories"]
    assert len(repos["nodes"]) == repos["totalCount"] > 0
    totals = Counter()
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            totals[edge["node"]["name"]] += edge["size"]
    metrics = [("Public repositories", repos["totalCount"]),
               ("Stars on my projects", sum(r["stargazerCount"] for r in repos["nodes"])),
               ("Followers", user["followers"]["totalCount"]),
               ("Commit contributions", c["totalCommitContributions"]),
               ("Pull requests opened", c["totalPullRequestContributions"]),
               ("Issues opened", c["totalIssueContributions"])]
    body = [text(29, 44, "GitHub overview", 27, CYAN, 700)]
    for i, (label, count) in enumerate(metrics):
        y = 85 + 34*i
        body += [text(30, y, label, 21), text(467, y, f"{count:,}", 22, LILAC, 700, "end")]
    body.append(text(29, 307, "Non-fork repos · Activity over the past year", 17, "#b7bfd9"))
    save("overview", 500, 334, "Public projects and annual activity", body)
    body = [text(29, 44, "Languages by code size", 27, LILAC, 700)]
    top = totals.most_common(5)
    if len(totals) > 5:
        top.append(("Other", sum(totals.values()) - sum(n for _, n in top)))
    left = 30
    for i, (name, n) in enumerate(top):
        share = n / sum(totals.values())
        y = 125 + 34*i
        body += [f'<rect x="{left:.2f}" y="70" width="{440*share:.2f}" height="15" fill="{PALETTE[i]}"/>',
                 f'<circle cx="39" cy="{y-7}" r="6" fill="{PALETTE[i]}"/>',
                 text(59, y, name, 21), text(467, y, f"{share:.1%}", 21, PALETTE[i], 600, "end")]
        left += 440*share
    save("languages", 500, 334, "Language bytes in public non-fork repositories", body)

def graphics(days):
    maximum = max(1, max(d["contributionCount"] for d in days))
    offset = (date.fromisoformat(days[0]["date"]).weekday()+1) % 7
    cells = {divmod(i+offset, 7): d["contributionCount"] for i, d in enumerate(days)}
    width = max(x for x, _ in cells)+1
    body = [text(35, 45, "Contribution skyline", 26, CYAN, 700),
            text(985, 45, f'{sum(cells.values()):,} contributions', 24, LILAC, 700, "end"),
            text(35, 77, days[0]["date"] + "   —   " + days[-1]["date"], 18, "#b7bfd9")]
    for (x, y), n in cells.items():
        h = round(110 * sqrt(n / maximum)) + 2
        color = PALETTE[min(4, int(5*sqrt(n/maximum)))] if n else "#2a3049"
        px, py = 144 + 16*(x-y), 163 + 3*(x+y)
        body.append(f'<g transform="translate({px} {py})" fill="{color}"><title>{n}</title>'
                    f'<path d="M-7 0l7 3v-{h}l-7-3Z" opacity=".5"/>'
                    f'<path d="M7 0l-7 3v-{h}l7-3Z" opacity=".8"/>'
                    f'<path d="M-7 -{h}l7 3 7-3-7-3Z"/></g>')
    save("skyline", 1020, 365, "One column per day, scaled by square root of contributions", body)
    # Follow adjacent days in a continuous zigzag. Fade each square as the head passes.
    route = [(x, y) for x in range(width) for y in (range(7) if x%2 == 0 else range(6,-1,-1))]
    path = "M" + " L".join(f"{x*18} {y*18}" for x, y in route)
    for theme, empty, palette in [
        ("dark", "#202632", ["#394272", "#7557c9", "#bc91ff", "#72eeff"]),
        ("light", "#e5eaf2", ["#c7c2ff", "#977eea", "#6853c9", "#00889e"])]:
        body = ['<style>@media (prefers-reduced-motion:reduce){.snake{display:none}.tile{opacity:1!important}}</style>']
        for i, pos in enumerate(route):
            if pos not in cells:
                continue
            x, y = pos
            n = cells[pos]
            fill = palette[min(3, int(4*sqrt(n/maximum)))] if n else empty
            fade = ""
            if n:
                t = .04+.88*i/(len(route)-1)
                fade = (f'<animate attributeName="opacity" dur="28s" repeatCount="indefinite" '
                        f'values="1;1;.12;.12;1" keyTimes="0;{t:.5f};{t+.003:.5f};.96;1"/>')
            body.append(f'<rect class="tile" x="{x*18+3}" y="{y*18+3}" width="14" height="14" rx="4" fill="{fill}">{fade}</rect>')
        for i in reversed(range(8)):
            color = ("#ff78bc" if theme == "dark" else "#ba1667") if not i else palette[3-i//2]
            body.append(f'<circle class="snake" cx="10" cy="10" r="{7-.47*i}" fill="{color}">'
                        f'<animateMotion path="{path}" dur="28s" begin="{.066*i}s" calcMode="linear" '
                        'keyPoints="0;0;1;1" keyTimes="0;.04;.92;1" repeatCount="indefinite"/></circle>')
        save("snake-"+theme, width*18+2, 128, "Contribution snake", body, False)


if __name__ == "__main__":
    result = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query="+QUERY, "-f", "login="+USER]))
    user = result["data"]["user"]
    c = user["contributionsCollection"]
    cal = c["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    assert len(days) >= 365 and sum(d["contributionCount"] for d in days) == cal["totalContributions"]
    cards(user, c)
    calendar(days)
    graphics(days)
