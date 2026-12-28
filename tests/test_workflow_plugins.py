from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = ROOT / "plugins/git"
SCOPED_COMMIT = GIT / "references/scoped-commit.md"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class WorkflowPluginContractTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
