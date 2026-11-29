#!/usr/bin/env python3
"""Configure and probe the official Roblox Studio MCP server for Codex."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import shutil
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

VERSION = "52.0.0"
SERVER_KEY = "Roblox_Studio"
MAX_MESSAGE_BYTES = 5 * 1024 * 1024
REQUIRED_TOOLS = (
    "list_roblox_studios", "get_studio_state", "script_search", "script_grep",
    "script_read", "multi_edit", "search_game_tree", "inspect_instance",
    "execute_luau", "start_stop_play", "get_console_output",
)


@dataclass(frozen=True)
class Launcher:
    platform_name: str
    supported: bool
    command: str | None
    config_args: tuple[str, ...]
    process_args: tuple[str, ...]
    path: Path | None
    reason: str


def normalize_platform(value: str | None = None) -> str:
    raw = (value or platform.system()).casefold()
    if raw.startswith("win"):
        return "windows"
    if raw in {"darwin", "mac", "macos"}:
        return "macos"
    if raw.startswith("linux"):
        return "linux"
    return raw


def detect_launcher(platform_name: str | None = None, env: dict[str, str] | None = None,
                    home: Path | None = None) -> Launcher:
    """Resolve only launcher paths documented by Roblox; do not guess Linux paths."""
    system = normalize_platform(platform_name)
    environ = dict(os.environ if env is None else env)
    home = (home or Path.home()).expanduser()
    if system == "windows":
        local = environ.get("LOCALAPPDATA")
        launcher_path = (Path(local) if local else home / "AppData" / "Local") / "Roblox" / "mcp.bat"
        return Launcher(system, True, "cmd.exe", ("/c", "%LOCALAPPDATA%\\Roblox\\mcp.bat"),
                        ("/d", "/s", "/c", f'"{launcher_path}"'), launcher_path,
                        "Roblox documents %LOCALAPPDATA%\\Roblox\\mcp.bat for Windows.")
    if system == "macos":
        launcher_path = Path("/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP")
        return Launcher(system, True, str(launcher_path), (), (), launcher_path,
                        "Roblox documents StudioMCP inside RobloxStudio.app for macOS.")
    return Launcher(system, False, None, (), (), None,
                    "Roblox's current Studio MCP guide does not document a launcher for this platform.")


def codex_config_path(codex_home: Path | None = None) -> Path:
    if codex_home is not None:
        root = codex_home.expanduser()
    else:
        root = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
    return root / "config.toml"


def config_entry(launcher: Launcher) -> dict[str, Any]:
    if not launcher.supported or not launcher.command:
        raise ValueError(launcher.reason)
    return {"command": launcher.command, "args": list(launcher.config_args)}


def config_snippet(launcher: Launcher) -> str:
    item = config_entry(launcher)
    return (f"[mcp_servers.{SERVER_KEY}]\n"
            f"command = {json.dumps(item['command'])}\n"
            f"args = {json.dumps(item['args'])}\n")


def read_codex_config(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError(f"Refusing to read a symlinked Codex config: {path}")
    if not path.exists():
        return {}
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Codex config is not a regular file or exceeds the 2 MiB limit.")
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Codex config TOML is invalid: {exc}") from exc


def inspect_config(path: Path, launcher: Launcher) -> str:
    try:
        config = read_codex_config(path)
    except ValueError:
        return "invalid"
    servers = config.get("mcp_servers", {})
    if not isinstance(servers, dict):
        return "invalid"
    existing = servers.get(SERVER_KEY)
    if existing is None:
        return "missing" if not path.exists() else "not_configured"
    if not isinstance(existing, dict) or not launcher.supported:
        return "conflict"
    wanted = config_entry(launcher)
    return "configured" if existing.get("command") == wanted["command"] and existing.get("args", []) == wanted["args"] else "conflict"


def _backup_path(path: Path) -> Path:
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    candidate = path.with_name(path.name + ".bak-" + stamp)
    suffix = 1
    while candidate.exists():
        candidate = path.with_name(path.name + f".bak-{stamp}-{suffix}")
        suffix += 1
    return candidate


def apply_codex_config(path: Path, launcher: Launcher) -> dict[str, str]:
    """Add the MCP stanza without replacing other servers; back up before writing."""
    if not launcher.supported or not launcher.command:
        raise ValueError(launcher.reason)
    if not launcher.path or not launcher.path.is_file():
        raise ValueError(f"Official Roblox Studio MCP launcher not found: {launcher.path}")
    if os.name == "nt" and launcher.platform_name == "windows" and shutil.which(launcher.command) is None:
        raise ValueError("cmd.exe was not found on PATH; run configure from Windows.")
    current = read_codex_config(path)
    servers = current.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError("Codex config mcp_servers must be a TOML table.")
    wanted = config_entry(launcher)
    existing = servers.get(SERVER_KEY)
    if existing is not None:
        if isinstance(existing, dict) and existing.get("command") == wanted["command"] and existing.get("args", []) == wanted["args"]:
            return {"status": "already_configured", "config_path": str(path), "backup_path": ""}
        raise ValueError(f"mcp_servers.{SERVER_KEY} already exists with different settings; it was not changed.")

    old_text = path.read_text(encoding="utf-8") if path.exists() else ""
    updated = old_text.rstrip() + ("\n\n" if old_text.strip() else "") + config_snippet(launcher)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError(f"Refusing to write through a symlinked config directory: {path.parent}")
    backup: Path | None = None
    if path.exists():
        backup = _backup_path(path)
        shutil.copy2(path, backup)
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    final = read_codex_config(path).get("mcp_servers", {}).get(SERVER_KEY, {})
    if final.get("command") != wanted["command"] or final.get("args", []) != wanted["args"]:
        raise ValueError("Post-write verification failed; inspect the backed-up config.")
    return {"status": "configured", "config_path": str(path), "backup_path": str(backup) if backup else ""}


def doctor_report(platform_name: str | None = None, codex_home: Path | None = None,
                  env: dict[str, str] | None = None, home: Path | None = None) -> dict[str, Any]:
    launcher = detect_launcher(platform_name, env, home)
    path = codex_config_path(codex_home)
    config_state = inspect_config(path, launcher) if launcher.supported else "not_configured"
    recommendations: list[str] = []
    if not launcher.supported:
        recommendations.append(launcher.reason)
    elif not launcher.path or not launcher.path.is_file():
        recommendations.append(f"Install/update Roblox Studio and confirm its MCP launcher exists at {launcher.path}.")
    if shutil.which("codex") is None:
        recommendations.append("Install Codex CLI or use Roblox Studio's supported Quick connect option.")
    if config_state in {"missing", "not_configured"}:
        recommendations.append("Preview the Codex entry with the configure command; apply it only after review.")
    elif config_state == "conflict":
        recommendations.append(f"Resolve the existing mcp_servers.{SERVER_KEY} entry manually; V52 will not overwrite it.")
    elif config_state == "invalid":
        recommendations.append("Repair config.toml syntax before changing the file.")
    recommendations.append("Live connection state is not checked by doctor; run probe and verify Studio's green MCP indicator.")
    return {"version": VERSION, "platform": launcher.platform_name, "supported": launcher.supported,
            "launcher_path": str(launcher.path) if launcher.path else None,
            "launcher_exists": bool(launcher.path and launcher.path.is_file()),
            "codex_cli_available": shutil.which("codex") is not None,
            "config_path": str(path), "config_state": config_state,
            "live_connection": "not_checked", "recommendations": recommendations}


def _extract_studios(result: dict[str, Any]) -> list[dict[str, Any]] | None:
    candidates: list[Any] = []
    if "structuredContent" in result:
        candidates.append(result["structuredContent"])
    for block in result.get("content", []):
        if isinstance(block, dict) and isinstance(block.get("text"), str):
            try:
                candidates.append(json.loads(block["text"]))
            except json.JSONDecodeError:
                pass

    def locate(value: Any) -> list[Any] | None:
        if isinstance(value, list) and all(isinstance(item, dict) for item in value):
            return value
        if isinstance(value, dict):
            for key in ("studios", "instances", "roblox_studios"):
                if isinstance(value.get(key), list):
                    return value[key]
            for child in value.values():
                found = locate(child)
                if found is not None:
                    return found
        return None

    for candidate in candidates:
        found = locate(candidate)
        if found is not None:
            return [{"studio_id": str(item.get("studio_id") or item.get("studioId") or item.get("id")),
                     "name": str(item.get("name") or item.get("studio_name") or "Roblox Studio"),
                     "place_id": item.get("place_id") or item.get("placeId")}
                    for item in found if item.get("studio_id") is not None or item.get("studioId") is not None or item.get("id") is not None]
    return None


async def _rpc(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, method: str,
               params: dict[str, Any], request_id: int, timeout: float) -> dict[str, Any]:
    payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
    writer.write(json.dumps(payload, separators=(",", ":")).encode("utf-8") + b"\n")
    await writer.drain()
    while True:
        line = await asyncio.wait_for(reader.readline(), timeout=timeout)
        if not line:
            raise RuntimeError(f"MCP server closed stdout while waiting for {method}.")
        if len(line) > MAX_MESSAGE_BYTES:
            raise RuntimeError("MCP server response exceeded the 5 MiB line limit.")
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"MCP server emitted invalid stdio JSON while waiting for {method}.") from exc
        if not isinstance(message, dict) or message.get("id") != request_id:
            continue
        if "error" in message:
            error = message["error"]
            raise RuntimeError(f"MCP {method} failed: {error.get('message', 'unknown server error')}")
        result = message.get("result")
        if not isinstance(result, dict):
            raise RuntimeError(f"MCP {method} returned an invalid result object.")
        return result


async def probe_process(command: str, args: tuple[str, ...] | list[str], timeout: float = 8.0) -> dict[str, Any]:
    """Use only initialize, tools/list, and list_roblox_studios (read-only)."""
    if timeout <= 0 or timeout > 60:
        raise ValueError("Probe timeout must be greater than 0 and at most 60 seconds.")
    process = await asyncio.create_subprocess_exec(command, *args, stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    assert process.stdin is not None and process.stdout is not None
    try:
        initialized = await _rpc(process.stdout, process.stdin, "initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "roblox-codex-v52-probe", "version": VERSION}}, 1, timeout)
        if not isinstance(initialized.get("protocolVersion"), str):
            raise RuntimeError("MCP initialize response did not include protocolVersion.")
        process.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized","params":{}}\n')
        await process.stdin.drain()
        tool_result = await _rpc(process.stdout, process.stdin, "tools/list", {}, 2, timeout)
        tools = tool_result.get("tools")
        if not isinstance(tools, list):
            raise RuntimeError("MCP tools/list did not return a tools array.")
        names = sorted({tool.get("name") for tool in tools if isinstance(tool, dict) and isinstance(tool.get("name"), str)})
        missing = sorted(set(REQUIRED_TOOLS) - set(names))
        if missing:
            raise RuntimeError("Connected Studio MCP is missing required tools: " + ", ".join(missing))
        listed = await _rpc(process.stdout, process.stdin, "tools/call", {
            "name": "list_roblox_studios", "arguments": {}}, 3, timeout)
        if listed.get("isError") is True:
            raise RuntimeError("list_roblox_studios returned an MCP tool error.")
        studios = _extract_studios(listed)
        state = "studio_list_unparsed" if studios is None else ("connected" if studios else "no_studios")
        return {"version": VERSION, "status": state, "protocol_version": initialized["protocolVersion"],
                "tool_count": len(names), "required_tools": list(REQUIRED_TOOLS),
                "missing_tools": [], "studios": studios, "read_only_probe": True}
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=1.0)
        except asyncio.TimeoutError:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=1.0)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    doctor = sub.add_parser("doctor", help="check local launcher, Codex CLI, and config readiness")
    doctor.add_argument("--platform", help=argparse.SUPPRESS)
    doctor.add_argument("--codex-home", type=Path)
    doctor.add_argument("--json", action="store_true", dest="as_json")
    configure = sub.add_parser("configure", help="preview or apply the official MCP entry in Codex config.toml")
    configure.add_argument("--platform", help=argparse.SUPPRESS)
    configure.add_argument("--codex-home", type=Path)
    configure.add_argument("--apply", action="store_true", help="write after validation and back up existing config")
    probe = sub.add_parser("probe", help="perform a read-only MCP handshake and list Studio sessions")
    probe.add_argument("--timeout", type=float, default=8.0)
    probe.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if args.action == "doctor":
        report = doctor_report(args.platform, args.codex_home)
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            print(f"V52 Studio MCP doctor — {report['platform']}\n"
                  f"Official launcher: {'found' if report['launcher_exists'] else 'missing/unsupported'}\n"
                  f"Codex CLI: {'found' if report['codex_cli_available'] else 'not found'}\n"
                  f"Codex config: {report['config_state']} ({report['config_path']})\n"
                  "Live connection: not checked")
            for item in report["recommendations"]:
                print("- " + item)
        return 0 if report["supported"] else 1

    if args.action == "configure":
        launcher = detect_launcher(args.platform)
        if not launcher.supported:
            print("ERROR: " + launcher.reason, file=sys.stderr)
            return 2
        path = codex_config_path(args.codex_home)
        try:
            if args.apply:
                print(json.dumps(apply_codex_config(path, launcher), indent=2))
            else:
                print(f"Target: {path}\nCurrent state: {inspect_config(path, launcher)}\n\n"
                      f"Preview only; rerun with --apply to write:\n\n{config_snippet(launcher)}")
            return 0
        except (OSError, UnicodeError, ValueError) as exc:
            print("ERROR: " + str(exc), file=sys.stderr)
            return 2

    launcher = detect_launcher()
    if not launcher.supported or not launcher.command or not launcher.path or not launcher.path.is_file():
        print("ERROR: official Roblox Studio MCP launcher is unavailable: " + launcher.reason, file=sys.stderr)
        return 2
    try:
        result = asyncio.run(probe_process(launcher.command, launcher.process_args, args.timeout))
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "connected" else 1
    except (OSError, RuntimeError, asyncio.TimeoutError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())