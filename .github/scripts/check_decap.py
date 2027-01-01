#!/usr/bin/env python3
"""
Check whether the Decap CMS version that /admin loads needs an update.

/admin loads Decap from a web address in public/admin/index.html, not from
package.json, so Dependabot never reports it. This script compares that version
with the newest release on npm and looks up known security problems in it. The
workflow decap-check.yml runs it every week with --issue; the skill
`update-dependencies` runs it without.

- A release counts once it is MIN_AGE_DAYS old, like Dependabot's cooldown.
- Security problems are looked up for `decap-cms` and for the `decap-*`
  packages it is made of, because an advisory can name either. Other libraries
  inside Decap are not checked: npm doesn't say which versions it was built with.
- decap-server (local editing only) is shown too, but never causes an issue.

With --issue it keeps one GitHub issue: opened when Decap is behind or has a
known problem, commented on only when the result changes, closed when Decap is
up to date. Anything it can't read makes it fail, so it never passes unchecked.

Usage:
    check_decap.py [--issue]     (needs the gh CLI, signed in or with GH_TOKEN)

Environment, for --issue: REPO, ADMIN_MENTIONS, RUN_URL
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TITLE = "Decap CMS needs an update"
MIN_AGE_DAYS = 3
SCRIPT_TAG = re.compile(r'<script\b[^>]*\bsrc="https://unpkg\.com/decap-cms@(\d+\.\d+\.\d+)/')
STABLE = re.compile(r"\d+\.\d+\.\d+")
MARKER = re.compile(r"<!-- decap-check: (.*?) -->")

Runner = Callable[..., str]
Fetch = Callable[[str], dict]


class Failed(Exception):
    pass


@dataclass
class Result:
    pinned: str
    newest: str
    advisories: list[dict] = field(default_factory=list)
    server_pinned: str = ""
    server_newest: str = ""

    @property
    def behind(self) -> bool:
        return key(self.newest) > key(self.pinned)

    @property
    def needs_update(self) -> bool:
        return self.behind or bool(self.advisories)

    @property
    def state(self) -> str:
        """What the issue is about: a change here is worth a new comment."""
        return " ".join([self.pinned, self.newest, *sorted(a["id"] for a in self.advisories)])


def key(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.split("."))


def gh(*args: str) -> str:
    done = subprocess.run(["gh", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Failed(f"gh {' '.join(args[:2])} failed: {done.stderr.strip()}")
    return done.stdout


def fetch_npm(path: str) -> dict:
    """`<name>`: all versions, release dates and tags. `<name>/<version>`: one version."""
    url = f"https://registry.npmjs.org/{path}"
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise Failed(f"could not read {path} from npm: {error}") from error


def pinned_version(html: str) -> str:
    found = SCRIPT_TAG.findall(html)
    if len(found) != 1:
        raise Failed(f"expected one decap-cms script tag in public/admin/index.html, found {len(found)}")
    return found[0]


def newest_version(package: dict, now: datetime) -> str:
    """The highest stable version that is old enough and not above `latest`."""
    try:
        latest = package["dist-tags"]["latest"]
        released = package["time"]
        cutoff = now - timedelta(days=MIN_AGE_DAYS)
        candidates = [
            v
            for v in package["versions"]
            if STABLE.fullmatch(v)
            and key(v) <= key(latest)
            and datetime.fromisoformat(released[v].replace("Z", "+00:00")) <= cutoff
        ]
        return max(candidates, key=key)
    except (KeyError, ValueError) as error:
        raise Failed(f"could not find the newest version of {package.get('name')}: {error!r}") from error


def decap_parts(version: str, fetch: Fetch) -> dict[str, str]:
    """decap-cms and the decap-* packages inside it, each with the version asked for."""
    parts = {"decap-cms": version}
    todo = dict(parts)
    with ThreadPoolExecutor(max_workers=8) as pool:
        while todo:
            manifests = list(pool.map(fetch, [f"{name}/{wanted}" for name, wanted in todo.items()]))
            todo = {}
            for manifest in manifests:
                for name, spec in (manifest.get("dependencies") or {}).items():
                    number = STABLE.search(spec)
                    if name.startswith("decap-") and name not in parts and number:
                        parts[name] = todo[name] = number.group()
    return parts


def read_advisories(run: Runner, parts: dict[str, str]) -> list[dict]:
    affects = ",".join(f"{name}@{version}" for name, version in sorted(parts.items()))
    query = urllib.parse.urlencode({"ecosystem": "npm", "affects": affects, "per_page": 100})
    return [
        {"id": a["ghsa_id"], "severity": a["severity"], "summary": a["summary"], "url": a["html_url"]}
        for a in json.loads(run("api", f"advisories?{query}"))
    ]


def check(run: Runner, fetch: Fetch, now: datetime, root: Path = ROOT) -> Result:
    pinned = pinned_version((root / "public/admin/index.html").read_text(encoding="utf-8"))
    server = json.loads((root / "package.json").read_text(encoding="utf-8"))["devDependencies"].get("decap-server", "")
    return Result(
        pinned=pinned,
        newest=newest_version(fetch("decap-cms"), now),
        advisories=read_advisories(run, decap_parts(pinned, fetch)),
        server_pinned=server,
        server_newest=newest_version(fetch("decap-server"), now) if server else "",
    )


def report(result: Result) -> str:
    lines = [f"- Decap CMS in `/admin`: {result.pinned}. Newest: {result.newest}."]
    if result.server_pinned:
        lines.append(f"- `decap-server` (local editing only): {result.server_pinned}. Newest: {result.server_newest}.")
    if result.advisories:
        lines.append(f"- Known security problems in {result.pinned}:")
        lines += [f"  - {a['severity']}: [{a['summary']}]({a['url']})" for a in result.advisories]
    else:
        lines.append(f"- Known security problems in {result.pinned}: none.")
    return "\n".join(lines)


def sync_issue(run: Runner, repo: str, result: Result, mentions: str, run_url: str) -> str:
    """Open, update or close the one issue. Returns what it did."""
    # Only the workflow's own issue: anyone can open one with this title.
    query = urllib.parse.urlencode({"state": "open", "creator": "github-actions[bot]", "per_page": 100})
    found = json.loads(run("api", f"repos/{repo}/issues?{query}"))
    issue = next((i for i in found if i["title"] == TITLE), None)

    if not result.needs_update:
        if not issue:
            return "nothing to do"
        run("issue", "close", str(issue["number"]), "-R", repo, "--comment",
            f"Decap CMS is up to date again ({result.pinned}). Checked in {run_url}.")
        return "closed"

    body = f"""{mentions} The Decap CMS version that `/admin` loads needs an update.

