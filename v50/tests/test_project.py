from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import jsonschema
except ImportError:
    jsonschema = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import project  # noqa: E402


class ProjectFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        skills = self.root / ".agents" / "skills"
        for name in project.V50_SKILLS:
            folder = skills / name
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: Fixture skill for testing orchestration.\n---\n",
                encoding="utf-8",
            )
        (self.root / "README.md").write_text("# Fixture Roblox project\n", encoding="utf-8")
        self.plan = project.create_plan(
            self.root,
            "Implement persistent player checkpoints with DataStore saving, tests, and Studio verification.",
        )

    def tearDown(self):
        self.temp.cleanup()

    def evidence(self, name="evidence.json"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"result":"test evidence"}\n', encoding="utf-8")
        return path.relative_to(self.root).as_posix()


class AnalysisTests(ProjectFixture):
    def test_detects_rojo_and_luau_signals(self):
        (self.root / "default.project.json").write_text(
            json.dumps({"name": "Fixture", "tree": {"$className": "DataModel"}}),
            encoding="utf-8",
        )
        source = self.root / "src" / "ServerScriptService"
        source.mkdir(parents=True)
        (source / "Save.server.luau").write_text(
            "local DataStoreService = game:GetService('DataStoreService')\n"
            "local RemoteEvent = Instance.new('RemoteEvent')\n"
            "local TeleportService = game:GetService('TeleportService')\n",
            encoding="utf-8",
        )
        report = project.analyze_project(self.root)
        self.assertTrue(report["project"]["looks_like_roblox"])
        self.assertTrue(report["project"]["rojo_manifest_valid_shape"])
        self.assertEqual(1, report["inventory"]["luau_files"])
        self.assertGreater(report["signals"]["data_stores"], 0)
        self.assertGreater(report["signals"]["remote_events"], 0)
        self.assertGreater(report["signals"]["teleports"], 0)
        self.assertFalse(report["coverage"]["studio_test_executed"])

    def test_reports_invalid_rojo_manifest(self):
        (self.root / "default.project.json").write_text('{"name":"Bad","tree":[]}', encoding="utf-8")
        report = project.analyze_project(self.root)
        self.assertFalse(report["project"]["rojo_manifest_valid_shape"])
        self.assertIn("INVALID_ROJO_PROJECT_JSON", {item["code"] for item in report["findings"]})

    def test_detects_potential_secret_filename_without_reading_content(self):
        secret = self.root / ".env"
        secret.write_text("PRIVATE_TOKEN=should-never-appear-in-report\n", encoding="utf-8")
        report = project.analyze_project(self.root)
        self.assertIn(".env", report["potential_secret_files_not_read"])
        serialized = json.dumps(report)
        self.assertNotIn("should-never-appear-in-report", serialized)

    def test_reports_non_roblox_directory(self):
        report = project.analyze_project(self.root)
        self.assertFalse(report["project"]["looks_like_roblox"])
        self.assertIn("NO_ROBLOX_PROJECT_MARKER", {item["code"] for item in report["findings"]})

    def test_skips_oversized_scripts(self):
        source = self.root / "TooLarge.server.lua"
        source.write_text("x" * (project.MAX_SCRIPT_BYTES + 10), encoding="utf-8")
        report = project.analyze_project(self.root)
        self.assertIn("TooLarge.server.lua", report["oversized_scripts_not_read"])
        self.assertEqual(0, report["signals"].get("data_stores", 0))

    def test_respects_file_count_limit(self):
        for index in range(project.MAX_FILES + 3):
            (self.root / f"file-{index:05d}.txt").touch()
        report = project.analyze_project(self.root)
        self.assertLessEqual(report["inventory"]["files_seen"], project.MAX_FILES)
        self.assertTrue(report["scan_limits"]["truncated_or_limited"])


