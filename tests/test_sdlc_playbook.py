"""Observable full-playbook behavior through the packaged CLI and real processes."""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/sdlc/skills/sdlc/scripts/sdlc.py"
ASSETS = SCRIPT.parents[1] / "assets"


class PlaybookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="sdlc-playbook-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.cwd = self.base / "project"
        self.cwd.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@localhost")
        (self.cwd / "code.txt").write_text("before\n")
        self.commit()
        self.adapter = self.base / "adapter.py"
        self.adapter.write_text("""import json,sys,pathlib
request=json.load(sys.stdin)
kind=sys.argv[1]
if kind=='approve':
 print(json.dumps({**request,'approved':True,'approver':'independent human fixture','reference':'PR-123'}))
elif kind=='review':
 print(json.dumps({'digest':request['digest'],'passes':request['passes'],'important':0,'findings':[],'notChecked':[]}))
elif kind=='status': print('{"healthy":true}')
elif kind=='bad-status': print('{"healthy":false}')
elif kind=='diagnose': print(json.dumps({'intent':'# Intent: Incident\\nAuthor: Monitor. Status: draft.\\n\\n## Problem\\nFailure rate rose.\\n\\n## Proposed outcome\\nRestore baseline.\\n\\n## Affected users and systems\\nAPI users.\\n\\n## Constraints\\nExisting auth.\\n\\n## Open questions\\nCause unknown.\\n'}))
else:
 pathlib.Path(sys.argv[2]).write_text(kind)
 print('{}')
""")
        self.status_adapter = self.base / "status"
        self.status_adapter.write_text(
            "#!"
            + sys.executable
            + '\nimport json,pathlib\nprint(json.dumps({"healthy":not pathlib.Path('
            + repr(str(self.base / "unhealthy"))
            + ").exists()}))\n"
        )
        self.status_adapter.chmod(0o700)
        self.policy = self.base / "policy.json"

        def commands(kind: str) -> list[str]:
            return [sys.executable, str(self.adapter), kind]

        self.policy_value = {
            "version": 1,
            "approve": commands("approve"),
            "review": commands("review"),
            "diagnose": commands("diagnose"),
            "environments": {
                env: {
                    "release": commands("release") + [str(self.base / "released")],
                    "status": [str(self.status_adapter)],
                    "rollback": commands("rollback") + [str(self.base / "rolled-back")],
                }
                for env in ("dev", "staging", "production")
            },
        }
        self.policy.write_text(json.dumps(self.policy_value))
        self.home = self.base / "sdlc-home"
        self.env = {**os.environ, "SDLC_POLICY_FILE": str(self.policy), "SDLC_HOME": str(self.home)}
        self.env.pop("SDLC_CONFIG_FILE", None)
        self.env.pop("SDLC_RECORD_ID", None)
        self.suite = self.base / "evals.json"
        runner = self.base / "runner.py"
        runner.write_text("import pathlib; pathlib.Path('code.txt').write_text('accepted\\n')")
        grader = self.base / "grader.py"
        grader.write_text("import pathlib; assert pathlib.Path('code.txt').read_text() == 'accepted\\n'")
        self.suite_value = [
            {
                "name": "historical-change",
                "from": self.git("rev-parse", "HEAD"),
                "prompt": "Update the fixture file.",
                "mayChange": ["code.txt"],
                "runner": [sys.executable, str(runner)],
                "checks": [[sys.executable, str(grader)]],
            }
        ]
        self.suite.write_text(json.dumps(self.suite_value))

    def git(self, *args: str) -> str:
        result = subprocess.run(["git", *args], cwd=self.cwd, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-qm", "fixture")

    def set_doc(self, name: str, text: str) -> None:
        (self.record / name).write_text(text)

    def set_policy(self, source: Path) -> None:
        (self.project / "REVIEW.md").write_text(source.read_text())

    def cli(self, action: str, args: dict | None = None, passed: bool = True, *, cwd: Path | None = None) -> dict:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), action, "--cwd", str(cwd or self.cwd), "--args", json.dumps(args or {})],
            env=self.env,
            text=True,
            capture_output=True,
            timeout=30,
        )
        if passed:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stderr or result.stdout)

    def prepare(self) -> None:
        initial = self.cli("init", {"task": "fixture"})
        self.project = self.home / "projects" / initial["project"]
        self.record = Path(initial["globalRecord"])
        self.set_doc(
            "INTENT.md",
            "# Intent: Example\nAuthor: A. User. Status: draft.\n\n"
            + "\n\n".join(
                "## " + s + "\nEstablished requirement."
                for s in ["Problem", "Proposed outcome", "Affected users and systems", "Constraints", "Open questions"]
            )
            + "\n",
        )
        self.set_doc(
            "HANDOFF.md",
            (ASSETS / "HANDOFF.md")
            .read_text()
            .replace(
                "No task progress has been recorded. The task outcome is unknown.", "In progress: artifacts reviewed."
            )
            .replace("Not assessed.", "No known blocker."),
        )
        self.set_doc("SPEC.md", (ASSETS / "SPEC.md").read_text().replace("[REQUIRED]", "Concrete reviewed decision."))
        self.set_doc("PLAN.md", (ASSETS / "PLAN.md").read_text().replace("[REQUIRED]", "Concrete reviewed step."))
        self.set_policy(ASSETS / "REVIEW.md")
        config = {
            "version": 1,
            "checks": [{"name": "fixture", "argv": [sys.executable, "-c", 'print("verified")']}],
            "agentFiles": [],
            "evalSuite": str(self.suite),
        }
        (self.project / "config.json").write_text(json.dumps(config))

    def build(self) -> None:
        self.prepare()
        for expected in ["design", "plan", "build"]:
            self.assertEqual(self.cli("advance")["stage"], expected)
        self.commit()

    def deploy_stage(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        self.cli("review")
        self.cli("advance")

    def test_global_document_edit_changes_binding_without_worktree_copy(self) -> None:
        state = self.cli("init", {"task": "binding"})
        record = Path(state["globalRecord"])
        before = self.cli("status")["currentDigest"]
        (record / "INTENT.md").write_text(
            (ASSETS / "INTENT.md").read_text().replace("Not provided.", "Global requirement.")
        )
        self.assertNotEqual(before, self.cli("status")["currentDigest"])
        self.assertFalse((self.cwd / "INTENT.md").exists())

    def test_initialization_imports_legacy_worktree_intent_without_touching_it(self) -> None:
        (self.cwd / "INTENT.md").write_text("Human source\n")
        state = self.cli("init")
        record = Path(state["globalRecord"])
        self.assertEqual(["INTENT.md"], state["preservedArtifacts"])
        self.assertEqual("Human source\n", (record / "INTENT.md").read_text())
        self.assertEqual("Human source\n", (self.cwd / "INTENT.md").read_text())
        self.cli("advance", passed=False)

    def test_global_markdown_control_plane_writes_no_worktree_sdlc_files(self) -> None:
        state = self.cli("init", {"task": "global-md"})
        record = Path(state["globalRecord"])
        for name in ("INTENT.md", "SPEC.md", "PLAN.md", "HANDOFF.md", "state.json", "events.jsonl"):
            self.assertTrue((record / name).is_file(), name)
        for name in ("INTENT.md", "SPEC.md", "PLAN.md", "HANDOFF.md", "REVIEW.md"):
            self.assertFalse((self.cwd / name).exists(), name)
        self.assertFalse((self.cwd / ".sdlc").exists())
        updated = self.cli(
            "document",
            {"name": "SPEC.md", "text": (ASSETS / "SPEC.md").read_text().replace("[REQUIRED]", "Global requirement.")},
        )
        self.assertIn("Global requirement.", (record / "SPEC.md").read_text())
        self.assertEqual("global-md", updated["task"])
        self.assertFalse((self.cwd / "SPEC.md").exists())

    def test_full_chain_records_actual_evidence_and_archives(self) -> None:
        self.deploy_stage()
        self.assertFalse((self.base / "released").exists())
        result = self.cli("deploy", {"environment": "production"})
        self.assertTrue(result["receipts"]["deploy"]["passed"])
        self.assertTrue((self.base / "released").exists())
        self.assertEqual(self.cli("advance")["stage"], "maintain")
        result = self.cli("archive")
        self.assertTrue((Path(result["archived"]) / "INTENT.md").is_file())
        self.assertEqual(self.project / "archive" / "fixture", Path(result["archived"]))
        for name in ("INTENT.md", "SPEC.md", "PLAN.md", "HANDOFF.md", "REVIEW.md"):
            self.assertFalse((self.cwd / name).exists(), name)
        self.assertFalse((self.cwd / ".sdlc").exists())

    def test_missing_approval_cannot_advance(self) -> None:
        self.prepare()
        self.env.pop("SDLC_POLICY_FILE")
        self.assertIn("SDLC_POLICY_FILE", self.cli("advance", passed=False)["error"])
        self.assertEqual(self.cli("status")["stage"], "intent")

    def test_wrong_role_or_digest_cannot_approve(self) -> None:
        self.prepare()
        self.adapter.write_text('print(\'{"approved":true,"role":"engineer","digest":"wrong"}\')')
        self.cli("advance", passed=False)

    def test_correction_invalidates_approval(self) -> None:
        self.prepare()
        self.cli("advance")
        self.set_doc(
            "INTENT.md",
            (self.record / "INTENT.md").read_text().replace("Established requirement.", "Corrected requirement.", 1),
        )
        self.assertIn("stale", self.cli("advance", passed=False)["error"])
        self.cli("rewind", {"stage": "intent"})
        self.assertEqual(self.cli("advance")["stage"], "design")

    def test_rewind_invalidates_later_evidence(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        self.assertEqual("review", self.cli("status")["stage"])
        state = self.cli("rewind", {"stage": "build"})
        self.assertEqual(("build", {}), (state["stage"], state["receipts"]))
        self.assertEqual("test", self.cli("advance")["stage"])
        self.assertIn("stale", self.cli("advance", passed=False)["error"])

    def test_code_change_invalidates_verification(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        (self.cwd / "code.txt").write_text("changed after checks\n")
        self.assertIn("stale", self.cli("advance", passed=False)["error"])

    def test_config_change_requires_new_plan_approval(self) -> None:
        self.build()
        path = self.project / "config.json"
        value = json.loads(path.read_text())
        value["checks"] = []
        path.write_text(json.dumps(value))
        self.assertIn("stale", self.cli("check", passed=False)["error"])

    def test_failed_check_receipt_is_not_success(self) -> None:
        self.prepare()
        path = self.project / "config.json"
        value = json.loads(path.read_text())
        value["checks"][0]["argv"] = [sys.executable, "-c", "raise SystemExit(3)"]
        path.write_text(json.dumps(value))
        for _ in range(3):
            self.cli("advance")
        result = self.cli("check", passed=False)
        self.assertFalse(result["receipts"]["check"]["passed"])

    def test_eval_detects_committed_out_of_scope_edits(self) -> None:
        self.build()
        runner = self.base / "runner.py"
        runner.write_text(
            "import subprocess,pathlib; pathlib.Path('outside.txt').write_text('stray'); subprocess.run(['git','add','-A'],check=True); subprocess.run(['git','-c','user.name=fixture','-c','user.email=f@local','commit','-qm','stray'],check=True)"
        )
        result = self.cli("eval", passed=False)
        self.assertIn("outside.txt", result["receipts"]["eval"]["results"][0]["stray"])

    def test_eval_rejects_historical_parent_symlink(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "AGENTS.md").write_text("preserve")
        (self.cwd / "agent").symlink_to(outside, target_is_directory=True)
        self.commit()
        historical = self.git("rev-parse", "HEAD")
        (self.cwd / "agent").unlink()
        (self.cwd / "agent").mkdir()
        (self.cwd / "agent/AGENTS.md").write_text("current config")
        self.prepare()
        path = self.project / "config.json"
        value = json.loads(path.read_text())
        value["agentFiles"] = ["agent/AGENTS.md"]
        path.write_text(json.dumps(value))
        self.suite_value[0]["from"] = historical
        self.suite.write_text(json.dumps(self.suite_value))
        for _ in range(3):
            self.cli("advance")
        self.cli("eval", passed=False)
        self.assertEqual((outside / "AGENTS.md").read_text(), "preserve")

    def test_guard_checks_patch_move_destination(self) -> None:
        self.prepare()
        self.cli(
            "guard",
            {"tool": "apply_patch", "input": {"command": "*** Update File: HANDOFF.md\n*** Move to: code.txt\n"}},
            passed=False,
        )

    def test_eval_start_failure_invalidates_older_receipt(self) -> None:
        self.build()
        self.cli("eval")
        (self.base / "runner.py").unlink()
        self.cli("eval", passed=False)
        self.assertFalse(self.cli("status")["receipts"]["eval"]["passed"])

    def test_eval_rejects_ignored_out_of_scope_writes(self) -> None:
        (self.cwd / ".gitignore").write_text("private/\n")
        self.commit()
        self.suite_value[0]["from"] = self.git("rev-parse", "HEAD")
        self.suite.write_text(json.dumps(self.suite_value))
        self.build()
        (self.base / "runner.py").write_text(
            "import pathlib; pathlib.Path('code.txt').write_text('accepted\\n'); pathlib.Path('private').mkdir(); pathlib.Path('private/secret.txt').write_text('stray')"
        )
        result = self.cli("eval", passed=False)
        self.assertIn("private/secret.txt", result["receipts"]["eval"]["results"][0]["stray"])

    def test_important_review_finding_blocks_progress(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        self.adapter.write_text(self.adapter.read_text().replace("'important':0", "'important':1"))
        self.cli("review", passed=False)
        self.cli("advance", passed=False)

    def test_review_requires_unchecked_work_disclosure(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        adapter = self.adapter.read_text()
        for bad in ("", ",'notChecked':'hardware'", ",'notChecked':[None]", ",'notChecked':[' ']"):
            with self.subTest(disclosure=bad):
                self.adapter.write_text(adapter.replace(",'notChecked':[]", bad))
                review = self.cli("review", passed=False)["receipts"]["review"]
                self.assertFalse(review["passed"])
                self.assertIn("notChecked", review["reason"])
                self.cli("advance", passed=False)
        self.adapter.write_text(adapter.replace("'notChecked':[]", "'notChecked':['Hardware validation']"))
        review = self.cli("review")["receipts"]["review"]
        self.assertEqual(["Hardware validation"], review["results"]["notChecked"])
        self.assertEqual("deploy", self.cli("advance")["stage"])

    def test_legacy_review_receipt_cannot_advance_or_deploy(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        reviewed = self.cli("review")
        approved = self.cli("advance")
        deployed = self.cli("deploy")
        (self.base / "released").unlink()
        for action, state in (("advance", reviewed), ("deploy", approved), ("advance", deployed)):
            with self.subTest(stage=state["stage"], action=action):
                state["receipts"]["review"]["results"].pop("notChecked")
                (self.record / "state.json").write_text(json.dumps(state))
                denied = self.cli(action, passed=False)
                self.assertIn("unchecked work disclosure", denied["error"])
                self.assertEqual(state["stage"], self.cli("status")["stage"])
                self.assertFalse((self.base / "released").exists())
        self.assertEqual("review", self.cli("rewind", {"stage": "review"})["stage"])
        self.cli("check")
        self.cli("eval")
        self.cli("review")
        self.cli("advance")
        self.assertTrue(self.cli("deploy")["receipts"]["deploy"]["passed"])

    def ci_eval(self, config_file: str | None = None, *, cwd: Path | None = None) -> tuple[int, dict]:
        output = self.base / "ci-eval-report.json"
        output.unlink(missing_ok=True)
        env = self.env.copy()
        if config_file is not None:
            env["SDLC_CONFIG_FILE"] = config_file
        result = subprocess.run(
            [sys.executable, str(SCRIPT.with_name("ci_eval.py")), str(cwd or self.cwd), "--output", str(output)],
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
        )
        self.assertTrue(output.is_file(), result.stderr)
        report = json.loads(output.read_text())
        self.assertEqual(report, json.loads(result.stdout))
        return result.returncode, report

    def test_ci_evaluation_uses_external_config_without_creating_task(self) -> None:
        external = self.base / "ci-config.json"
        external.write_text(json.dumps({"version": 1, "agentFiles": [], "evalSuite": str(self.suite)}))
        subdir = self.cwd / "subdir"
        subdir.mkdir()
        code, report = self.ci_eval(str(external), cwd=subdir)
        self.assertEqual(0, code, report)
        self.assertTrue(report["cases"][0]["passed"])
        self.assertFalse(self.home.exists())
        self.assertEqual("before\n", (self.cwd / "code.txt").read_text())

    def test_ci_evaluation_rejects_relative_and_checkout_configs(self) -> None:
        inside = self.cwd / "ci-config.json"
        inside.write_text(json.dumps({"version": 1, "agentFiles": [], "evalSuite": str(self.suite)}))
        alias = self.base / "ci-config-alias.json"
        alias.symlink_to(inside)
        for invalid in (inside.name, str(inside), str(alias)):
            with self.subTest(config=invalid):
                code, report = self.ci_eval(invalid)
                self.assertNotEqual(0, code)
                self.assertFalse(report["passed"])
                self.assertIn("absolute path outside the agent workspace", report["error"])

    def test_ci_evaluation_requires_managed_config(self) -> None:
        local = self.cwd / ".sdlc" / "config.json"
        local.parent.mkdir()
        local.write_text(json.dumps({"version": 1, "agentFiles": [], "evalSuite": str(self.suite)}))
        self.home.mkdir()
        code, report = self.ci_eval()
        self.assertNotEqual(0, code)
        self.assertIn("SDLC_CONFIG_FILE", report["error"])
        self.assertFalse((self.home / "projects").exists())

    def test_ci_evaluation_uses_existing_global_config(self) -> None:
        self.prepare()
        code, report = self.ci_eval()
        self.assertEqual(0, code, report)
        self.assertTrue(report["cases"][0]["passed"])
        code, report = self.ci_eval(str(self.base / "missing-config.json"))
        self.assertNotEqual(0, code)
        self.assertIn("SDLC_CONFIG_FILE", report["error"])

    def test_ci_evaluation_rejects_global_config_inside_checkout(self) -> None:
        self.home = self.cwd / "workspace-sdlc"
        self.env["SDLC_HOME"] = str(self.home)
        self.prepare()
        code, report = self.ci_eval()
        self.assertNotEqual(0, code)
        self.assertIn("Managed SDLC configuration must be outside the agent workspace", report["error"])

    def test_ci_workflow_uses_managed_config_and_tracks_skill_and_evaluation_changes(self) -> None:
        workflow = yaml.load((ASSETS / "agent-evals.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual("/managed/sdlc/config.json", workflow["jobs"]["evaluate"]["env"]["SDLC_CONFIG_FILE"])
        self.assertIn("plugins/sdlc/**", workflow["on"]["pull_request"]["paths"])
        self.assertIn("evals/**", workflow["on"]["pull_request"]["paths"])

    def test_unhealthy_release_rolls_back_and_stays_failed(self) -> None:
        self.deploy_stage()
        (self.base / "unhealthy").write_text("failure")
        result = self.cli("deploy", {"environment": "staging"}, passed=False)
        self.assertEqual(result["receipts"]["deploy"]["rollbackExit"], 0)
        self.assertTrue((self.base / "rolled-back").exists())
        self.cli("advance", passed=False)

    def test_status_start_error_rolls_back_and_clears_old_success(self) -> None:
        self.deploy_stage()
        self.cli("deploy")
        self.status_adapter.unlink()
        result = self.cli("deploy", passed=False)
        self.assertFalse(result["receipts"]["deploy"]["passed"])
        self.assertTrue((self.base / "rolled-back").exists())
        self.cli("advance", passed=False)

    def test_approval_race_cannot_release_new_revision(self) -> None:
        self.deploy_stage()
        script = self.adapter.read_text()
        script = script.replace(
            "if kind=='approve':",
            "if kind=='approve':\n if request['stage']=='deploy':\n  import subprocess\n  pathlib.Path('code.txt').write_text('racing change')\n  subprocess.run(['git','add','code.txt'],check=True)\n  subprocess.run(['git','-c','user.name=Other','-c','user.email=other@local','commit','-qm','racing change'],check=True,stdout=sys.stderr)",
        )
        self.adapter.write_text(script)
        self.cli("deploy", {"environment": "production"}, passed=False)
        self.assertFalse((self.base / "released").exists())
        self.assertFalse(self.cli("status")["receipts"]["deploy"]["passed"])

    def test_failed_rerun_invalidates_downstream_release(self) -> None:
        self.deploy_stage()
        self.cli("deploy")
        (self.base / "runner.py").unlink()
        self.cli("eval", passed=False)
        self.cli("advance", passed=False)
        self.assertNotIn("deploy", self.cli("status")["receipts"])

    def test_status_timeout_rolls_back_and_fails(self) -> None:
        self.policy_value["environments"]["dev"]["timeout"] = 1
        self.policy.write_text(json.dumps(self.policy_value))
        self.deploy_stage()
        self.status_adapter.write_text("#!" + sys.executable + "\nimport time\ntime.sleep(3)\n")
        result = self.cli("deploy", passed=False)
        self.assertFalse(result["receipts"]["deploy"]["passed"])
        self.assertTrue((self.base / "rolled-back").exists())

    def test_metric_creates_deduplicated_new_intent_without_releasing(self) -> None:
        self.prepare()
        values = [1.0] * 24 + [2.0]
        result = self.cli("metric", {"event": "incident-1", "readings": values, "evidence": "hourly fixture"})
        self.assertEqual(result["tier"], 3)
        self.assertFalse(result["actionsExecuted"])
        self.assertTrue((self.project / "inbox/incident-1.md").exists())
        self.assertEqual(result, self.cli("metric", {"event": "incident-1", "readings": values}))
        self.assertFalse((self.base / "released").exists())
        self.cli("metric", {"event": "../escape", "readings": values}, passed=False)

    def test_monitoring_is_stateless_and_needs_no_active_task(self) -> None:
        result = self.cli("metric", {"event": "stateless-incident", "readings": [1] * 24 + [2]})
        self.assertEqual(result["tier"], 3)
        project = next((self.home / "projects").iterdir())
        self.assertEqual([], list(project.glob("tasks/*")))
        self.assertTrue((project / "inbox/stateless-incident.md").exists())

    def test_monitor_workflow_uploads_the_step_inbox(self) -> None:
        job = yaml.safe_load((ASSETS / "metric-monitor.yml").read_text())["jobs"]["monitor"]
        self.assertNotIn("SDLC_HOME", job.get("env", {}))
        monitor = next(step for step in job["steps"] if "run" in step)
        upload = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/upload-artifact@"))
        home = monitor["env"]["SDLC_HOME"]
        self.assertEqual("${{ runner.temp }}/sdlc", home)
        self.assertEqual(f"{home}/projects/*/inbox/", upload["with"]["path"])

    def test_metric_rejects_short_or_nonfinite_readings(self) -> None:
        self.prepare()
        self.cli("metric", {"readings": [1] * 24}, passed=False)
        self.cli("metric", {"readings": [1] * 24 + [float("nan")]}, passed=False)

    def test_native_edit_guard_requires_plan_and_allows_artifacts(self) -> None:
        self.prepare()
        self.cli("guard", {"tool": "write", "input": {"path": "code.txt"}}, passed=False)
        self.cli("guard", {"tool": "write", "input": {"path": "SPEC.md"}}, passed=False)
        self.cli("guard", {"tool": "mcp__prod__release", "input": {}}, passed=False)
        for _ in range(3):
            self.cli("advance")
        self.cli("guard", {"tool": "edit", "input": {"path": "code.txt"}})

    def test_handoff_checkpoint_does_not_rewrite_plan_or_invalidate_checks(self) -> None:
        self.build()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        plan = (self.record / "PLAN.md").read_text()
        state = self.cli("status")
        handoff = self.record / "HANDOFF.md"
        handoff.write_text(
            handoff.read_text().replace(
                "In progress: artifacts reviewed.", "In progress: PLAN.md step 2; fixture check passed."
            )
        )
        advanced = self.cli("advance")
        self.assertEqual(advanced["stage"], "review")
        self.assertEqual((self.record / "PLAN.md").read_text(), plan)
        self.assertEqual(advanced["approvals"]["plan"], state["approvals"]["plan"])
        self.assertEqual(advanced["receipts"]["check"], state["receipts"]["check"])

    def test_handoff_missing_or_oversized_fails(self) -> None:
        self.prepare()
        self.set_doc("HANDOFF.md", (self.record / "HANDOFF.md").read_text() + "\n" * 200)
        self.cli("handoff", passed=False)

    def test_codex_native_hook_protocol_denies_unapproved_patch(self) -> None:
        hook = SCRIPT.parents[3] / "hooks/record.py"
        if not hook.exists():
            self.skipTest("Codex adapter belongs to the Codex package")
        self.prepare()
        self.cli("status")
        payload = {
            "hook_event_name": "PreToolUse",
            "cwd": str(self.cwd),
            "tool_name": "apply_patch",
            "tool_input": {"command": "*** Update File: HANDOFF.md\n*** Move to: code.txt\n"},
        }
        result = subprocess.run(
            [sys.executable, str(hook)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=10,
            env=self.env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("hookSpecificOutput", json.loads(result.stdout), result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_real_host_runner_preserves_prompt_and_current_configuration(self) -> None:
        fake = self.base / "bin"
        fake.mkdir()
        capture = self.base / "host-input.json"
        executable = fake / "codex"
        executable.write_text(
            "#!"
            + sys.executable
            + "\nimport json,sys,pathlib\npathlib.Path("
            + repr(str(capture))
            + ').write_text(json.dumps({"argv":sys.argv[1:],"prompt":sys.stdin.read()}))\n'
        )
        executable.chmod(0o700)
        env = {**self.env, "PATH": str(fake) + os.pathsep + os.environ["PATH"]}
        result = subprocess.run(
            [sys.executable, str(SCRIPT.with_name("run_agent.py")), "codex"],
            input=json.dumps({"cwd": str(self.cwd), "prompt": "Original eval task"}),
            env=env,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        invocation = json.loads(capture.read_text())
        self.assertEqual(invocation["prompt"], "Original eval task")
        self.assertIn("workspace-write", invocation["argv"])
        self.assertNotIn("--dangerously-bypass-hook-trust", invocation["argv"])

    def test_github_adapter_requires_current_independent_role_approval(self) -> None:
        self.build()
        fake = self.base / "bin"
        fake.mkdir()
        head = self.git("rev-parse", "HEAD")
        pr = {"head": {"sha": head}, "state": "open", "user": {"login": "author"}}
        reviews = [
            [
                {
                    "id": 1,
                    "state": "APPROVED",
                    "commit_id": head,
                    "html_url": "https://github.example/review/1",
                    "user": {"login": "reviewer"},
                }
            ]
        ]
        executable = fake / "gh"
        executable.write_text(
            "#!"
            + sys.executable
            + "\nimport json,sys\nprint(json.dumps("
            + repr(reviews)
            + ' if sys.argv[-1].endswith("/reviews") else '
            + repr(pr)
            + "))\n"
        )
        executable.chmod(0o700)
        roles = self.base / "roles.json"
        roles.write_text(json.dumps({"code-owner": ["reviewer"]}))
        request = {
            "task": "fixture",
            "stage": "review",
            "role": "code-owner",
            "digest": self.cli("status")["currentDigest"],
        }
        command = [
            sys.executable,
            str(SCRIPT.with_name("github_approval.py")),
            "--repo",
            "owner/repo",
            "--pr",
            "1",
            "--roles",
            str(roles),
        ]
        result = subprocess.run(
            command,
            cwd=self.cwd,
            input=json.dumps(request),
            env={**self.env, "PATH": str(fake) + os.pathsep + os.environ["PATH"]},
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["approver"], "reviewer")
        roles.write_text(json.dumps({"code-owner": ["author"]}))
        denied = subprocess.run(
            command,
            cwd=self.cwd,
            input=json.dumps(request),
            env={**self.env, "PATH": str(fake) + os.pathsep + os.environ["PATH"]},
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(denied.returncode, 0)

    def test_symlinked_global_home_does_not_write_outside(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        symlink_home = self.base / "symlink-home"
        symlink_home.symlink_to(outside, target_is_directory=True)
        self.env["SDLC_HOME"] = str(symlink_home)
        self.cli("init", passed=False)
        self.assertEqual(list(outside.iterdir()), [])

    def linked_worktree(self, name: str) -> Path:
        path = self.base / name
        self.git("worktree", "add", "-b", name, str(path))
        self.assertTrue((path / ".git").is_file())
        return path

    def test_shared_records_capture_method_provenance_without_methods_directory(self) -> None:
        state = self.cli("init", {"task": "provenance"})
        self.assertIn("method", state)
        self.assertEqual("codex:sdlc", state["method"]["name"])
        self.assertEqual(
            json.loads((SCRIPT.parents[3] / ".codex-plugin/plugin.json").read_text())["version"],
            state["method"]["version"],
        )
        self.assertEqual(str(SCRIPT.parents[1]), state["method"]["source"])
        self.assertRegex(state["method"]["digest"], r"^[0-9a-f]{64}$")
        self.assertFalse((self.home / "methods").exists())
        record = Path(state["globalRecord"])
        self.assertTrue(record.is_relative_to(self.home / "projects"))
        saved = json.loads((record / "task.json").read_text())
        self.assertEqual(state["method"], saved["method"])

    def test_review_policy_is_referenced_by_digest_and_not_duplicated_per_task(self) -> None:
        self.adapter.write_text("""import json,sys,pathlib
request=json.load(sys.stdin)
kind=sys.argv[1]
if kind=='approve':
 print(json.dumps({**request,'approved':True,'approver':'independent human fixture','reference':'PR-123'}))
elif kind=='review':
 print(json.dumps({'digest':request['digest'],'passes':request['passes'],'important':0,'findings':[{'severity':'nit','title':'Sensitive finding detail'}],'notChecked':[],'reference':'https://github.example/pull/123#pullrequestreview-9','fixes':['commit:deadbeef']}))
elif kind=='status': print('{"healthy":true}')
else:
 pathlib.Path(sys.argv[2]).write_text(kind)
 print('{}')
""")
        self.deploy_stage()
        self.cli("deploy", {"environment": "production"})
        self.cli("advance")
        archived = self.cli("archive")
        archive_dir = Path(archived["archived"])
        self.assertFalse((archive_dir / "REVIEW.md").exists())
        self.assertTrue((self.project / "REVIEW.md").is_file())
        archived_state = json.loads((archive_dir / "state.json").read_text())
        expected_policy = hashlib.sha256(
            json.dumps((ASSETS / "REVIEW.md").read_text(), sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        self.assertEqual({"source": "REVIEW.md", "digest": expected_policy}, archived_state["reviewPolicy"])
        self.assertEqual(
            "https://github.example/pull/123#pullrequestreview-9", archived_state["receipts"]["review"]["reference"]
        )
        self.assertEqual(["commit:deadbeef"], archived_state["receipts"]["review"]["fixes"])
        record = Path(archived_state["globalRecord"])
        self.assertFalse((record / "REVIEW.md").exists())
        saved = json.loads((record / "task.json").read_text())
        self.assertEqual(archived_state["reviewPolicy"], saved["reviewPolicy"])
        self.assertEqual(expected_policy, saved["reviewedPolicy"]["digest"])
        self.assertEqual(
            "https://github.example/pull/123#pullrequestreview-9", saved["references"]["review"]["reference"]
        )
        self.assertEqual(["commit:deadbeef"], saved["references"]["review"]["fixes"])
        self.assertEqual("PR-123", saved["references"]["approvals"]["review"]["reference"])

    def test_global_events_record_metadata_and_source_references_without_transcripts(self) -> None:
        self.env.update(
            {"SDLC_AGENT": "pi", "SDLC_SESSION_ID": "session-alpha", "SDLC_SESSION_FILE": "/sessions/alpha.jsonl"}
        )
        self.adapter.write_text("""import json,sys,pathlib
request=json.load(sys.stdin)
kind=sys.argv[1]
if kind=='approve':
 print(json.dumps({**request,'approved':True,'approver':'independent human fixture','reference':'PR-789'}))
elif kind=='review':
 print(json.dumps({'digest':request['digest'],'passes':request['passes'],'important':0,'findings':[{'severity':'nit','title':'PRIVATE_REVIEW_FINDING_TEXT'}],'notChecked':['PRIVATE_UNCHECKED_WORK_TEXT'],'reference':'PR-789#review-2','fixes':['commit:abc123']}))
elif kind=='status': print('{"healthy":true}')
else:
 pathlib.Path(sys.argv[2]).write_text(kind)
 print('{}')
""")
        initial = self.cli("init", {"task": "events-task"})
        self.project = self.home / "projects" / initial["project"]
        self.record = Path(initial["globalRecord"])
        self.set_doc(
            "INTENT.md",
            "# Intent: Example\nAuthor: A. User. Status: draft.\n\n"
            + "\n\n".join(
                "## " + s + "\nPRIVATE_INTENT_PROSE_42."
                for s in ["Problem", "Proposed outcome", "Affected users and systems", "Constraints", "Open questions"]
            )
            + "\n\n<!-- intent:event:1 -->\n<details>\n<summary>User request 1 — 2026-11-09T00:00:00Z</summary>\n\n> PRIVATE_RAW_USER_PROMPT_99\n\n</details>\n",
        )
        self.set_doc(
            "HANDOFF.md",
            (ASSETS / "HANDOFF.md")
            .read_text()
            .replace(
                "No task progress has been recorded. The task outcome is unknown.",
                "In progress: PRIVATE_HANDOFF_STATE_88.",
            )
            .replace("Not assessed.", "No known blocker."),
        )
        self.set_doc("SPEC.md", (ASSETS / "SPEC.md").read_text().replace("[REQUIRED]", "PRIVATE_SPEC_BODY_77."))
        self.set_doc("PLAN.md", (ASSETS / "PLAN.md").read_text().replace("[REQUIRED]", "PRIVATE_PLAN_STEP_66."))
        self.set_policy(ASSETS / "REVIEW.md")
        config = {
            "version": 1,
            "checks": [{"name": "fixture", "argv": [sys.executable, "-c", 'print("PRIVATE_CHECK_STDOUT_55")']}],
            "agentFiles": [],
            "evalSuite": str(self.suite),
        }
        (self.project / "config.json").write_text(json.dumps(config))
        for _ in range(3):
            self.cli("advance")
        self.commit()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        self.cli("review")
        self.cli("advance")
        self.cli("deploy", {"environment": "production"})
        self.cli("advance")
        archived = self.cli("archive")
        record = Path(archived["globalRecord"])
        events_file = record / "events.jsonl"
        self.assertTrue(events_file.is_file())
        raw_store = "\n".join(
            path.read_text() for path in (record / "events.jsonl", record / "task.json") if path.is_file()
        )
        for secret in ("PRIVATE_CHECK_STDOUT_55", "PRIVATE_REVIEW_FINDING_TEXT", "PRIVATE_UNCHECKED_WORK_TEXT"):
            self.assertNotIn(secret, raw_store)
        events = [json.loads(line) for line in events_file.read_text().splitlines()]
        self.assertEqual(
            [
                "init",
                "advance",
                "advance",
                "advance",
                "advance",
                "check",
                "eval",
                "advance",
                "review",
                "advance",
                "deploy",
                "advance",
                "archive",
            ],
            [event["action"] for event in events],
        )
        self.assertTrue(
            all(
                event["actor"] == {"agent": "pi", "session": "session-alpha", "source": "/sessions/alpha.jsonl"}
                for event in events
            )
        )
        self.assertTrue(
            all(
                "INTENT.md" in event["artifacts"] and re.fullmatch(r"[0-9a-f]{64}", event["artifacts"]["INTENT.md"])
                for event in events
            )
        )
        review_event = next(event for event in events if event["action"] == "review")
        self.assertEqual("PR-789#review-2", review_event["references"]["review"]["reference"])
        self.assertEqual(["commit:abc123"], review_event["references"]["review"]["fixes"])
        self.assertEqual(review_event["reviewPolicy"], json.loads((record / "task.json").read_text())["reviewPolicy"])
        self.assertEqual("intent", events[1]["fromStage"])
        self.assertEqual("design", events[1]["stage"])

    def test_global_records_group_linked_worktrees_preserve_repeated_task_names_and_reject_symlinks(self) -> None:
        first = self.cli("init", {"task": "same-name"})
        self.record = Path(first["globalRecord"])
        self.set_doc(
            "HANDOFF.md",
            (ASSETS / "HANDOFF.md")
            .read_text()
            .replace("No task progress has been recorded. The task outcome is unknown.", "Done.")
            .replace("Not assessed.", "None."),
        )
        worktree = self.linked_worktree("linked-global")
        second = self.cli("init", {"task": "same-name"}, cwd=worktree)
        first_record = Path(first["globalRecord"])
        second_record = Path(second["globalRecord"])
        self.assertEqual(first_record.parent, second_record.parent)
        self.assertNotEqual(first_record, second_record)
        self.assertTrue((first_record / "task.json").is_file())
        self.assertTrue((second_record / "task.json").is_file())
        outside = self.base / "outside-home"
        outside.mkdir()
        symlink_home = self.base / "symlink-home"
        symlink_home.symlink_to(outside, target_is_directory=True)
        for record in (first_record, second_record):
            (record / "INTENT.md").write_text(
                "# Intent: Example\nAuthor: A. User. Status: draft.\n\n"
                + "\n\n".join(
                    "## " + s + "\nRequirement."
                    for s in [
                        "Problem",
                        "Proposed outcome",
                        "Affected users and systems",
                        "Constraints",
                        "Open questions",
                    ]
                )
                + "\n"
            )
            (record / "HANDOFF.md").write_text(
                (ASSETS / "HANDOFF.md")
                .read_text()
                .replace("No task progress has been recorded. The task outcome is unknown.", "Done.")
                .replace("Not assessed.", "None.")
            )
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda path: self.cli("advance", cwd=path), [self.cwd, worktree]))
        self.assertEqual(2, len((first_record / "events.jsonl").read_text().splitlines()))
        self.assertEqual(2, len((second_record / "events.jsonl").read_text().splitlines()))
        absent_home = self.base / "absent-home"
        self.env["SDLC_HOME"] = str(absent_home)
        self.cli("status", {"recordId": first["recordId"]}, passed=False)
        self.assertFalse(absent_home.exists())
        self.env["SDLC_HOME"] = str(symlink_home)
        self.cli("status", passed=False)
        self.cli("init", {"task": "blocked-by-symlink"}, cwd=self.linked_worktree("symlink-check"), passed=False)
        self.assertEqual([], list(outside.iterdir()))
        self.env["SDLC_HOME"] = str(self.home)
        fallback = self.linked_worktree("template-policy")
        self.cwd = fallback
        self.prepare()
        for _ in range(3):
            self.cli("advance")
        self.commit()
        self.cli("advance")
        self.cli("check")
        self.cli("eval")
        self.cli("advance")
        reviewed = self.cli("review")
        expected_template = hashlib.sha256(
            json.dumps((ASSETS / "REVIEW.md").read_text(), sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        self.assertEqual({"source": "REVIEW.md", "digest": expected_template}, reviewed["receipts"]["review"]["policy"])
        saved = json.loads((Path(reviewed["globalRecord"]) / "task.json").read_text())
        self.assertEqual(expected_template, saved["reviewedPolicy"]["digest"])


if __name__ == "__main__":
    unittest.main()
