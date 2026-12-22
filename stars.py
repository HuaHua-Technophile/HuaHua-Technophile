"""Refresh the public upstream star total. Requires Python 3.10+ and gh."""
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import quote, urlencode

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


def personal_total(get=api):
    # Count public non-fork repositories owned by this account only.
    result = {}
    for page in range(1, 101):
        items = get(f"users/{USER}/repos?type=owner&sort=full_name&per_page=100&page={page}")
        for repo in items:
            if not repo["private"] and not repo["fork"] and repo["owner"]["login"].lower() == USER.lower():
                result[repo["id"]] = repo["stargazers_count"]
        if len(items) < 100:
            if not result:
                raise ValueError("Empty repository list")
            return sum(result.values())
    raise ValueError("Repository pagination incomplete")


def update(document, rows, own, english=False):
    start, end = "<!-- stars:start -->", "<!-- stars:end -->"
    if document.count(start) != 1 or document.count(end) != 1 or document.index(start) > document.index(end):
        raise ValueError("Expected exactly one star summary")
    total = sum(count for count, _ in rows)

    combined = own + total
    short = f"{combined / 1000:.1f}K" if combined >= 1000 else str(combined)
    label = "Open source" if english else "开源共建贡献"
    url = f"https://img.shields.io/badge/{quote(label)}-{quote('★ ' + short)}-7250bd?style=flat-square"
    title = (f"{combined:,} stars across my projects and projects I contributed to"
             if english else f"个人作品与外部项目合计 {combined:,} 个Star")
    badge = f'<img alt="{label} {combined:,} Stars" title="{title}" src="{url}">'
    document = document.split(start)[0] + start + badge + end + document.split(end)[1]
    left, right = "<!-- totals:start -->", "<!-- totals:end -->"
    if document.count(left) != 1 or document.count(right) != 1 or document.index(left) > document.index(right):
        raise ValueError("Expected exactly one numeric star summary")
    summary = f"个人作品 **{own:,}** 个Star · 开源贡献版图 **{total:,}** 个Star"
    if english:
        summary = f"My projects **{own:,}** stars · Projects I’ve contributed to **{total:,}** stars"
    return document.split(left)[0] + left + summary + right + document.split(right)[1]


if __name__ == "__main__":
    rows = collect()
    own = personal_total()
    for path in (README, README.with_name("README_CN.md")):
        original = path.read_bytes().decode("utf-8")
        updated = update(original, rows, own, english=path == README)
        if updated != original:
            path.write_bytes(updated.encode("utf-8"))
    print(f"{len(rows)} repositories, {sum(n for n, _ in rows):,} stars")
