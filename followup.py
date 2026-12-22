"""Render lowlighter/metrics Follow-up data, with a public GraphQL fallback."""
import json
import os
import subprocess
import sys

from generate_profile import CYAN, LILAC, PINK, USER, save, text


def extract(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("user"), dict) and {"pr", "issues"} <= obj["user"].keys():
            pr, issues = obj["user"]["pr"], obj["user"]["issues"]
            return [pr["merged"], pr["closed"], pr["open"] + pr["drafts"],
                    issues["closed"], issues["open"]]
        for value in obj.values():
            if (counts := extract(value)) is not None:
                return counts
    return None


def public_counts():
    filters = ["is:pr is:merged", "is:pr is:closed is:unmerged", "is:pr is:open",
               "is:issue is:closed", "is:issue is:open"]
    fields = [f'v{i}:search(query:"author:{USER} is:public {q}",type:ISSUE){{issueCount}}'
              for i, q in enumerate(filters)]
    response = json.loads(subprocess.check_output(
        ["gh", "api", "graphql", "-f", "query={" + " ".join(fields) + "}"]))
    return [response["data"][f"v{i}"]["issueCount"] for i in range(len(filters))]


def validate(values):
    if not isinstance(values, list) or len(values) != 5 or any(type(v) is not int or v < 0 for v in values):
        raise ValueError("Invalid follow-up counts")
    if not sum(values):
        raise ValueError("Empty response")
    return values


def render(counts):
    body = [text(35, 48, "Metrics · 开源协作", 29, CYAN, 700),
            text(983, 46, "我在公开仓库发起的全部 PR 和议题", 20, "#c4c9df", 500, "end")]
    for i, (heading, labels, numbers) in enumerate([
        ("PR 合并率", ["已合并", "关闭未合并", "进行中"], counts[:3]),
        ("议题关闭率", ["已关闭", "未关闭"], counts[3:]),
    ]):
        total = sum(numbers)
        x = 36 + 504*i
        rate = f"{numbers[0]/total:.1%}" if total else "—"
        body += [text(x, 112, heading, 24), text(x+440, 114, rate, 43, [CYAN,LILAC][i], 700, "end"),
                 f'<rect x="{x}" y="139" width="440" height="12" rx="6" fill="#30334b"/>']
        left = x
        for j, (label, value) in enumerate(zip(labels, numbers)):
            color = ([CYAN, PINK, LILAC], [LILAC, PINK])[i][j]
            width = 440 * value / (total or 1)
            if width:
                body.append(f'<rect x="{left:.2f}" y="139" width="{width:.2f}" height="12" fill="{color}"/>')
            left += width
            dx = ([0, 135, 333], [0, 330])[i][j]
            body.append(text(x+dx, 193, f"{label} {value:,}", 20, color, 600))
    save("metrics", 1020, 224, "公开仓库的 PR 合并率和议题关闭率", body)


if __name__ == "__main__":
    if "--extract" in sys.argv:
        print("counts=" + json.dumps(validate(extract(json.load(sys.stdin)))))
    else:
        data = os.environ.get("FOLLOWUP_COUNTS")
        counts = validate(public_counts())
        if data and validate(json.loads(data)) != counts:
            print("::warning::Metrics counts differ from public search. Using explicit public filters.")
            data = None
        print("Metrics Follow-up" if data else "GitHub public search", counts)
        render(counts)