{report(result)}

**What to do:** upgrade it with the skill `update-dependencies`, or follow "Upgrading Decap CMS" in `docs/developer-guide.md`.

This issue updates itself every week and closes itself once Decap is up to date. Last change found in {run_url}.

<!-- decap-check: {result.state} -->"""
    if not issue:
        run("issue", "create", "-R", repo, "--title", TITLE, "--body", body)
        return "opened"
    known = MARKER.search(issue["body"] or "")
    if known and known.group(1) == result.state:
        return "unchanged"
    run("issue", "edit", str(issue["number"]), "-R", repo, "--body", body)
    run("issue", "comment", str(issue["number"]), "-R", repo, "--body",
        f"{mentions} The result changed:\n\n{report(result)}")
    return "updated"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check whether Decap CMS needs an update.")
    parser.add_argument("--issue", action="store_true", help="open, update or close the GitHub issue")
    args = parser.parse_args(argv)
    try:
        result = check(gh, fetch_npm, datetime.now(timezone.utc))
        print(report(result))
        print("Needs an update." if result.needs_update else "Up to date.")
        if args.issue:
            print("Issue:", sync_issue(gh, os.environ["REPO"], result,
                                       os.environ["ADMIN_MENTIONS"], os.environ["RUN_URL"]))
    except Failed as error:
        print(f"::error title=Decap check::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
