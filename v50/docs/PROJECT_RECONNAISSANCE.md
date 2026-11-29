# Project reconnaissance and health

V50 reconnaissance begins with the selected project root and uses bounded, read-only inspection. It inventories files, source extensions, project manifests, directories, installed Codex skills, and selected Luau API signals.

## Signals and findings

The scanner looks for common Roblox development surfaces such as remotes, DataStores, TeleportService, MarketplaceService, pathfinding, audio, streaming, HttpService, and dynamic-code API names. Counts are evidence that names appeared in inspected script text, not proof that a feature is correctly implemented or even reachable at runtime.

It parses a Rojo default.project.json only to confirm basic JSON/tree shape. It does not resolve every Rojo mapping, validate assets, load packages, or inspect Studio-only state. Potential credential filenames are reported without reading their contents.

## Safety and limits

- Skips symlinks and common generated/vendor directories.
- Caps file count and scanned Luau bytes.
- Does not execute Luau, Studio plugins, build scripts, or place files.
- Does not contact Roblox services or read secrets.
- Static heuristics can miss dynamic require paths, runtime instance creation, plugins, and generated content.

Review the file samples and scan limits. Re-run focused project investigation before making architecture decisions.
