"""Keep both profile pages on the same snapshot without changing SVG geometry."""
import re
from pathlib import Path
from xml.etree import ElementTree

SOURCE = Path(__file__).with_name("profile")
LABELS = {
    "你好，我是花花！": "Hey, I’m Huahua!",
    "贡献日历贪吃蛇": "Contribution calendar snake",
    "GitHub 个人活动": "GitHub activity",
    "个人活动 · Metrics": "Activity · Metrics",
    "提交次数": "Commits",
    "审查的 PR": "PRs reviewed",
    "发起的 PR": "PRs opened",
    "发起的议题": "Issues opened",
    "议题评论": "Issue comments",
    "编程语言占比与贡献雷达": "Languages and contributions",
    "公开非 Fork 仓库的代码语言占比": "Languages in public non-fork repositories",
    "编程语言占比": "Languages",
    "按代码字节数": "By code size",
    "其他": "Other",
    "种语言": "languages",
    "过去一年五类贡献次数，中心为零，首圈为一次，逐圈扩大十倍":
        "Contributions this past year. The center is zero, the first ring is one, and each ring is ten times the previous one.",
    "贡献雷达": "Contributions",
    "近一年 · 对数刻度": "Past year · Log scale",
    "公开非 Fork 仓库统计": "Public non-fork repositories",
    "公开仓库": "Public repos",
    "采用 MIT 协议": "MIT licensed",
    "发布版本": "Releases",
    "软件包": "Packages",
    "仓库占用": "Storage",
    "公开仓库的 PR 合并率和议题关闭率": "PR merge and issue closure rates",
    "Metrics · 开源协作": "Open source · Metrics",
    "我在公开仓库发起的全部 PR 和议题": "All my PRs and issues in public repositories",
    "PR 合并率": "PR merge rate",
    "议题关闭率": "Issue closure rate",
    "星环轨道 · 从内到外依次为周日至周六，每个点代表一天":
        "One dot per day. Rings run from Sunday to Saturday, inside out.",
    "次贡献": "contributions",
    "年度贡献天际线": "Contribution orbits",
}
COUNTS = {
    "提交": "Commits", "议题": "Issues", "发起 PR": "PRs", "审查 PR": "Reviews",
    "新建仓库": "Repos", "已合并": "Merged", "关闭未合并": "Not merged",
    "进行中": "Open", "已关闭": "Closed", "未关闭": "Open",
}


def translate(match):
    value = match[0]
    if value in LABELS:
        return LABELS[value]
    age = re.fullmatch(r"加入 GitHub 已有 (\d+) 年", value)
    if age:
        return f"On GitHub for {age[1]} {'year' if age[1] == '1' else 'years'}"
    key, _, number = value.rpartition(" ")
    if key in COUNTS and re.fullmatch(r"[\d,]+", number):
        return f"{COUNTS[key]} {number}"
    return value


if __name__ == "__main__":
    destination = SOURCE / "en"
    destination.mkdir(exist_ok=True)
    for path in SOURCE.glob("*.svg"):
        svg = re.sub(r"(?<=>)[^<>]+(?=<)", translate, path.read_text(encoding="utf-8"))
        if re.search(r"[\u3400-\u9fff]", svg):
            raise ValueError(f"Missing translation in {path.name}")
        ElementTree.fromstring(svg)
        (destination / path.name).write_text(svg, encoding="utf-8")
