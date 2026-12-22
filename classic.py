"""Localize the pinned Metrics Classic SVG. The action token limits its repo list."""
from datetime import datetime
import json
import re
import subprocess
import sys
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

from stars import USER

QUERY = """query($login:String!) {
  user(login:$login) {
    repositories(first:100, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false) {
      totalCount nodes {
        diskUsage forkCount stargazerCount releases { totalCount }
        watchers { totalCount } licenseInfo { spdxId }
      }
    }
  }
}"""


def render(svg, repos):
    rows = repos["nodes"]
    if not rows or len(rows) != repos["totalCount"]:
        raise ValueError("Incomplete public repository list")
    licenses = [r["licenseInfo"]["spdxId"] for r in rows if r["licenseInfo"]]
    mit = sum(v == "MIT" for v in licenses)
    labels = [
        (r"Joined GitHub (\d+) years? ago", r"加入 GitHub 已有 \1 年"),
        (r"Followed by (\d+) users?", r"\1 位关注者"),
        (r"Contributed to (\d+) repositor(?:y|ies)", r"参与贡献 \1 个仓库"),
        ("Activity", "个人活动"),
        (r"(\d+) Commits?", r"\1 次提交"),
        (r"(\d+) Pull requests? reviewed", r"审查了 \1 个 PR"),
        (r"(\d+) Pull requests? opened", r"发起了 \1 个 PR"),
        (r"(\d+) Issues? opened", r"提出了 \1 个议题"),
        (r"(\d+) issue comments?", r"发表了 \1 条议题评论"),
        (r"\d+ Repositor(?:y|ies)", f"{len(rows)} 个公开仓库"),
        (r"(?:No license preference|Prefers .*)", f"{mit} 个仓库采用 MIT 协议"),
        (r"\d+ Releases?", f"发布了 {sum(r['releases']['totalCount'] for r in rows)} 个版本"),
        (r"(\d+) Packages?", r"\1 个软件包"),
        (r"[\d.]+ *[KMGT]?B used", f"仓库占用 {sum(r['diskUsage'] for r in rows)/1024:.1f} MiB"),
        (r"(\d+) Sponsors?", r"\1 位赞助者"),
        (r"\d+ Stargazers?", f"获得 {sum(r['stargazerCount'] for r in rows)} 个星标"),
        (r"\d+ Forkers?", f"被 Fork {sum(r['forkCount'] for r in rows)} 次"),
        (r"\d+ Watchers?", f"仓库订阅数 {sum(r['watchers']['totalCount'] for r in rows)}"),
        ("These metrics do not include all private contributions", "仓库统计不含 Fork，贡献数据未涵盖全部私有活动"),
        (r"Last updated (.+?) \(timezone Asia/Shanghai\) with (.*)", r"北京时间 \1 更新 · \2"),
    ]

    def translate(match):
        original = match[0].strip()
        if original.startswith("Last updated ") and " (timezone Asia/Shanghai) with " in original:
            stamp, version = original[13:].split(" (timezone Asia/Shanghai) with ")
            dt = datetime.strptime(stamp, "%d %b %Y, %H:%M:%S")
            return f"北京时间 {dt:%Y-%m-%d %H:%M} 更新 · {escape(version)}"
        for pattern, replacement in labels:
            hit = re.fullmatch(pattern, original)
            if hit:
                return match[0].replace(original, escape(hit.expand(replacement)))
        return match[0]

    svg = re.sub(r"(?<=>)[^<>]+(?=<)", translate, svg)
    if not all(key in svg for key in ("个人活动", "个公开仓库", "个版本", "获得 ", "MiB")):
        raise ValueError("Unexpected Metrics layout")
    if re.search(r"<script|<iframe|\son\w+=|(?:href|src)=[\"']https?:", svg, re.I):
        raise ValueError("Unexpected active content")
    # The profile already shows the name and avatar above this card.
    svg, removed = re.subn(r'[ \t]*<h1 class="field">.*?</h1>\n?', '', svg, count=1, flags=re.S)
    if not removed:
        raise ValueError("Unexpected Metrics header")
    # Retain just the activity and owned-repository columns, including their icons.
    start = svg.index('<section class="largeable largeable-inline-flex">')
    end = svg.index('<footer>', start)
    headings = re.split(r'(<h2 class="field">.*?</h2>)', svg[start:end], flags=re.S)
    columns = []
    for title, content in zip(headings[1::2], headings[2::2]):
        if "个人活动" not in title and "个公开仓库" not in title:
            continue
        fields = re.findall(r'<div class="field">.*?</div>', content, re.S)
        if not fields:
            raise ValueError("Missing Metrics fields")
        columns.append("<section>" + title + "".join(fields) + "</section>")
    if len(columns) != 2:
        raise ValueError("Expected activity and repositories")
    svg = (svg[:start] + '<section class="largeable largeable-inline-flex"><div class="row">'
           + "".join(columns) + "</div></section>\n" + svg[end:])
    svg = re.sub(r'(<svg [^>]*?height=")\d+"', r'\g<1>310"', svg, count=1)
    ET.fromstring(svg)
    return svg


if __name__ == "__main__":
    data = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query="+QUERY, "-f", "login="+USER]))
    result = render(Path(sys.argv[1]).read_text(encoding="utf-8"), data["data"]["user"]["repositories"])
    Path("profile/overview.svg").write_text(result, encoding="utf-8")
