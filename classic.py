"""Use only the selected public Metrics fields in our own SVG theme."""
import json
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from generate_profile import CYAN, LILAC, PINK, save, text
from stars import USER

QUERY = """query($login:String!) {
  user(login:$login) {
    repositories(first:100, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false) {
      totalCount nodes {
        diskUsage releases { totalCount } licenseInfo { spdxId }
      }
    }
  }
}"""


def render(svg, repos):
    rows = repos["nodes"]
    if not rows or len(rows) != repos["totalCount"]:
        raise ValueError("Incomplete public repository list")
    # Preserve the original Metrics definitions without copying its layout.
    fields = [part.strip() for part in ET.fromstring(svg).itertext() if part.strip()]

    def number(pattern):
        hits = [m for field in fields if (m := re.fullmatch(pattern, field))]
        if len(hits) != 1:
            raise ValueError(f"Unexpected Metrics field: {pattern}")
        return int(hits[0][1].replace(",", ""))

    years = number(r"Joined GitHub (\d+) years? ago")
    activity = [
        ("提交次数", number(r"([\d,]+) Commits?")),
        ("审查的 PR", number(r"([\d,]+) Pull requests? reviewed")),
        ("发起的 PR", number(r"([\d,]+) Pull requests? opened")),
        ("发起的议题", number(r"([\d,]+) Issues? opened")),
        ("议题评论", number(r"([\d,]+) issue comments?")),
    ]
    body = [text(33, 42, "个人活动 · Metrics", 25, CYAN, 700),
            text(987, 42, f"加入 GitHub 已有 {years} 年", 20, "#d4c6ff", 500, "end")]
    for i, (label, count) in enumerate(activity):
        x = 102 + i*204
        body += [text(x, 102, f"{count:,}", 38, [CYAN,LILAC,PINK,LILAC,CYAN][i], 700, "middle"),
                 text(x, 140, label, 21, "#dde1f3", 500, "middle")]
        if i:
            body.append(f'<path d="M{x-102} 68v75" stroke="#403657"/>')
    save("overview", 1020, 166, "GitHub 个人活动", body)

    stats = [
        ("公开仓库", len(rows)),
        ("采用 MIT 协议", sum((r["licenseInfo"] or {}).get("spdxId") == "MIT" for r in rows)),
        ("发布版本", sum(r["releases"]["totalCount"] for r in rows)),
        ("软件包", number(r"([\d,]+) Packages?")),
        ("仓库占用", f'{sum(r["diskUsage"] for r in rows)/1024:,.1f} MiB'),
    ]
    body = []
    for i, (label, value) in enumerate(stats):
        x = 102 + 204*i
        color = [CYAN, LILAC, PINK, LILAC, CYAN][i]
        body += [text(x, 60, value, 34 if i == 4 else 42, color, 700, "middle"),
                 text(x, 104, label, 21, "#dde1f3", 500, "middle")]
        if i:
            body.append(f'<path d="M{x-102} 28v78" stroke="#403657"/>')
    save("repositories", 1020, 134, "公开非 Fork 仓库统计", body)


if __name__ == "__main__":
    data = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query="+QUERY, "-f", "login="+USER]))
    render(Path(sys.argv[1]).read_text(encoding="utf-8"), data["data"]["user"]["repositories"])
