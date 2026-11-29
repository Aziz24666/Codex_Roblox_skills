from __future__ import annotations

import json
import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v54.tools import security_audit as audit


class ConfigTests(unittest.TestCase):
    def test_default_config_is_valid_and_versioned(self):
        config = audit.validate_config(audit.default_config())
        self.assertEqual(config["version"], "54.0.0")
        self.assertEqual(config["source_paths"], ["src"])

    def test_rejects_bad_schema_paths_size_and_unknown_rules(self):
        config = audit.default_config()
        config["schema_version"] = 2
        with self.assertRaisesRegex(audit.AuditError, "schema_version"):
            audit.validate_config(config)
        config = audit.default_config()
        config["source_paths"] = ["../outside"]
        with self.assertRaisesRegex(audit.AuditError, "parent traversal"):
            audit.validate_config(config)
        config = audit.default_config()
        config["max_file_bytes"] = True
        with self.assertRaisesRegex(audit.AuditError, "max_file_bytes"):
            audit.validate_config(config)
        config = audit.default_config()
        config["disabled_rules"] = ["NOT-A-RULE"]
        with self.assertRaisesRegex(audit.AuditError, "Unknown disabled"):
            audit.validate_config(config)

    def test_rejects_windows_absolute_paths_on_non_windows_hosts(self):
        for value in (r"C:\outside\src", r"\\server\share"):
            with self.assertRaises(audit.AuditError):
                audit.resolve_project_path(Path.cwd(), value)


class ProjectDiscoveryTests(unittest.TestCase):
    def test_discovers_luau_and_lua_respects_excludes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src/sub").mkdir(parents=True)
            (root / "src/vendor").mkdir()
            (root / "src/main.luau").write_text("return 1\n", encoding="utf-8")
            (root / "src/sub/helper.lua").write_text("return 2\n", encoding="utf-8")
            (root / "src/vendor/third_party.luau").write_text("return 3\n", encoding="utf-8")
            (root / "src/readme.md").write_text("not Luau", encoding="utf-8")
            files = audit.discover_luau_files(root, audit.default_config())
            self.assertEqual([p.name for p in files], ["main.luau", "helper.lua"])

    def test_rejects_symlinked_source_entries(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp)
            (root / "src").mkdir()
            link = root / "src/external.luau"
            try:
                link.symlink_to(Path(outside) / "external.luau")
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation is unavailable.")
            with self.assertRaisesRegex(audit.AuditError, "symlink"):
                audit.discover_luau_files(root, audit.default_config())

    def test_blocks_missing_source_directory_and_empty_source_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(audit.AuditError, "does not exist"):
                audit.discover_luau_files(root, audit.default_config())
            (root / "src").mkdir()
            report = audit.scan_project(root, audit.default_config())
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(report["files_discovered"], 0)


class CommentMaskingTests(unittest.TestCase):
    def test_masks_comments_and_strings_without_changing_line_count(self):
        source = (
            'local text = "-- not a comment or executable code"\n'
            "-- loadstring('hidden')\n"
            "loadstring(code)\n"
            "--[=[ require(123456789) ]=]\n"
        )
        masked = audit.mask_lua(source, mask_strings=True)
        self.assertEqual(masked.count("\n"), source.count("\n"))
        self.assertNotIn("loadstring", masked.splitlines()[1])
        self.assertNotIn("require", masked.splitlines()[3])
        self.assertIn("loadstring", masked.splitlines()[2])


class SecurityRuleTests(unittest.TestCase):
    def _scan(self, source: str, config: dict | None = None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "src").mkdir()
        (root / "src/main.server.luau").write_text(source, encoding="utf-8")
        return audit.scan_project(root, config or audit.default_config())

    def test_secret_is_detected_but_never_echoed(self):
        credential = "ghp_abcdefghijklmnopqrstuvwxyz123456"
        report = self._scan(
            f'local apiKey = "{credential}"\n'
            '-- local secret = "ghp_not_a_real_secret_because_comment"\n'
            'local token = "replace_me_with_a_real_value"\n'
        )
        matches = [item for item in report["findings"] if item["rule_id"] == "SEC001"]
        self.assertEqual(len(matches), 1)
        self.assertNotIn(credential, json.dumps(report))
        self.assertIn("[REDACTED]", matches[0]["snippet"])
        self.assertEqual(report["status"], "failed")

    def test_detects_dynamic_code_and_numeric_asset_require(self):
        report = self._scan(
            'local compile = loadstring(source)\n'
            'local dependency = require(123456789)\n'
            'local example = "loadstring(fake)"\n'
        )
        rules = {item["rule_id"] for item in report["findings"]}
        self.assertEqual(rules, {"EXEC001", "EXEC002"})
        self.assertEqual(report["status"], "failed")

    def test_remote_http_and_datastore_are_review_items_not_proven_vulnerabilities(self):
        report = self._scan(
            "Remote.OnServerEvent:Connect(function(player, payload)\n"
            "    profileDataStore:SetAsync(player.UserId, payload)\n"
            "    HttpService:PostAsync(endpoint, body)\n"
            "end)\n"
        )
        rules = {item["rule_id"] for item in report["findings"]}
        self.assertTrue({"NET001", "NET002", "DATA001"}.issubset(rules))
        self.assertEqual(report["status"], "review")
        self.assertTrue(all(item["severity"] == "review" for item in report["findings"]))

    def test_placeholder_secret_is_not_reported(self):
        report = self._scan('local apiKey = "replace_me_with_a_real_credential"\n')
        self.assertFalse(report["findings"])

    def test_disabled_rule_is_respected(self):
        config = audit.default_config()
        config["disabled_rules"] = ["EXEC001"]
        report = self._scan("loadstring(source)\n", config)
        self.assertFalse(report["findings"])
        self.assertEqual(report["status"], "passed")

    def test_findings_are_sorted_deterministically(self):
        report = self._scan(
            "HttpService:PostAsync(url, body)\n"
            "Remote.OnServerEvent:Connect(function(player) end)\n"
            "Players.LocalPlayer\n"
        )
        order = [(item["file"], item["line"], item["rule_id"]) for item in report["findings"]]
        self.assertEqual(order, sorted(order, key=lambda item: (item[0].casefold(), item[1], item[2])))

    def test_oversized_file_is_reported_as_unscanned(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            (root / "src/large.luau").write_text("x" * 2048, encoding="utf-8")
            config = audit.default_config()
            config["max_file_bytes"] = 1024
            report = audit.scan_project(root, config)
            self.assertEqual(report["files_skipped"], 1)
            self.assertEqual(report["findings"][0]["rule_id"], "SCAN001")
            self.assertEqual(report["status"], "review")


class ConfigFileTests(unittest.TestCase):
    def test_init_creates_config_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = audit.config_path(root)
            audit.write_json_atomic(path, audit.default_config())
            parsed = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(parsed["version"], "54.0.0")
            with self.assertRaisesRegex(audit.AuditError, "already exists"):
                audit.write_json_atomic(path, audit.default_config())


if __name__ == "__main__":
    unittest.main()
