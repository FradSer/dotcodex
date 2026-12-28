from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = ROOT / "plugins/git"
SCOPED_COMMIT = GIT / "references/scoped-commit.md"
GITHUB = ROOT / "plugins/github"
REVIEW_LOOP = GITHUB / "skills/review-pr/scripts/review-loop.sh"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class WorkflowPluginContractTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("jq"), "jq is required for structured poller fixtures")
    def test_review_loop_rejects_malformed_ci_items(self) -> None:
        for checks in (
            [{"unexpected": "shape"}],
            [{"name": "test", "bucket": "unknown"}],
            [{"name": "", "bucket": "pass"}],
            [{"name": "test", "bucket": ["pass"]}],
            [{"name": "test", "bucket": "pending", "link": {"url": "invalid"}}],
        ):
            with self.subTest(checks=checks), tempfile.TemporaryDirectory() as directory:
                tools = Path(directory)
                (tools / "gh").write_text(
                    f"#!{sys.executable}\n"
                    + """import os, sys
args = sys.argv[1:]
if args[:2] == ["pr", "view"]:
    print("2026-10-03T00:00:00Z")
elif args[:2] == ["pr", "checks"]:
    print(os.environ["CI_FIXTURE_JSON"])
    sys.exit(8)
elif args[:1] == ["api"]:
    sys.exit(124)
"""
                )
                (tools / "gh").chmod(0o755)
                result = subprocess.run(
                    ["bash", str(REVIEW_LOOP), "--pr", "1", "--repo", "owner/repo", "--max-seconds", "5"],
                    env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "CI_FIXTURE_JSON": json.dumps(checks)},
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(124, result.returncode, result.stderr)
                self.assertNotIn("[ci]", result.stdout)
                self.assertIn("CI status remains unverified", result.stderr)

    def test_read_only_preparation_does_not_execute_a_commit(self) -> None:
        for name in ("commit", "commit-and-push"):
            content = read(GIT / "skills" / name / "SKILL.md")
            preparation = content.split("## Preparation / review mode", 1)[1].split("## Explicit", 1)[0]
            with self.subTest(skill=name):
                self.assertNotRegex(preparation, r"`git\s+(?:add|commit|push)\b")
                self.assertIn("Do not auto-stage", preparation)

    def test_scoped_commit_contract_covers_index_conflicts_and_all_commits(self) -> None:
        for path in (
            GIT / "skills/commit/SKILL.md",
            GIT / "skills/commit-and-push/SKILL.md",
        ):
            with self.subTest(path=path.relative_to(ROOT)):
                content = read(path)
                self.assertIn("(../../references/scoped-commit.md)", content)
                self.assertNotIn("git commit -m", content)
                self.assertIn("git log --oneline <initial-head>..HEAD", content)
                self.assertIn("git diff --name-status <initial-head> HEAD", content)

    def test_scoped_commit_commands_protect_partial_edits_and_include_new_files(self) -> None:
        guide = read(SCOPED_COMMIT)
        add = "git add -- <path...>"
        commit = 'git commit -m "<type>: <subject>"'
        scoped = f"git diff --quiet -- <path...> && {commit} -- <path...>"
        for command in (add, commit, scoped):
            self.assertIn(command, guide.splitlines())

        with tempfile.TemporaryDirectory() as directory:
            env = {"HOME": directory, "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}

            def run(command: str, path: str = "", *, check: bool = True) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    ["bash", "-ec", command.replace("<path...>", '"$1"'), "fixture", path],
                    cwd=directory,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=check,
                )

            run("git init -q && git config user.name Fixture && git config user.email fixture@example.invalid")
            main = Path(directory) / "main.py"
            main.write_text("base\n")
            run("git add main.py && git commit -qm base")
            main.write_text("staged\n")
            run("git add main.py")
            main.write_text("unstaged\n")
            (main.parent / "new file.py").write_text("new\n")
            run(add, "new file.py")

            before = run("git rev-parse HEAD && git ls-files --stage").stdout
            self.assertEqual(1, run(scoped, "main.py", check=False).returncode)
            self.assertEqual(before, run("git rev-parse HEAD && git ls-files --stage").stdout)

            run(scoped, "new file.py")
            self.assertEqual("new file.py\n", run("git diff --name-only HEAD^ HEAD").stdout)
            self.assertEqual("staged\n", run("git show :main.py").stdout)
            run(commit)
            self.assertEqual("staged\n", run("git show HEAD:main.py").stdout)
            self.assertEqual("unstaged\n", read(main))

    def test_pr_contract_covers_committed_range_and_merge_head(self) -> None:
        create = read(GITHUB / "skills/create-pr/SKILL.md")
        self.assertIn("git diff <base>...<head>", create)
        self.assertIn("git log --oneline <base>..<head>", create)
        review = read(GITHUB / "skills/review-pr/SKILL.md")
        self.assertIn("attach_artifact", review)
        closeout = read(GITHUB / "skills/review-pr/references/closeout.md")
        self.assertIn("--match-head-commit", closeout)
        self.assertIn("headRefOid", closeout)

    @unittest.skipUnless(shutil.which("jq"), "jq is required for structured poller fixtures")
    def test_review_loop_keeps_feedback_containing_a_response_marker(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            (tools / "gh").write_text(
                f"#!{sys.executable}\n"
                + """import json, subprocess, sys
args = sys.argv[1:]
if args[:2] == ["pr", "view"]:
    print("2026-10-03T00:00:00Z")
elif args[:2] == ["pr", "checks"]:
    print("[]")
elif args[:1] == ["api"]:
    url = next(arg for arg in args if arg.startswith("repos/"))
    if url.endswith("/reviews"):
        sys.exit(124)
    inline = "/pulls/" in url
    data = [{"node_id": "INLINE" if inline else "ISSUE", "id": 2 if inline else 1,
             "user": {"login": "reviewer"}, "path": "main.py", "line": 2,
             "body": "The <!-- review-pr:response --> marker does not fix this bug."}]
    query = args[args.index("--jq") + 1]
    result = subprocess.run(["jq", "-r", query], input=json.dumps(data), text=True, capture_output=True)
    print(result.stdout, end="")
    sys.exit(result.returncode)
"""
            )
            (tools / "gh").chmod(0o755)
            result = subprocess.run(
                ["bash", str(REVIEW_LOOP), "--pr", "1", "--repo", "owner/repo", "--max-seconds", "5"],
                env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"},
                capture_output=True,
                text=True,
                timeout=10,
            )
        self.assertEqual(124, result.returncode, result.stderr)
        self.assertEqual(1, result.stdout.count("node=ISSUE"), result.stdout)
        self.assertEqual(1, result.stdout.count("node=INLINE"), result.stdout)

    def test_git_commit_workflows_preflight_scope_and_support_read_only_preparation(self) -> None:
        for name in ("commit", "commit-and-push"):
            content = read(GIT / "skills" / name / "SKILL.md")
            with self.subTest(skill=name):
                self.assertIn("Preparation / review mode", content)
                self.assertIn("git status --short --branch", content)
                self.assertIn("git diff --stat", content)
                self.assertIn("Do not auto-stage", content)
                self.assertIn("Do not infer", content)
                self.assertNotIn("git-agent", content)
                self.assertNotIn("Do NOT run `git status`", content)

        commit = read(GIT / "skills/commit/SKILL.md")
        push = read(GIT / "skills/commit-and-push/SKILL.md")
        self.assertIn("Do not push", commit)
        self.assertIn("only when the user explicitly requests both commit and push", push)
        self.assertIn("Never force-push", push)

    def test_github_workflows_define_read_only_modes_and_evidence_boundaries(self) -> None:
        skills = list((GITHUB / "skills").glob("*/SKILL.md"))
        self.assertEqual({"create-issues", "create-pr", "resolve-issues", "review-pr"}, {p.parent.name for p in skills})
        for path in skills:
            content = read(path)
            with self.subTest(skill=path.parent.name):
                self.assertIn("Preparation / review mode", content)
                self.assertIn("read-only", content)
                self.assertIn("Do not claim", content)

        issues = read(GITHUB / "skills/create-issues/SKILL.md")
        for path in GITHUB.rglob("*.md"):
            self.assertNotIn("gh issue create --list", read(path), str(path))
        self.assertIn("gh issue list", issues)
        create_pr = read(GITHUB / "skills/create-pr/SKILL.md")
        self.assertIn("reviewed committed branch", create_pr)
        self.assertIn("gh pr create --dry-run", create_pr)
        self.assertIn("may still push", create_pr)

    def test_first_push_upstream_probe_succeeds_when_no_upstream_exists(self) -> None:
        probe = "git for-each-ref --format='%(upstream:short)' \"refs/heads/$(git branch --show-current)\""
        self.assertIn(probe, read(GIT / "skills/commit-and-push/SKILL.md"))
        with tempfile.TemporaryDirectory() as directory:
            env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "init", "-b", "topic"], cwd=directory, env=env, check=True, capture_output=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "commit",
                    "--allow-empty",
                    "-m",
                    "fixture",
                ],
                cwd=directory,
                env=env,
                check=True,
                capture_output=True,
            )
            result = subprocess.run(["bash", "-c", probe], cwd=directory, env=env, capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("", result.stdout.strip())

    def test_reference_material_does_not_turn_missing_evidence_into_success(self) -> None:
        closeout = read(GITHUB / "skills/review-pr/references/closeout.md")
        validation = read(GITHUB / "references/quality-validation.md")
        self.assertNotIn("All CI checks are green", closeout)
        self.assertNotIn("all CI green", closeout)
        self.assertIn("observed evidence", closeout)
        self.assertIn("unrun", validation)
        self.assertIn("not infer", validation)

    @unittest.skipUnless(shutil.which("gh"), "GitHub CLI is not installed")
    def test_documented_github_json_fields_exist_in_installed_cli(self) -> None:
        commands = re.compile(r"gh (pr view|pr checks|repo view)[^\n]*?--json ([A-Za-z0-9,]+)")
        for path in GITHUB.rglob("*.md"):
            for command, fields in commands.findall(read(path)):
                help_text = subprocess.run(
                    ["gh", *command.split(), "--help"],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout
                section = re.search(r"JSON FIELDS\n(.*?)(?:\n\n|$)", help_text, re.S)
                self.assertIsNotNone(section, command)
                available = set(re.findall(r"\b[A-Za-z][A-Za-z0-9]*\b", section.group(1)))
                with self.subTest(path=path.relative_to(ROOT), command=command):
                    self.assertLessEqual(set(fields.rstrip(",").split(",")), available)

    def test_review_loop_is_bounded_and_rejects_bad_arguments(self) -> None:
        shellcheck = subprocess.run(["bash", "-n", str(REVIEW_LOOP)], capture_output=True, text=True)
        self.assertEqual(shellcheck.returncode, 0, shellcheck.stderr)

        help_result = subprocess.run(["bash", str(REVIEW_LOOP), "--help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("--max-seconds", help_result.stdout)

        missing = subprocess.run(["bash", str(REVIEW_LOOP), "--pr"], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("requires a value", missing.stderr)

        invalid = subprocess.run(
            ["bash", str(REVIEW_LOOP), "--pr", "abc", "--repo", "owner/repo", "--max-seconds", "1"],
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{tempfile.gettempdir()}:/usr/bin:/bin"},
        )
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("positive integer", invalid.stderr)

    def test_review_loop_honors_max_duration_with_read_only_cli_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory)
            (bin_dir / "gh").write_text(
                "#!/usr/bin/env bash\n"
                'case "$1 $2" in\n'
                "  \"pr view\") printf '%s\n' '2026-10-03T00:00:00Z' ;;\n"
                "  \"pr checks\") printf '%s\n' '[]' ;;\n"
                "  api*) : ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            (bin_dir / "jq").write_text("#!/usr/bin/env bash\ncat >/dev/null\n", encoding="utf-8")
            for executable in ("gh", "jq"):
                (bin_dir / executable).chmod(0o755)
            (bin_dir / "uv").symlink_to(shutil.which("uv"))

            result = subprocess.run(
                [
                    "bash",
                    str(REVIEW_LOOP),
                    "--pr",
                    "3",
                    "--repo",
                    "owner/repo",
                    "--interval",
                    "60",
                    "--max-seconds",
                    "1",
                ],
                capture_output=True,
                text=True,
                env={**os.environ, "PATH": f"{directory}:/usr/bin:/bin"},
                timeout=10,
            )

        self.assertEqual(124, result.returncode, result.stderr)
        self.assertRegex(result.stderr, "maximum duration reached|deadline")

    @unittest.skipUnless(shutil.which("jq"), "jq is required for structured poller fixtures")
    def test_review_deadline_reports_pending_state_and_never_success(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            (tools / "gh").write_text(
                '#!/bin/sh\ncase "$1 $2" in\n'
                '"pr view") echo 2026-10-03T00:00:00Z ;;\n'
                '"pr checks") echo \'[{"name":"test","bucket":"pending"}]\'; exit 8 ;;\n'
                'api*) case "$*" in */reviews*) sleep 3.2 ;; esac ;;\n'
                "esac\n"
            )
            # Exercise the loop's own expiry branch independently of the
            # subprocess timeout wrapper, which has a separate regression test.
            (tools / "uv").write_text('#!/bin/sh\nshift 5\nexec "$@"\n')
            for name in ("gh", "uv"):
                (tools / name).chmod(0o755)
            result = subprocess.run(
                ["bash", str(REVIEW_LOOP), "--pr", "1", "--repo", "owner/repo", "--max-seconds", "3"],
                env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"},
                capture_output=True,
                text=True,
                timeout=8,
            )
        self.assertEqual(124, result.returncode, result.stderr)
        self.assertIn("test: pending", result.stderr)

    def test_review_loop_bounds_a_hung_metadata_request(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            (tools / "gh").write_text("#!/bin/sh\nsleep 30\n")
            (tools / "jq").write_text("#!/bin/sh\ncat >/dev/null\n")
            for name in ("gh", "jq"):
                (tools / name).chmod(0o755)
            start = time.monotonic()
            result = subprocess.run(
                ["bash", str(REVIEW_LOOP), "--pr", "1", "--repo", "owner/repo", "--max-seconds", "1"],
                env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"},
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertLess(time.monotonic() - start, 4)
            self.assertEqual(124, result.returncode, result.stderr)
            self.assertIn("deadline", result.stderr)

    @unittest.skipUnless(shutil.which("jq"), "jq is required for structured poller fixtures")
    def test_review_loop_reemits_failure_after_pending_and_retries_failed_cursor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            gh = tools / "gh"
            gh.write_text(
                f"#!{sys.executable}\n"
                + """import json, os, pathlib, sys
root = pathlib.Path(os.environ["POLL_FIXTURE"])
args = sys.argv[1:]
counter = root / "count"
n = int(counter.read_text()) if counter.exists() else 0
if args[:2] == ["pr", "view"]:
    print("2026-10-03T00:00:00Z")
elif args[:2] == ["pr", "checks"]:
    n += 1
    counter.write_text(str(n))
    if n == 5:
        print("fixture bounded deadline", file=sys.stderr)
        sys.exit(124)
    bucket = ["fail", "pending", "fail"][n-1] if n <= 3 else "fail"
    if "name,bucket,link" not in args:
        print("link field must be requested", file=sys.stderr)
        sys.exit(2)
    print(json.dumps([{"name": "test [linux] (ui)", "bucket": bucket, "link": f"https://example.invalid/runs/{n}"}]))
    sys.exit(8 if bucket == "pending" else 1)
elif args and args[0] == "api":
    url = next(arg for arg in args if arg.startswith("repos/"))
    with (root / "trace.jsonl").open("a") as stream:
        stream.write(json.dumps({"n": n, "url": url}) + "\\n")
    if "/issues/" in url:
        if n == 1:
            print("simulated API read failure", file=sys.stderr)
            sys.exit(3)
        print("NODE1\\t[comment] issue node=NODE1 id=1 @fixture: one comment")
"""
            )
            gh.chmod(0o755)
            (tools / "uv").write_text('#!/bin/sh\nshift 5\nexec "$@"\n')
            (tools / "uv").chmod(0o755)
            (tools / "sleep").write_text("#!/bin/sh\nexit 0\n")
            (tools / "sleep").chmod(0o755)
            result = subprocess.run(
                ["bash", str(REVIEW_LOOP), "--pr", "1", "--repo", "owner/repo", "--max-seconds", "10"],
                env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "POLL_FIXTURE": str(tools)},
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(124, result.returncode, result.stderr)
            self.assertEqual(3, result.stdout.count("[ci] test [linux] (ui): fail"), result.stdout)
            for run in (1, 3, 4):
                self.assertIn(f"https://example.invalid/runs/{run}", result.stdout)
            self.assertEqual(1, result.stdout.count("[comment] issue"), result.stdout)
            self.assertIn("retaining cursor", result.stderr)
            trace = [json.loads(line) for line in (tools / "trace.jsonl").read_text().splitlines()]
            issue_calls = [call for call in trace if "/issues/" in call["url"]]
            self.assertIn("since=2026-10-03T00:00:00Z", issue_calls[1]["url"])


if __name__ == "__main__":
    unittest.main()
