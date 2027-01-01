"""Tests for check_decap.py. No network: npm and gh are fakes."""

import json
from datetime import datetime, timezone

import pytest

from check_decap import (
    ROOT, TITLE, Failed, Result, check, decap_parts, newest_version, pinned_version, sync_issue,
)

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)
ADVISORY = {"id": "GHSA-1", "severity": "high", "summary": "XSS", "url": "https://example.org/1"}


def package(name, versions, latest):
    return {
        "name": name,
        "dist-tags": {"latest": latest},
        "time": versions,
        "versions": {v: {} for v in versions},
    }


def tag(version):
    return f'<script\n  src="https://unpkg.com/decap-cms@{version}/dist/decap-cms.js"></script>'


class FakeGh:
    def __init__(self, issues=(), advisories=()):
        self.issues, self.advisories, self.calls = list(issues), list(advisories), []

    def __call__(self, *args):
        self.calls.append(args)
        if args[0] == "api":
            if "/issues?" in args[1]:
                assert "creator=github-actions%5Bbot%5D" in args[1]
                return json.dumps(self.issues)
            return json.dumps(self.advisories)
        return ""

    def actions(self):
        return [c[1] for c in self.calls if c[0] == "issue"]


def sync(gh, result):
    return sync_issue(gh, "o/r", result, "@admin", "https://run")


def body_of(gh):
    call = next(c for c in gh.calls if c[1] == "create")
    return call[call.index("--body") + 1]


class TestReading:
    def test_the_real_admin_page_has_a_readable_version(self):
        assert pinned_version((ROOT / "public/admin/index.html").read_text(encoding="utf-8"))

    @pytest.mark.parametrize("html", ["", "decap-cms@<version>", tag("^3.0.0"), tag("3.1.0") * 2])
    def test_an_unreadable_version_fails(self, html):
        with pytest.raises(Failed):
            pinned_version(html)

    def test_newest_skips_fresh_test_and_future_versions(self):
        versions = {
            "3.9.0": "2026-11-01T00:00:00.000Z",
            "3.10.0": "2026-12-01T00:00:00.000Z",
            "3.11.0": "2026-12-26T00:00:00.000Z",  # one day old
            "4.0.0-beta.1": "2026-11-01T00:00:00.000Z",
            "5.0.0": "2026-11-01T00:00:00.000Z",  # above `latest`
        }
        assert newest_version(package("decap-cms", versions, "3.11.0"), NOW) == "3.10.0"

    def test_no_usable_version_fails(self):
        with pytest.raises(Failed):
            newest_version(package("decap-cms", {}, "3.0.0"), NOW)

    def test_parts_follow_the_decap_packages_only(self):
        npm = {
            "decap-cms/1.2.0": {"dependencies": {"decap-cms-app": "1.2.1", "codemirror": "^5.0.0"}},
            "decap-cms-app/1.2.1": {"dependencies": {"decap-cms-core": "^1.3.0", "react": "^19.0.0"}},
            "decap-cms-core/1.3.0": {"dependencies": {"decap-cms-app": "1.2.1"}},
        }
        assert decap_parts("1.2.0", npm.__getitem__) == {
            "decap-cms": "1.2.0", "decap-cms-app": "1.2.1", "decap-cms-core": "1.3.0",
        }

    def test_check_reads_the_files_npm_and_the_advisories(self, tmp_path):
        (tmp_path / "public/admin").mkdir(parents=True)
        (tmp_path / "public/admin/index.html").write_text(tag("3.1.0"))
        (tmp_path / "package.json").write_text('{"devDependencies": {"decap-server": "3.0.0"}}')
        released = {"3.0.0": "2026-01-01T00:00:00Z", "3.1.0": "2026-02-01T00:00:00Z", "3.2.0": "2026-03-01T00:00:00Z"}
        gh = FakeGh(advisories=[{"ghsa_id": "GHSA-1", "severity": "high", "summary": "XSS", "html_url": "u"}])
        result = check(gh, lambda name: package(name, released, "3.2.0"), NOW, tmp_path)
        assert (result.pinned, result.newest, result.server_newest) == ("3.1.0", "3.2.0", "3.2.0")
        assert [a["id"] for a in result.advisories] == ["GHSA-1"]
        assert "affects=decap-cms%403.1.0" in gh.calls[0][1]


class TestIssue:
    def test_up_to_date_does_nothing(self):
        gh = FakeGh()
        assert sync(gh, Result("3.2.0", "3.2.0")) == "nothing to do"
        assert gh.actions() == []

    def test_newer_than_the_newest_old_enough_release_is_up_to_date(self):
        assert not Result("3.10.0", "3.9.0").needs_update

    def test_behind_opens_one_issue_and_then_stays_quiet(self):
        gh, result = FakeGh(), Result("3.9.0", "3.10.0")
        assert sync(gh, result) == "opened"
        again = FakeGh([{"number": 5, "title": TITLE, "body": body_of(gh)}])
        assert sync(again, result) == "unchanged"
        assert again.actions() == []

    def test_a_security_problem_alone_opens_an_issue(self):
        gh = FakeGh()
        assert sync(gh, Result("3.2.0", "3.2.0", [ADVISORY])) == "opened"
        assert "high: [XSS]" in body_of(gh)

    def test_a_new_result_updates_the_open_issue(self):
        first = FakeGh()
        sync(first, Result("3.1.0", "3.2.0"))
        gh = FakeGh([{"number": 5, "title": TITLE, "body": body_of(first)}])
        assert sync(gh, Result("3.1.0", "3.2.0", [ADVISORY])) == "updated"
        assert gh.actions() == ["edit", "comment"]

    def test_closes_the_issue_once_up_to_date(self):
        gh = FakeGh([{"number": 5, "title": TITLE, "body": ""}])
        assert sync(gh, Result("3.2.0", "3.2.0")) == "closed"
        assert gh.actions() == ["close"]
