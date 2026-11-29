#!/usr/bin/env python3
"""Build the V55 Studio plugin source into a Roblox XML model with Plugin RunContext."""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

MAX_SOURCE_BYTES = 512 * 1024
PLUGIN_RUN_CONTEXT = 3


class PluginBuildError(ValueError):
    pass


def build(source_path: Path, output_path: Path) -> dict[str, object]:
    source_path = source_path.expanduser().absolute()
    output_path = output_path.expanduser().absolute()
    if source_path.is_symlink() or not source_path.is_file():
        raise PluginBuildError(f"Plugin source is missing or unsafe: {source_path}")
    if source_path.stat().st_size > MAX_SOURCE_BYTES:
        raise PluginBuildError(f"Plugin source exceeds {MAX_SOURCE_BYTES} bytes.")
    try:
        source = source_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise PluginBuildError(f"Could not read plugin source: {exc}") from exc
    if not source.strip():
        raise PluginBuildError("Plugin source is empty.")
    if "\x00" in source or any(ord(char) < 32 and char not in "\t\n\r" for char in source):
        raise PluginBuildError("Plugin source contains XML-invalid control characters.")
    parent = output_path.parent
    cursor = parent
    while cursor != cursor.parent:
        if cursor.is_symlink():
            raise PluginBuildError(f"Refusing to write through a symlinked output directory: {cursor}")
        cursor = cursor.parent
    if output_path.exists() or output_path.is_symlink():
        raise PluginBuildError(f"Refusing to overwrite an existing output file: {output_path}")
    parent.mkdir(parents=True, exist_ok=True)
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<roblox version="4">\n'
        '  <Item class="Script" referent="RBX0">\n'
        '    <Properties>\n'
        '      <bool name="Disabled">false</bool>\n'
        '      <string name="Name">RobloxCodexStudioTestRunner</string>\n'
        f'      <token name="RunContext">{PLUGIN_RUN_CONTEXT}</token>\n'
        '      <ProtectedString name="Source">' + escape(source) + '</ProtectedString>\n'
        '    </Properties>\n'
        '  </Item>\n'
        '</roblox>\n'
    )
    fd, temp_name = tempfile.mkstemp(prefix=f".{output_path.name}.", suffix=".tmp",
                                     dir=str(parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(xml)
            stream.flush()
            os.fsync(stream.fileno())
        if output_path.exists() or output_path.is_symlink():
            raise PluginBuildError(f"Output appeared during build; refusing to overwrite: {output_path}")
        os.replace(temp_name, output_path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return {
        "output": str(output_path),
        "source_bytes": len(source.encode("utf-8")),
        "run_context": "Plugin",
        "run_context_value": PLUGIN_RUN_CONTEXT,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    default_source = Path(__file__).resolve().parents[1] / "examples" / "StudioTestRunner.plugin.lua"
    parser.add_argument("--source", type=Path, default=default_source)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = build(args.source, args.output)
        print("PASS: built V55 Studio Test Runner plugin model.")
        print(f"Output: {result['output']}")
        print(f"RunContext: {result['run_context']}")
        return 0
    except (OSError, PluginBuildError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
