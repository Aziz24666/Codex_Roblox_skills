from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import registry  # noqa: E402
import audit_cumulative_package  # noqa: E402


def skill(name: str, description: str | None = None) -> str:
    return f"---\nname: {name}\ndescription: {description or ('A useful ' + name.replace('-', ' ') + ' workflow.')}\n---\n\n# {name}\n"


class RegistryFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "v51" / "VERSION").parent.mkdir(parents=True)
        (self.root / "v51" / "VERSION").write_text("51.0.0\n", encoding="utf-8")
        (self.root / "tools").mkdir()
        self.project = self.root / "game-project"
        self.project.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def add_skill(self, name: str, content: str | None = None, folder: str = ".agents/skills") -> Path:
        path = self.root / folder / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content or skill(name), encoding="utf-8")
        return path


class DiscoveryTests(RegistryFixture):
    def test_discovers_installed_and_version_source_skills(self):
        self.add_skill("roblox-installed-skill")
        self.add_skill("roblox-version-skill", folder="v49/skills")
        self.add_skill("roblox-legacy-skill", folder="v15/codex-skills")
        result = registry.build_registry(self.root, expected_count=3)
        self.assertTrue(result["complete"])
        self.assertEqual(result["skill_count"], 3)
        self.assertEqual({x["name"] for x in result["skills"]}, {
            "roblox-installed-skill", "roblox-version-skill", "roblox-legacy-skill"
        })

    def test_installed_skill_has_precedence_over_version_source(self):
        installed = self.add_skill("roblox-duplicate-skill", skill("roblox-duplicate-skill", "Installed version."))
        version = self.add_skill("roblox-duplicate-skill", skill("roblox-duplicate-skill", "Older source version."), "v49/skills")
        result = registry.build_registry(self.root, expected_count=1)
        record = result["skills"][0]
        self.assertEqual(record["source_path"], installed.relative_to(self.root).as_posix())
        self.assertEqual(record["alternate_sources"][0]["source_path"], version.relative_to(self.root).as_posix())
        self.assertEqual(len(result["source_conflicts"]), 1)

    def test_registry_reports_partial_without_inventing_missing_skills(self):
        self.add_skill("roblox-one-skill")
        result = registry.build_registry(self.root, expected_count=304)
        self.assertFalse(result["complete"])
        self.assertEqual(result["skill_count"], 1)
        self.assertEqual(result["expected_skill_count"], 304)
        self.assertEqual(result["status"], "partial")

    def test_malformed_skill_is_reported_and_not_counted(self):
        path = self.root / ".agents/skills/roblox-bad-skill/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text("name: roblox-bad-skill\n", encoding="utf-8")
        result = registry.build_registry(self.root, expected_count=1)
        self.assertEqual(result["skill_count"], 0)
        self.assertFalse(result["complete"])
        self.assertTrue(any("front matter" in issue for issue in result["issues"]))

    def test_folder_name_must_match_metadata(self):
        path = self.root / ".agents/skills/roblox-folder/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(skill("roblox-other-name"), encoding="utf-8")
        result = registry.build_registry(self.root, expected_count=1)
        self.assertEqual(result["skill_count"], 0)
        self.assertTrue(result["issues"])

    def test_accepts_matching_release_version_suffix_as_folder_alias(self):
        path = self.root / ".agents/skills/roblox-accessibility-workflow-v36/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(skill("roblox-accessibility-workflow"), encoding="utf-8")
        result = registry.build_registry(self.root, expected_count=1)
        self.assertTrue(result["complete"])
        self.assertEqual(result["skills"][0]["name"], "roblox-accessibility-workflow")
        self.assertEqual(result["skills"][0]["source_version"], 36)
        self.assertTrue(result["skills"][0]["folder_name_alias"])

    def test_rejects_version_suffix_that_conflicts_with_source_directory(self):
        path = self.root / "v37/skills/roblox-versioned-workflow-v36/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(skill("roblox-versioned-workflow"), encoding="utf-8")
        result = registry.build_registry(self.root, expected_count=1)
        self.assertEqual(result["skill_count"], 0)
        self.assertTrue(any("conflicts" in issue for issue in result["issues"]))

    def test_cumulative_audit_accepts_exact_release_suffix_alias(self):
        self.assertTrue(audit_cumulative_package.folder_name_matches_metadata(
            "roblox-accessibility-workflow-v36", "roblox-accessibility-workflow"
        ))

    def test_cumulative_audit_rejects_unrelated_or_zero_version_suffixes(self):
        self.assertFalse(audit_cumulative_package.folder_name_matches_metadata(
            "roblox-other-workflow", "roblox-accessibility-workflow"
        ))
        self.assertFalse(audit_cumulative_package.folder_name_matches_metadata(
            "roblox-accessibility-workflow-v0", "roblox-accessibility-workflow"
        ))

    def test_symlinked_skill_parent_directories_are_not_followed(self):
        source = self.root / "outside" / "roblox-outside-skill" / "SKILL.md"
        source.parent.mkdir(parents=True)
        source.write_text(skill("roblox-outside-skill"), encoding="utf-8")
        linked = self.root / "v99"
        linked.mkdir()
        try:
            (linked / "skills").symlink_to(source.parent.parent, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks are unavailable on this platform")
        result = registry.build_registry(self.root, expected_count=1)
        self.assertEqual(result["skill_count"], 0)
        self.assertEqual(result["skills"], [])

    def test_symlink_skill_files_are_not_followed(self):
        source = self.add_skill("roblox-real-skill")
        target = self.root / ".agents/skills/roblox-linked-skill"
        target.mkdir(parents=True)
        link = target / "SKILL.md"
        try:
            link.symlink_to(source)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks are unavailable on this platform")
        result = registry.build_registry(self.root, expected_count=1)
        self.assertEqual([x["name"] for x in result["skills"]], ["roblox-real-skill"])


class ConfigTests(RegistryFixture):
    def test_default_config_keeps_toolkit_and_project_separate(self):
        config = registry.load_config(self.project)
        self.assertIsNone(config["toolkit_root"])
        self.assertEqual(config["skills_dir"], ".agents/skills")

    def test_rejects_unknown_config_fields(self):
        (self.project / registry.CONFIG_NAME).write_text(
            json.dumps({"schema_version": 1, "mystery": "x"}), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Unknown project configuration"):
            registry.load_config(self.project)

    def test_rejects_path_traversal_in_skills_dir(self):
        (self.project / registry.CONFIG_NAME).write_text(
            json.dumps({"schema_version": 1, "skills_dir": "../outside"}), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Unsafe project-relative path"):
            registry.load_config(self.project)

    def test_rejects_duplicate_json_keys(self):
        (self.project / registry.CONFIG_NAME).write_text(
            '{"schema_version":1,"schema_version":1}', encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            registry.load_config(self.project)

    def test_config_init_refuses_to_overwrite_existing_file(self):
        path = self.project / registry.CONFIG_NAME
        path.write_text('{"schema_version":1}\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            registry.command_config_init(type("Args", (), {"toolkit_root": self.root, "project_root": self.project})())
        self.assertEqual(path.read_text(encoding="utf-8"), '{"schema_version":1}\n')


class InstallTests(RegistryFixture):
    def test_install_creates_skill_and_manifest(self):
        self.add_skill("roblox-first-skill")
        self.add_skill("roblox-second-skill")
        summary = registry.install_skills(self.root, self.project, allow_partial=True, dry_run=False)
        self.assertEqual(summary["skill_count"], 2)
        self.assertTrue((self.project / ".agents/skills/roblox-first-skill/SKILL.md").is_file())
        manifest = json.loads((self.project / registry.MANIFEST_RELATIVE).read_text(encoding="utf-8"))
        self.assertEqual(manifest["managed_skill_count"], 2)

    def test_install_is_idempotent(self):
        self.add_skill("roblox-idempotent-skill")
        first = registry.install_skills(self.root, self.project, allow_partial=True)
        second = registry.install_skills(self.root, self.project, allow_partial=True)
        self.assertEqual(first["operations"][0]["action"], "install")
        self.assertEqual(second["operations"][0]["action"], "unchanged")

    def test_refuses_to_install_through_symlinked_skill_parent(self):
        self.add_skill("roblox-symlink-protected")
        outside = self.root / "outside-skills"
        outside.mkdir()
        link = self.project / ".agents"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks are unavailable on this platform")
        with self.assertRaisesRegex(ValueError, "symlink"):
            registry.install_skills(self.root, self.project, allow_partial=True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_refuses_to_overwrite_unmanaged_project_skill(self):
        self.add_skill("roblox-owned-by-user")
        dest = self.project / ".agents/skills/roblox-owned-by-user/SKILL.md"
        dest.parent.mkdir(parents=True)
        dest.write_text("user-owned content", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            registry.install_skills(self.root, self.project, allow_partial=True)
        self.assertEqual(dest.read_text(encoding="utf-8"), "user-owned content")

    def test_refuses_to_overwrite_locally_modified_managed_skill(self):
        source = self.add_skill("roblox-managed-skill")
        registry.install_skills(self.root, self.project, allow_partial=True)
        dest = self.project / ".agents/skills/roblox-managed-skill/SKILL.md"
        dest.write_text(dest.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8")
        source.write_text(skill("roblox-managed-skill", "Updated upstream description."), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "locally modified"):
            registry.install_skills(self.root, self.project, allow_partial=True)
        self.assertIn("local edit", dest.read_text(encoding="utf-8"))

    def test_updates_unchanged_managed_skill_when_source_changes(self):
        source = self.add_skill("roblox-managed-update")
        registry.install_skills(self.root, self.project, allow_partial=True)
        source.write_text(skill("roblox-managed-update", "A newer workflow description."), encoding="utf-8")
        result = registry.install_skills(self.root, self.project, allow_partial=True)
        self.assertEqual(result["operations"][0]["action"], "update")
        dest = self.project / ".agents/skills/roblox-managed-update/SKILL.md"
        self.assertIn("newer workflow", dest.read_text(encoding="utf-8"))

    def test_dry_run_does_not_write_files(self):
        self.add_skill("roblox-dry-run")
        result = registry.install_skills(self.root, self.project, allow_partial=True, dry_run=True)
        self.assertTrue(result["dry_run"])
        self.assertFalse((self.project / ".agents").exists())
        self.assertFalse((self.project / registry.MANIFEST_RELATIVE).exists())

    def test_partial_registry_requires_explicit_opt_in(self):
        self.add_skill("roblox-partial")
        with self.assertRaisesRegex(ValueError, "registry is partial"):
            registry.install_skills(self.root, self.project)
        summary = registry.install_skills(self.root, self.project, allow_partial=True, dry_run=True)
        self.assertFalse(summary["complete_registry"])


class HydrationTests(RegistryFixture):
    def make_archive(self, path: Path, skills: dict[str, str]) -> str:
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in skills.items():
                archive.writestr(f"roblox-codex-game-studio-kit-v50/.agents/skills/{name}/SKILL.md", content)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_hydrate_restores_only_skill_markdown_files(self):
        archive = self.root / "baseline.zip"
        content = {"roblox-a": skill("roblox-a"), "roblox-b": skill("roblox-b")}
        digest = self.make_archive(archive, content)
        result = registry.hydrate_archive(self.root, archive, digest, expected_count=2)
        self.assertEqual(result["hydrated"], 2)
        self.assertTrue((self.root / ".agents/skills/roblox-a/SKILL.md").is_file())
        self.assertFalse((self.root / "README.md").exists())

    def test_hydrate_is_idempotent(self):
        archive = self.root / "baseline.zip"
        content = {"roblox-a": skill("roblox-a")}
        digest = self.make_archive(archive, content)
        registry.hydrate_archive(self.root, archive, digest, expected_count=1)
        result = registry.hydrate_archive(self.root, archive, digest, expected_count=1)
        self.assertEqual(result["hydrated"], 0)
        self.assertEqual(result["unchanged"], 1)

    def test_hydrate_rejects_wrong_checksum_before_writing(self):
        archive = self.root / "baseline.zip"
        self.make_archive(archive, {"roblox-a": skill("roblox-a")})
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            registry.hydrate_archive(self.root, archive, "0" * 64, expected_count=1)
        self.assertFalse((self.root / ".agents").exists())

    def test_hydrate_rejects_conflicting_existing_skill_without_overwrite(self):
        archive = self.root / "baseline.zip"
        content = {"roblox-a": skill("roblox-a")}
        digest = self.make_archive(archive, content)
        existing = self.root / ".agents/skills/roblox-a/SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("user modified", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "preserved without overwrite"):
            registry.hydrate_archive(self.root, archive, digest, expected_count=1)
        self.assertEqual(existing.read_text(encoding="utf-8"), "user modified")

    def test_hydrate_rejects_zip_slip(self):
        archive = self.root / "malicious.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("../outside.txt", "bad")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Unsafe archive entry"):
            registry.hydrate_archive(self.root, archive, digest, expected_count=0)


class PlanningTests(RegistryFixture):
    def setUp(self):
        super().setUp()
        for name in ("roblox-data-persistence", "roblox-remote-security", "roblox-ui-design", "roblox-performance-testing", "roblox-release-handoff"):
            self.add_skill(name)

    def test_dynamic_planner_adds_security_and_release_stages_when_relevant(self):
        plan = registry.create_dynamic_plan(self.root, self.project, "Implement secure DataStore persistence and publish a release")
        ids = [task["task_id"] for task in plan["tasks"]]
        self.assertIn("security_review", ids)
        self.assertIn("release_handoff", ids)
        self.assertEqual(plan["tasks"][-1]["depends_on"], ["verify_feature"])

    def test_dynamic_planner_adds_performance_measurement_only_when_requested(self):
        simple = registry.create_dynamic_plan(self.root, self.project, "Create a settings menu")
        measured = registry.create_dynamic_plan(self.root, self.project, "Optimize mobile frame rate and memory")
        self.assertNotIn("performance_review", [x["task_id"] for x in simple["tasks"]])
        self.assertIn("performance_review", [x["task_id"] for x in measured["tasks"]])

    def test_preferred_skills_rank_ahead_of_other_matches(self):
        config = {
            "schema_version": 1, "toolkit_root": str(self.root), "skills_dir": ".agents/skills",
            "preferred_skills": ["roblox-data-persistence"], "disabled_skills": [],
            "planner": {"include_security_review": True, "include_release_handoff": True},
        }
        (self.project / registry.CONFIG_NAME).write_text(json.dumps(config), encoding="utf-8")
        plan = registry.create_dynamic_plan(self.root, self.project, "Implement DataStore save and remote security validation")
        self.assertEqual(plan["routing"]["suggested_skills"][0], "roblox-data-persistence")

    def test_planner_scores_actual_request_terms_against_skill_metadata(self):
        self.add_skill(
            "roblox-player-data-saving-workflow",
            skill("roblox-player-data-saving-workflow", "Implement DataStore persistence, profile saving, retry handling, and schema migrations."),
        )
        self.add_skill(
            "roblox-world-generation-workflow",
            skill("roblox-world-generation-workflow", "Create procedural terrain and stream world chunks."),
        )
        plan = registry.create_dynamic_plan(
            self.root, self.project,
            "Implement reliable DataStore persistence and profile saving with retry handling",
        )
        suggested = plan["routing"]["suggested_skills"]
        self.assertIn("roblox-player-data-saving-workflow", suggested)
        self.assertNotIn("roblox-world-generation-workflow", suggested)

    def test_disabled_skills_are_not_suggested(self):
        config = {
            "schema_version": 1, "toolkit_root": str(self.root), "skills_dir": ".agents/skills",
            "preferred_skills": [], "disabled_skills": ["roblox-data-persistence"],
            "planner": {"include_security_review": True, "include_release_handoff": True},
        }
        (self.project / registry.CONFIG_NAME).write_text(json.dumps(config), encoding="utf-8")
        plan = registry.create_dynamic_plan(self.root, self.project, "Implement DataStore save")
        self.assertNotIn("roblox-data-persistence", plan["routing"]["suggested_skills"])

    def test_plan_records_separate_toolkit_and_project_roots(self):
        plan = registry.create_dynamic_plan(self.root, self.project, "Build a settings menu")
        self.assertEqual(Path(plan["toolkit_root"]), self.root.resolve())
        self.assertEqual(Path(plan["project_root"]), self.project.resolve())

    def test_plan_varies_by_request_instead_of_using_fixed_five_stages(self):
        simple = registry.create_dynamic_plan(self.root, self.project, "Create a basic settings menu")
        release = registry.create_dynamic_plan(self.root, self.project, "Deploy secure multiplayer matchmaking and rollback")
        self.assertNotEqual([x["task_id"] for x in simple["tasks"]], [x["task_id"] for x in release["tasks"]])


class CliTests(RegistryFixture):
    def test_cli_help_lists_expected_commands(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "registry.py"), "--help"],
            check=True, capture_output=True, text=True,
        )
        for command in ("doctor", "discover", "config-init", "hydrate", "install", "plan"):
            self.assertIn(command, result.stdout)

    def test_registry_cli_uses_explicit_separate_roots(self):
        self.add_skill("roblox-cli-skill")
        project = self.project
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "registry.py"), "discover",
             "--toolkit-root", str(self.root), "--project-root", str(project), "--output", "registry.json"],
            check=True, capture_output=True, text=True,
        )
        data = json.loads((project / "registry.json").read_text(encoding="utf-8"))
        self.assertEqual(data["skill_count"], 1)
        self.assertIn("PARTIAL", result.stdout)


if __name__ == "__main__":
    unittest.main()
