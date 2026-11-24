#!/usr/bin/env python3
"""Regenerate the auto-featured public repos block in README.md.

Reads the user's public repositories from the GitHub API and rewrites the
section between the AUTO-FEATURED markers. Standard library only.

Env vars:
  GITHUB_USER   GitHub username (default: Berkin62232001)
  GITHUB_TOKEN  optional, raises the API rate limit
  REPOS_JSON    optional path to a local JSON file (for offline testing)
"""
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
CONFIG = ROOT / ".github" / "featured.json"
START = "<!-- AUTO-FEATURED:START -->"
END = "<!-- AUTO-FEATURED:END -->"

USER = os.environ.get("GITHUB_USER", "Berkin62232001")


def load_config():
    cfg = {"max": 6, "exclude": [], "hide_topic": "hide-from-profile", "sort": "pushed"}
    if CONFIG.exists():
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return cfg


def fetch_repos():
    if os.environ.get("REPOS_JSON"):
        return json.loads(Path(os.environ["REPOS_JSON"]).read_text(encoding="utf-8"))
    repos, page = [], 1
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "featured-updater"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    while True:
        url = f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r:
            batch = json.load(r)
        if not batch:
            return repos
        repos.extend(batch)
        page += 1


def select(repos, cfg):
    excluded = {n.lower() for n in cfg["exclude"]} | {USER.lower()}
    keep = [
        r for r in repos
        if not r.get("private")
        and not r.get("fork")
        and not r.get("archived")
        and r["name"].lower() not in excluded
        and cfg["hide_topic"] not in (r.get("topics") or [])
    ]
    if cfg["sort"] == "stars":
        keep.sort(key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at") or ""), reverse=True)
    else:
        keep.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    return keep[: cfg["max"]]


def card(r):
    e = html.escape
    name, url = r["name"], r["html_url"]
    desc = e(r.get("description") or "No description yet.")
    meta = []
    if r.get("language"):
        meta.append(e(r["language"]))
    meta.append(f"⭐ {r.get('stargazers_count', 0)}")
    if r.get("pushed_at"):
        meta.append(f"updated {r['pushed_at'][:7]}")
    links = [f'<a href="{e(url)}">Code</a>']
    if r.get("homepage"):
        links.append(f'<a href="{e(r["homepage"])}">Live demo</a>')
    tags = (r.get("topics") or [])[:5] or ([r["language"]] if r.get("language") else [])
    tag_line = " ".join(f"`{t}`" for t in tags)
    return (
        f'<td width="50%" valign="top">\n\n'
        f'### 📦 [{name}]({url})\n'
        f"{desc}\n"
        f"- {' · '.join(meta)}\n"
        f"- {' · '.join(links)}\n\n"
        f"{tag_line}\n\n"
        f"</td>"
    )


def render(repos):
    if not repos:
        return "_No public projects yet._"
    rows = []
    for i in range(0, len(repos), 2):
        pair = repos[i : i + 2]
        cells = "\n".join(card(r) for r in pair)
        if len(pair) == 1:
            cells += '\n<td width="50%" valign="top"></td>'
        rows.append(f"<tr>\n{cells}\n</tr>")
    return "<table>\n" + "\n".join(rows) + "\n</table>"


def main():
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        sys.exit(f"Markers {START} / {END} not found in README.md")
    block = render(select(fetch_repos(), load_config()))
    new = re.sub(
        re.escape(START) + r".*?" + re.escape(END),
        lambda _: f"{START}\n{block}\n{END}",
        text,
        flags=re.S,
    )
    if new != text:
        README.write_text(new, encoding="utf-8")
        print("README.md updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
