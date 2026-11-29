from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_plugin


class PluginBuilderTests(unittest.TestCase):
    def test_builds_plugin_run_context_model_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.lua"
            output = root / "plugin.rbxmx"
            text = 'local value = "<tag> & \\"quoted\\"\\n"\nprint(value)\n'
            source.write_text(text, encoding="utf-8")
            result = build_plugin.build(source, output)
            document = ET.parse(output).getroot()
            item = document.find("./Item")
            self.assertIsNotNone(item)
            self.assertEqual(item.attrib["class"], "Script")
            props = {node.attrib["name"]: node for node in item.find("Properties")}
            self.assertEqual(props["Name"].text, "RobloxCodexStudioTestRunner")
            self.assertEqual(props["RunContext"].text, "3")
            self.assertEqual(props["Source"].text, text)
            self.assertEqual(result["run_context"], "Plugin")

    def test_refuses_to_overwrite_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.lua"
            output = root / "plugin.rbxmx"
            source.write_text("print('safe')\n", encoding="utf-8")
            output.write_text("user-owned", encoding="utf-8")
            with self.assertRaisesRegex(build_plugin.PluginBuildError, "overwrite"):
                build_plugin.build(source, output)
            self.assertEqual(output.read_text(encoding="utf-8"), "user-owned")

    def test_rejects_empty_oversized_and_nul_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.lua"
            output = root / "plugin.rbxmx"
            source.write_text(" \n", encoding="utf-8")
            with self.assertRaisesRegex(build_plugin.PluginBuildError, "empty"):
                build_plugin.build(source, output)
            source.write_bytes(b"x" * (build_plugin.MAX_SOURCE_BYTES + 1))
            with self.assertRaisesRegex(build_plugin.PluginBuildError, "exceeds"):
                build_plugin.build(source, output)
            source.write_bytes(b"print('x')\x00")
            with self.assertRaisesRegex(build_plugin.PluginBuildError, "control"):
                build_plugin.build(source, output)

    def test_rejects_symlinked_source_when_supported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target.lua"
            link = root / "link.lua"
            target.write_text("print('x')\n", encoding="utf-8")
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable.")
            with self.assertRaisesRegex(build_plugin.PluginBuildError, "unsafe"):
                build_plugin.build(link, root / "plugin.rbxmx")


if __name__ == "__main__":
    unittest.main()
