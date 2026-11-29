# V48 CLI — Commerce plan validator

The CLI validates a JSON commerce plan and writes reports without calling Roblox services.

## Requirements

- Python 3.11 or later.
- Install the test dependency for schema-validation tests: `python -m pip install -r v48/tests/requirements-test.txt`.

## Commands

From the repository root:

```powershell
python .\v48\tools\v48.py doctor --root .
python .\v48\tools\v48.py validate --root . --plan v48/examples/commerce-plan.example.json
python .\v48\tools\v48.py audit --root . --plan v48/examples/commerce-plan.example.json --output .codex\reports\commerce-audit.json
python .\v48\tools\v48.py fingerprint --root . --plan v48/examples/commerce-plan.example.json
python .\v48\tools\v48.py compare --root . --baseline .codex\commerce\baseline.json --candidate .codex\commerce\candidate.json --output .codex\reports\commerce-diff.json
```

## Validation scope

The validator checks product-key and Roblox-ID uniqueness, product-kind semantics, deterministic known benefits, receipt-handler ownership, PurchaseId idempotency, server-authoritative entitlements, subscription lifecycle declarations, dynamic price display, transparent shop behavior, privacy-conscious analytics, and test-plan coverage. Unknown fields are rejected so plans cannot silently drift from the schema.

The audit status is `ready_for_studio_review`, never "purchase verified". The tool does not execute Luau, contact MarketplaceService, check real product IDs, query a player subscription, write DataStores, run Creator Hub, or confirm a sale. The schema and example are design inputs, not Roblox configuration.
