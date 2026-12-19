"""Refresh the public upstream star chart. Requires Python 3.10+ and gh."""
import xml.etree.ElementTree as ET
from html import escape
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

USER = "HuaHua-Technophile"
README = Path(__file__).resolve().parent / "README.md"



def api(path):
    for attempt in range(3):
        result = subprocess.run(["gh", "api", path], capture_output=True)
        if result.returncode == 0:
            return json.loads(result.stdout)
        if attempt < 2:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"GitHub request failed: {path}")


def collect(get=api):
    repos = set()
    seen = set()
    for page in range(1, 11):
        query = urlencode(dict(q=f"author:{USER} is:pr is:merged is:public -user:{USER}",
                               per_page=100, page=page, sort="created", order="asc"))
        data = get("search/issues?" + query)
        total = data["total_count"]
        if data["incomplete_results"] or not 0 < total <= 1000:
            raise ValueError("Search incomplete, empty or above GitHub search limit")
        for item in data["items"]:
            repo = item["repository_url"].removeprefix("https://api.github.com/repos/")
            if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo):
                raise ValueError("Unexpected repository name")
            if item["user"]["login"].lower() != USER.lower() or not item["pull_request"]["merged_at"]:
                raise ValueError("Unexpected pull request")
            seen.add(item["id"])
            if repo.split("/")[0].lower() != USER.lower():
                repos.add(repo)
        if page * 100 >= total:
            break
    if len(seen) != total:
        raise ValueError("Partial or inconsistent search results")
    rows = {}
    for repo in sorted(repos):
        meta = get("repos/" + repo)
        if meta["private"] or meta["owner"]["login"].lower() == USER.lower():
            continue
        name = meta["full_name"]
        if name.lower() != repo.lower():
            raise ValueError("Unexpected redirect")
        rows[meta["id"]] = (meta["stargazers_count"], name)
    if not rows:
        raise ValueError("No public upstream repositories")
    return sorted(rows.values(), reverse=True)



CHART = README.with_name("stars.svg")
COLORS = ["#68e4ff", "#bb90ff", "#ff96cf", "#91f2bb", "#ffd779", "#ff9760"]


def history(rows):
    names = ",".join(name for _, name in rows)
    url = "https://api.star-history.com/svg?repos=" + names + "&type=Date&theme=dark"
    data = subprocess.check_output(["curl", "-fsSL", "--max-time", "35", "--retry", "2", url])
    if len(data) > 2_000_000 or b"<!DOCTYPE" in data:
        raise ValueError("Invalid history response")
    root = ET.fromstring(data)
    lines = root.findall(".//{*}path[@class='xkcd-chart-xyline']")
    labels = [t.text.lower() for t in root.findall(".//{*}text") if t.text and "/" in t.text]
    paths = dict(zip(labels, (p.attrib["d"] for p in lines), strict=True))
    if set(paths) != set(names.lower().split(",")) or not all(
            re.fullmatch(r"M[0-9., +\-A-Za-z]+", d) for d in paths.values()):
        raise ValueError("Missing or invalid history curves")
    ticks = {}
    for axis in ("xaxis", "yaxis"):
        ticks[axis] = []
        for t in root.findall(f".//{{*}}g[@class='{axis}']//{{*}}text"):
            x, y = map(float, t.attrib["transform"][10:-1].replace(",", " ").split())
            ticks[axis].append((x, y, escape(t.text.strip() or "0")))
        if not ticks[axis]:
            raise ValueError("Missing axis")
    return paths, ticks


def render(rows, paths, ticks):
    total = sum(r[0] for r in rows)
    height = max(398, 218 + len(rows)*44)
    h = height - 125
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 {height}" width="1080" height="{height}">
<title>Combined GitHub stars · {total:,} · Star History</title>
<defs>
  <radialGradient id="night" cx="0%" cy="0%" r="95%">
    <stop stop-color="#211733"/><stop offset=".62" stop-color="#090a12"/><stop offset="1" stop-color="#050609"/>
  </radialGradient>
  <linearGradient id="ice"><stop stop-color="#85edff"/><stop offset="1" stop-color="#c4a2ff"/></linearGradient>
</defs>
<rect width="1080" height="{height}" rx="25" fill="url(#night)"/>
<g font-family="Arial, sans-serif" fill="#f7f7ff">
<path fill="url(#ice)" d="M51 31l4.9 10 11 1.6-8 7.8 1.9 11L51 56l-9.8 5.4 1.9-11-8-7.8 11-1.6Z"/>
<text x="80" y="54" font-size="20" font-weight="bold">TOTAL STARS</text>
<text x="35" y="136" font-size="78" font-weight="bold" letter-spacing="-3">{total:,}</text>
<path d="M38 164H325" stroke="#383548"/>
<text x="408" y="51" font-size="18" letter-spacing="3" font-weight="bold">STAR HISTORY</text>
<text x="1035" y="51" font-size="15" text-anchor="end" fill="#a5a4bc">star-history.com</text>''']
    for i, (_, y, label) in enumerate(ticks["yaxis"]):
        if i % 2 and len(ticks["yaxis"]) > 5:
            continue
        yy = 82 + h*y/423.333
        svg.append(f'<path d="M409 {yy:.2f}H1035" stroke="#2b2c3e"/>'
                   f'<text x="397" y="{yy+6:.2f}" fill="#b2b2c7" text-anchor="end" font-size="17">{label}</text>')
    for x, _, label in ticks["xaxis"]:
        svg.append(f'<text x="{409+x*626/700:.2f}" y="{height-15}" fill="#b2b2c7" text-anchor="middle" font-size="17">{label}</text>')
    for i, (count, name) in enumerate(rows):
        y = 207 + i*44
        color = COLORS[i % len(COLORS)]
        svg.append(f'<circle cx="47" cy="{y-7}" r="7" fill="{color}"/>'
                   f'<text x="68" y="{y}" font-size="22" fill="{color}">{escape(name.split("/")[1])}</text>'
                   f'<text x="325" y="{y}" font-size="22" text-anchor="end">{count:,}</text>'
                   f'<path transform="translate(409 82) scale({626/700:.6f} {h/423.333:.6f})" '
                   f'd="{paths[name.lower()]}" stroke="{color}" stroke-width="4" stroke-linecap="round" fill="none"/>')
    return "\n".join(svg + ["</g></svg>\n"])


if __name__ == "__main__":
    rows = collect()
    result = render(rows, *history(rows))
    ET.fromstring(result)
    CHART.write_text(result, encoding="utf-8")
    print(f"Updated {len(rows)} projects, {sum(r[0] for r in rows):,} stars")
