"""Generate the profile graphics with GitHub's public contribution calendar."""
from collections import Counter
from datetime import date
from html import escape
from math import ceil, cos, log10, sin, sqrt, tau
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
    contributionsCollection {
      totalCommitContributions totalIssueContributions totalPullRequestContributions
      totalPullRequestReviewContributions totalRepositoryContributions
      contributionCalendar {
        totalContributions weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first:100, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false) {
      totalCount nodes {
        languages(first:100,orderBy:{field:SIZE,direction:DESC}) {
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
    return svg


def cards(user):
    repos = user["repositories"]
    assert len(repos["nodes"]) == repos["totalCount"] > 0
    totals = Counter()
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            totals[edge["node"]["name"]] += edge["size"]
    body = [text(27, 44, "编程语言占比", 27, LILAC, 700),
            text(473, 43, "按代码字节数", 18, "#c2bed9", 500, "end")]
    top = totals.most_common(5)
    total = sum(totals.values())
    if len(totals) > 5:
        top.append(("其他", total - sum(n for _, n in top)))
    cx, cy, radius = 123, 192, 84
    body.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#27243e" stroke-width="28"/>')
    angle = -tau/4
    for i, (name, n) in enumerate(top):
        share = n / total if total else 0
        span = tau * share
        gap = min(.018, span * .08)
        a, b = angle + gap, angle + span - gap
        if share:
            body.append(f'<path d="M{cx+radius*cos(a):.3f} {cy+radius*sin(a):.3f} '
                        f'A84 84 0 {int(b-a>tau/2)} 1 {cx+radius*cos(b):.3f} {cy+radius*sin(b):.3f}" '
                        f'stroke="{PALETTE[i]}" fill="none" stroke-width="28"/>')
        y = 98 + 39*i
        body += [f'<circle cx="250" cy="{y-7}" r="6" fill="{PALETTE[i]}"/>',
                 text(266, y, name, 20), text(473, y, f"{share:.1%}", 20, PALETTE[i], 600, "end")]
        angle += span
    body += [text(cx, 192, len(totals), 39, "#f7f6ff", 700, "middle"),
             text(cx, 220, "种语言", 18, "#c2bed9", 500, "middle")]
    return save("languages", 500, 334, "公开非 Fork 仓库的代码语言占比", body)


def radar(c):
    values = [c["totalCommitContributions"], c["totalIssueContributions"],
              c["totalPullRequestContributions"], c["totalPullRequestReviewContributions"],
              c["totalRepositoryContributions"]]
    labels = ["提交", "议题", "发起 PR", "审查 PR", "新建仓库"]
    body = [text(27, 44, "贡献雷达", 27, CYAN, 700),
            text(473, 43, "近一年 · 对数刻度", 18, "#c2bed9", 500, "end")]

    def point(i, r):
        a = tau*i/5 - tau/4
        return f"{250 + 104*r*cos(a):.2f},{193 + 104*r*sin(a):.2f}"

    levels = max(4, ceil(log10(max(values + [1]))) + 1)
    for j in range(1, levels+1):
        polygon = " ".join(point(i, j/levels) for i in range(5))
        body.append(f'<polygon points="{polygon}" stroke="#514875" fill="none" stroke-width="1.2"/>')
    for i in range(5):
        body.append(f'<path d="M250 193L{point(i, 1)}" stroke="#514875"/>')
    points = [point(i, (log10(n)+1)/levels if n else 0) for i, n in enumerate(values)]
    body.append(f'<polygon points="{" ".join(points)}" fill="url(#shine)" fill-opacity=".32" '
                'stroke="url(#shine)" stroke-linejoin="round" stroke-width="3"/>')
    positions = [(250, 78, "middle"), (367, 156, "start"), (324, 305, "start"),
                 (176, 305, "end"), (133, 156, "end")]
    for i, (x, y, align) in enumerate(positions):
        px, py = points[i].split(",")
        body += [f'<circle cx="{px}" cy="{py}" r="5" fill="{CYAN}" stroke="#19132d" stroke-width="1.5"/>',
                 text(x, y, f"{labels[i]} {values[i]:,}", 19, "#f2eeff", 600, align)]
    return save("radar", 500, 334, "过去一年五类贡献次数，中心为零，首圈为一次，逐圈扩大十倍", body)

def pair_charts(languages, radar_svg):
    """Keep both cards together even when GitHub wraps inline images."""
    panels = []
    for x, name, svg in ((0, "languages", languages), (520, "radar", radar_svg)):
        root = ET.fromstring(svg)
        if root.get("viewBox") != "0 0 500 334":
            raise ValueError("Unexpected panel dimensions")
        for key in ("bg", "shine"):
            svg = svg.replace(f'id="{key}"', f'id="{name}-{key}"')
            svg = svg.replace(f'url(#{key})', f'url(#{name}-{key})')
        panels.append(svg.replace("<svg ", f'<svg x="{x}" y="0" ', 1))
    save("languages-radar", 1020, 334, "编程语言占比与贡献雷达", panels, bg=False)


def draw_orbits(days, cells, width, maximum):
    cyan, violet, ice = "#6cf6ff", "#e488ff", "#e7f5ff"
    body = ['<defs><linearGradient id="night" x2="1" y2="1">'
            '<stop stop-color="#221539"/><stop offset="1" stop-color="#040312"/></linearGradient>'
            '<radialGradient id="halo"><stop stop-color="#e488ff" stop-opacity=".2"/>'
            '<stop offset="1" stop-color="#e488ff" stop-opacity="0"/></radialGradient>'
            '<filter id="blur" x="-150%" y="-200%" width="400%" height="500%">'
            '<feGaussianBlur stdDeviation="6"/></filter></defs>'
            '<rect width="1020" height="365" rx="22" fill="url(#night)"/>'
            '<ellipse cx="840" cy="213" rx="210" ry="115" fill="url(#halo)"/>']
    for i in range(1, 140):
        body.append(f'<circle cx="{i*133.749%1000+9:.2f}" cy="{90+i*i*3.921%204:.2f}" '
                    f'r="{1 if i%4 == 0 else .65}" fill="{ice}" opacity="{.16+i%5*.1:.2f}"/>')
    body.append('<style>@media (prefers-reduced-motion:no-preference){'
                '@keyframes rise{from{transform:scaleY(.02)}to{transform:scaleY(1)}}'
                '.tower{animation:rise .95s cubic-bezier(.18,.78,.2,1) backwards;'
                'animation-delay:var(--delay);transform-origin:0 0}}</style>')
    points = []
    for weekday in range(7):
        rx, ry = 218+37*weekday, 52+9*weekday
        body.append(f'<ellipse cx="517" cy="217" rx="{rx}" ry="{ry}" '
                    f'fill="none" stroke="{violet}" opacity=".24"/>')
        for week in range(width):
            if (week, weekday) not in cells:
                continue
            angle = tau*week/width - .9
            x, y = 517 + rx*cos(angle), 217 + ry*sin(angle)
            points.append((y, x, cells[week, weekday], week))
    for y, x, n, week in sorted(points):
        h = min(7 + 108*sqrt(n/maximum), y-15) if n else 0
        if x < 300 or x > 794:
            h = min(h, y-92)
        if abs(x-517) < 89 and y > 217:
            h = min(h, y-256)
        color = ice if n > 20 else violet if n > 5 else cyan if n else "#463560"
        body.append(f'<g transform="translate({x:.2f} {y:.2f})" fill="{color}"><title>{n}</title>')
        if n:
            body.append(f'<g class="tower" style="--delay:{week/width*1.2:.3f}s">'
                        f'<ellipse cy="{-h:.2f}" rx="8" ry="5" opacity=".55" filter="url(#blur)"/>'
                        f'<path d="M0 3l-6-3v-{h:.2f}l6 3Z" opacity=".48"/>'
                        f'<path d="M0 3l6-3v-{h:.2f}l-6 3Z" opacity=".78"/>')
        body.append(f'<path d="M0 {-h-3:.2f}l6 3-6 3-6-3Z"/>')
        body.append('</g></g>' if n else '</g>')
    body += [text(517, 218, f"{sum(cells.values()):,}", 46, ice, 700, "middle"),
             text(517, 245, "次贡献", 19, cyan, 500, "middle"),
             text(35, 45, "年度贡献天际线", 27, cyan, 700),
             text(35, 76, (days[0]["date"] + "  —  " + days[-1]["date"]).replace("-", "."), 18, "#b7bfd9"),
             text(982, 45, "HUAHUA", 25, violet, 700, "end")]
    save("skyline", 1020, 365, "星环轨道 · 从内到外依次为周日至周六，每个点代表一天", body, False)


def graphics(days):
    maximum = max(1, max(d["contributionCount"] for d in days))
    offset = (date.fromisoformat(days[0]["date"]).weekday()+1) % 7
    cells = {divmod(i+offset, 7): d["contributionCount"] for i, d in enumerate(days)}
    width = max(x for x, _ in cells)+1
    draw_orbits(days, cells, width, maximum)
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
        save("snake-"+theme, width*18+2, 128, "贡献日历贪吃蛇", body, False)


if __name__ == "__main__":
    result = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query="+QUERY, "-f", "login="+USER]))
    user = result["data"]["user"]
    c = user["contributionsCollection"]
    cal = c["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    assert len(days) >= 365 and sum(d["contributionCount"] for d in days) == cal["totalContributions"]
    pair_charts(cards(user), radar(c))
    graphics(days)
