"""Publish the same RSS items in both languages."""
import json
import re
import subprocess
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree

SITE = "https://hua31.com/"
ENGLISH_TITLES = {
    "模型被路由到别处了吗？我用定时任务配合 Dubias 每小时测一次":
        "Is my model being rerouted? How I check every hour with Dubias",
}
README = Path(__file__).with_name("README.md")
START, END = "<!-- blog:start -->", "<!-- blog:end -->"
LOCAL = timezone(timedelta(hours=8))


def fetch(path):
    return subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--compressed",
        "--max-time", "20", "--max-filesize", "2000000", "--retry", "2",
        "--retry-all-errors", SITE + path
    ]).decode("utf-8")


def latest(get=fetch):
    xml = get("rss.xml")
    if "<!DOCTYPE" in xml:
        raise ValueError("Unexpected RSS document type")
    feed = ElementTree.fromstring(xml)
    items = []
    for node in feed.findall("./channel/item"):
        url = node.findtext("link", "").strip()
        title = node.findtext("title", "").strip()
        if not re.fullmatch(r"https://hua31\.com/posts/[a-z0-9-]+", url) or not title:
            continue
        stamp = parsedate_to_datetime(node.findtext("pubDate"))
        items.append((stamp.astimezone(LOCAL), title, url))
    posts = {}
    for stamp, title, url in sorted(items, key=lambda row: row[0], reverse=True):
        posts.setdefault(url, (stamp, title))
        if len(posts) == 5:
            break
    if not posts:
        raise ValueError("Empty feed; keeping previous posts")
    versions = re.findall(r'data-english="([0-9a-f]{64})"', get(""))
    query = urlencode({"title": versions[:32]}, doseq=True)
    translations = json.loads(get("api/journal-english?" + query)) if versions else {}
    return listing(posts, ENGLISH_TITLES | translations), listing(posts)


def listing(posts, translations=None):
    lines = []
    for url, (stamp, title) in posts.items():
        if translations is not None:
            title = translations.get(title) or title
            if re.search(r"[\u3400-\u9fff]", title):
                title = url.rsplit("/", 1)[1].replace("-", " ").capitalize()
        label = re.sub(r"([\\\[\]*_~<>])", r"\\\1", " ".join(title.split()))
        lines.append(f"- {stamp:%Y-%m-%d} · [{label}]({url})")
    return "\n".join(lines)


def update(original, listing):
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) > original.index(END):
        raise ValueError("Invalid blog section")
    return original.split(START)[0] + START + "\n\n" + listing + "\n\n" + END + original.split(END)[1]


if __name__ == "__main__":
    en, cn = latest()
    for path, posts in [(README, en), (README.with_name("README_CN.md"), cn)]:
        before = path.read_text(encoding="utf-8")
        after = update(before, posts)
        if after != before:
            path.write_text(after, encoding="utf-8")
