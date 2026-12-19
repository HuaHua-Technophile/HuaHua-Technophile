"""Refresh the public upstream star total. Requires Python 3.10+ and gh."""
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

USER = "HuaHua-Technophile"
README = Path(__file__).resolve().parent / "README.md"
START, END = "<!-- stars:start -->", "<!-- stars:end -->"


def api(path):
    for attempt in range(3):
        result = subprocess.run(["gh", "api", path], capture_output=True)
        if result.returncode == 0:
            return json.loads(result.stdout)
        if attempt < 2:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"GitHub request failed: {path}")


def collect(get=api):
    repos = {}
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
                repos.setdefault(repo, set()).add(item["number"])
        if page * 100 >= total:
            break
    if len(seen) != total:
        raise ValueError("Partial or inconsistent search results")
    rows = {}
    for repo, numbers in repos.items():
        meta = get("repos/" + repo)
        if meta["private"] or meta["owner"]["login"].lower() == USER.lower():
            continue
        name = meta["full_name"]
        if name.lower() != repo.lower():
            raise ValueError("Unexpected redirect")
        rows[meta["id"]] = (meta["stargazers_count"], name, sorted(numbers))
    if not rows:
        raise ValueError("No public upstream repositories")
    return sorted(rows.values(), reverse=True)


def render(rows):
    total = sum(row[0] for row in rows)
    lines = [START, f"参与维护的项目的总Star：**{total:,}**", "",
             "<details>", f"<summary>查看 {len(rows)} 个项目和已合并的 PR</summary>", "",
             "只统计我提交过 PR 且已合并的外部公开仓库。每个仓库只算一次，Star 数取自整个项目。", "",
             "| 项目 | Star | 已合并的 PR |", "| --- | ---: | --- |"]
    for count, name, numbers in rows:
        url = "https://github.com/" + name
        links = "、".join(f"[#{n}]({url}/pull/{n})" for n in numbers)
        lines.append(f"| [{name}]({url}) | {count:,} | {links} |")
    return "\n".join(lines + ["", "</details>", END])


if __name__ == "__main__":
    before = README.read_text(encoding="utf-8")
    if before.count(START) != 1 or before.count(END) != 1 or before.index(START) > before.index(END):
        raise ValueError("Missing or ambiguous README markers")
    block = render(collect())
    after = before.split(START)[0] + block + before.split(END)[1]
    if after != before:
        README.write_text(after, encoding="utf-8")
    print(block)