class PlanValidationTests(ProjectFixture):
    def test_generated_plan_is_valid(self):
        self.assertEqual([], project.validate_plan(self.plan, self.root))

    def test_generated_plan_uses_deterministic_router(self):
        self.assertEqual("deterministic-keyword-and-installed-skill-match", self.plan["routing"]["method"])
        self.assertIn("persistence", self.plan["routing"]["categories"])

    def test_generated_plan_has_five_linked_stages(self):
        self.assertEqual(
            ["reconnaissance", "decomposition", "implementation", "verification", "handoff"],
            [task["task_id"] for task in self.plan["tasks"]],
        )
        for index, task in enumerate(self.plan["tasks"]):
            self.assertEqual([] if index == 0 else [self.plan["tasks"][index - 1]["task_id"]], task["depends_on"])

    def test_generated_skill_lists_are_unique(self):
        for task in self.plan["tasks"]:
            self.assertEqual(len(task["suggested_skills"]), len(set(task["suggested_skills"])))

    def test_built_in_skills_are_allowed_for_an_external_project(self):
        plain = self.root / "empty-project"
        plain.mkdir()
        for name in project.V50_SKILLS:
            pass
        plan = project.create_plan(plain, "Build a Roblox UI menu.")
        self.assertEqual([], project.validate_plan(plan, plain))

    def test_rejects_duplicate_task_ids(self):
        self.plan["tasks"][1]["task_id"] = "reconnaissance"
        self.assertTrue(any("Duplicate task_id" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_unknown_dependencies(self):
        self.plan["tasks"][1]["depends_on"] = ["does-not-exist"]
        self.assertTrue(any("unknown task" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_dependency_cycles(self):
        self.plan["tasks"][0]["depends_on"] = ["handoff"]
        self.assertTrue(any("dependency cycle" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_unknown_skill(self):
        self.plan["tasks"][0]["suggested_skills"].append("not-installed")
        self.assertTrue(any("not installed or built into V50" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_secret_fields(self):
        self.plan["routing"]["api_key"] = "never-store"
        self.assertTrue(any("must not contain credentials" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_automatic_code_execution(self):
        self.plan["execution_policy"]["automatic_code_execution"] = True
        self.assertTrue(any("automatic_code_execution must be false" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_unreviewed_release_policy(self):
        self.plan["execution_policy"]["human_review_required_for_scope_and_release"] = False
        self.assertTrue(any("Human review must be required" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_unknown_top_level_field(self):
        self.plan["production_publish_now"] = True
        self.assertTrue(any("Unsupported plan fields" in item for item in project.validate_plan(self.plan, self.root)))

    def test_rejects_non_planned_initial_task_state(self):
        self.plan["tasks"][0]["status"] = "completed"
        self.assertTrue(any(".status must be planned" in item for item in project.validate_plan(self.plan, self.root)))

    def test_schema_accepts_example(self):
        if jsonschema is None:
            self.skipTest("jsonschema not installed")
        sample = json.loads((ROOT / "examples" / "orchestration-plan.example.json").read_text(encoding="utf-8"))
        schema = json.loads((ROOT / "schemas" / "orchestration-plan.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(sample, schema)

    def test_path_guard_rejects_traversal_and_windows_paths(self):
        for path in ("../secret", "a/../../b", "C:/private", "/etc/passwd", "folder\\..\\escape"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                project.safe_path(self.root, path)

    def test_duplicate_json_keys_are_rejected(self):
        (self.root / "duplicate.json").write_text('{"key":1,"key":2}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            project.load_json(self.root, "duplicate.json")

    def test_rejects_oversized_json(self):
        path = self.root / "large.json"
        path.write_text(" " * (project.MAX_JSON_BYTES + 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "safety limit"):
            project.load_json(self.root, "large.json")


class CheckpointTests(ProjectFixture):
    def _advance_to(self, task_id):
        task_map = {item["task_id"]: item for item in self.plan["tasks"]}
        for dependency in task_map[task_id]["depends_on"]:
            if dependency not in self._completed:
                self._advance_to(dependency)
        self._completed.add(task_id)
        self.evidence(task_id + ".evidence.json")
        project.record_checkpoint(self.root, self.plan, "reports/journal.json", task_id, "in_progress", "Starting task.", [])
        project.record_checkpoint(
            self.root, self.plan, "reports/journal.json", task_id, "completed",
            "Task verified.", [task_id + ".evidence.json"],
        )

    def setUp(self):
        super().setUp()
        self._completed = set()

    def test_checkpoint_requires_dependencies_completed(self):
        with self.assertRaisesRegex(ValueError, "dependencies must be completed first"):
            project.record_checkpoint(self.root, self.plan, "journal.json", "implementation", "in_progress", "", [])

    def test_completion_requires_existing_evidence(self):
        project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "", [])
        with self.assertRaisesRegex(ValueError, "requires at least one existing evidence file"):
            project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "completed", "", [])

    def test_checkpoint_records_and_loads_journal(self):
        self.evidence("proof.json")
        result = project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "Started.", [])
        self.assertTrue(result["recorded"])
        journal = project._load_journal(self.root, "journal.json", project._plan_fingerprint(self.plan))
        self.assertEqual("in_progress", journal["events"][0]["status"])

    def test_duplicate_event_id_is_idempotent(self):
        args = (self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "Start", [])
        first = project.record_checkpoint(*args, event_id="same-event-id")
        second = project.record_checkpoint(*args, event_id="same-event-id")
        self.assertTrue(first["recorded"])
        self.assertTrue(second["duplicate"])
        journal = project._load_journal(self.root, "journal.json", project._plan_fingerprint(self.plan))
        self.assertEqual(1, len(journal["events"]))

    def test_duplicate_event_id_with_different_content_fails(self):
        project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "Start", [], event_id="same-event-id")
        with self.assertRaisesRegex(ValueError, "different checkpoint data"):
            project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "blocked", "Other", [], event_id="same-event-id")

    def test_plan_fingerprint_prevents_journal_reuse(self):
        project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "", [])
        changed = copy.deepcopy(self.plan)
        changed["request"] = "A different request that changes the plan."
        with self.assertRaisesRegex(ValueError, "different plan fingerprint"):
            project._load_journal(self.root, "journal.json", project._plan_fingerprint(changed))

    def test_completed_task_cannot_be_reopened(self):
        self._advance_to("reconnaissance")
        with self.assertRaisesRegex(ValueError, "Invalid checkpoint transition"):
            project.record_checkpoint(self.root, self.plan, "reports/journal.json", "reconnaissance", "in_progress", "Restart", [])

    def test_blocked_task_can_be_resumed(self):
        project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "blocked", "Need input", [])
        result = project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "Resuming after review", [])
        self.assertTrue(result["recorded"])
        self.assertEqual("in_progress", result["event"]["status"])

    def test_evidence_path_must_exist_under_project(self):
        project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "in_progress", "Start", [])
        with self.assertRaisesRegex(ValueError, "Unsafe relative path"):
            project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "completed", "", ["../secret.txt"])

    def test_report_starts_not_started(self):
        report = project.build_report(self.root, self.plan, None)
        self.assertEqual("not_started", report["status"])
        self.assertEqual(5, len(report["pending_tasks"]))

    def test_report_tracks_completed_task_and_evidence(self):
        self._advance_to("reconnaissance")
        report = project.build_report(self.root, self.plan, "reports/journal.json")
        self.assertEqual("in_progress", report["status"])
        self.assertEqual("completed", report["tasks"][0]["status"])

    def test_all_completed_tasks_reach_human_review_only(self):
        self._advance_to("handoff")
        report = project.build_report(self.root, self.plan, "reports/journal.json")
        self.assertEqual("ready_for_human_release_review", report["status"])
        self.assertFalse(report["external_verification"]["studio_tests_executed"])
        self.assertFalse(report["external_verification"]["place_published"])
        self.assertFalse(report["external_verification"]["human_approval_authenticated"])

    def test_skipped_required_task_blocks_readiness(self):
        project.record_checkpoint(self.root, self.plan, "journal.json", "reconnaissance", "skipped", "Skipped", [])
        report = project.build_report(self.root, self.plan, "journal.json")
        self.assertEqual("blocked", report["status"])
        self.assertIn("reconnaissance", report["skipped_tasks"])

    def test_missing_evidence_after_completion_blocks_report(self):
        self._advance_to("reconnaissance")
        (self.root / "reconnaissance.evidence.json").unlink()
        report = project.build_report(self.root, self.plan, "reports/journal.json")
        self.assertEqual("blocked", report["status"])
        self.assertEqual("reconnaissance.evidence.json", report["missing_evidence"][0]["path"])

    def test_atomic_json_writer_leaves_no_temp_file(self):
        project.write_json(self.root, "reports/output.json", {"ok": True})
        self.assertEqual({"ok": True}, json.loads((self.root / "reports/output.json").read_text(encoding="utf-8")))
        self.assertEqual([], list((self.root / "reports").glob(".project-*.tmp")))


if __name__ == "__main__":
    unittest.main()
