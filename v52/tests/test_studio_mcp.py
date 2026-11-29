from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio_mcp  # noqa: E402

FAKE_SERVER = r'''
import json, sys
names = ["list_roblox_studios", "get_studio_state", "script_search", "script_grep", "script_read", "multi_edit", "search_game_tree", "inspect_instance", "execute_luau", "start_stop_play", "get_console_output"]
for line in sys.stdin:
    req = json.loads(line)
    method = req.get("method")
    if method == "notifications/initialized" or "id" not in req:
        continue
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "fake-studio", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [{"name": name, "inputSchema": {"type": "object"}} for name in names]}
    elif method == "tools/call":
        result = {"content": [{"type": "text", "text": json.dumps({"studios": [{"studio_id": "studio-123", "name": "Test Place", "place_id": 456}]})}]}
    else:
        result = {}
    print(json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": result}), flush=True)
'''


def create_fake_server(folder: Path, source: str = FAKE_SERVER) -> Path:
    path = folder / "fake_mcp_server.py"
    path.write_text(source, encoding="utf-8")
    return path


class LauncherTests(unittest.TestCase):
    def test_windows_path_and_codex_args_match_official_guide(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "Roblox" / "mcp.bat"
            path.parent.mkdir()
            path.write_text("@echo off\n", encoding="utf-8")
            item = studio_mcp.detect_launcher("windows", {"LOCALAPPDATA": str(root)})
            self.assertTrue(item.supported)
            self.assertEqual(item.command, "cmd.exe")
            self.assertEqual(item.path, path)
            self.assertEqual(item.config_args, ("/c", "%LOCALAPPDATA%\\Roblox\\mcp.bat"))

    def test_macos_path_is_official_and_linux_is_not_guessed(self):
        mac = studio_mcp.detect_launcher("macos")
        self.assertEqual(mac.path.as_posix(), "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP")
        self.assertTrue(mac.supported)
        linux = studio_mcp.detect_launcher("linux")
        self.assertFalse(linux.supported)
        self.assertIsNone(linux.command)


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / "codex"
        self.home.mkdir()
        self.config = self.home / "config.toml"
        self.launcher_path = self.root / "Roblox" / "mcp.bat"
        self.launcher_path.parent.mkdir()
        self.launcher_path.write_text("@echo off\n", encoding="utf-8")
        self.launcher = studio_mcp.detect_launcher("windows", {"LOCALAPPDATA": str(self.root)})

    def tearDown(self):
        self.temp.cleanup()

    def test_preview_is_parseable_and_does_not_write(self):
        snippet = studio_mcp.config_snippet(self.launcher)
        self.assertEqual(tomllib.loads(snippet)["mcp_servers"]["Roblox_Studio"]["command"], "cmd.exe")
        self.assertFalse(self.config.exists())

    def test_apply_preserves_other_servers_and_backs_up(self):
        self.config.write_text('[mcp_servers.other]\ncommand = "python"\nargs = ["server.py"]\n', encoding="utf-8")
        result = studio_mcp.apply_codex_config(self.config, self.launcher)
        parsed = tomllib.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(result["status"], "configured")
        self.assertTrue(Path(result["backup_path"]).is_file())
        self.assertIn("other", parsed["mcp_servers"])
        self.assertEqual(parsed["mcp_servers"]["Roblox_Studio"]["args"], list(self.launcher.config_args))

    def test_apply_is_idempotent(self):
        self.assertEqual(studio_mcp.apply_codex_config(self.config, self.launcher)["status"], "configured")
        self.assertEqual(studio_mcp.apply_codex_config(self.config, self.launcher)["status"], "already_configured")

    def test_conflicting_server_is_not_overwritten(self):
        original = '[mcp_servers.Roblox_Studio]\ncommand = "other"\nargs = []\n'
        self.config.write_text(original, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "different settings"):
            studio_mcp.apply_codex_config(self.config, self.launcher)
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)

    def test_invalid_toml_is_not_overwritten(self):
        original = "[mcp_servers.Roblox_Studio\ncommand = "
        self.config.write_text(original, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "TOML is invalid"):
            studio_mcp.apply_codex_config(self.config, self.launcher)
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)

    def test_missing_launcher_and_symlink_are_refused(self):
        missing = studio_mcp.detect_launcher("windows", {"LOCALAPPDATA": str(self.root / "missing")})
        with self.assertRaisesRegex(ValueError, "not found"):
            studio_mcp.apply_codex_config(self.config, missing)
        other = self.root / "other.toml"
        other.write_text("", encoding="utf-8")
        try:
            self.config.symlink_to(other)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        with self.assertRaisesRegex(ValueError, "symlinked"):
            studio_mcp.apply_codex_config(self.config, self.launcher)


class ProbeTests(unittest.TestCase):
    def test_real_protocol_handshake_tool_surface_and_studio_list(self):
        with tempfile.TemporaryDirectory() as temp:
            script = create_fake_server(Path(temp))
            result = asyncio.run(studio_mcp.probe_process(sys.executable, (str(script),), 3))
        self.assertEqual(result["status"], "connected")
        self.assertTrue(result["read_only_probe"])
        self.assertEqual(result["studios"][0]["studio_id"], "studio-123")
        self.assertEqual(result["studios"][0]["place_id"], 456)

    def test_missing_required_tools_fails_closed(self):
        source = FAKE_SERVER.replace('names = ["list_roblox_studios", "get_studio_state", "script_search", "script_grep", "script_read", "multi_edit", "search_game_tree", "inspect_instance", "execute_luau", "start_stop_play", "get_console_output"]', 'names = ["list_roblox_studios"]')
        with tempfile.TemporaryDirectory() as temp:
            script = create_fake_server(Path(temp), source)
            with self.assertRaisesRegex(RuntimeError, "missing required tools"):
                asyncio.run(studio_mcp.probe_process(sys.executable, (str(script),), 3))

    def test_nonresponsive_server_times_out(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "silent.py"
            script.write_text("import time; time.sleep(5)\n", encoding="utf-8")
            with self.assertRaises(asyncio.TimeoutError):
                asyncio.run(studio_mcp.probe_process(sys.executable, (str(script),), 0.1))

    def test_invalid_timeout_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at most 60"):
            asyncio.run(studio_mcp.probe_process(sys.executable, (), 61))


class DoctorTests(unittest.TestCase):
    def test_doctor_does_not_claim_live_connection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = studio_mcp.doctor_report("linux", root / "codex", {}, root)
        self.assertFalse(result["supported"])
        self.assertEqual(result["live_connection"], "not_checked")


if __name__ == "__main__":
    unittest.main()
