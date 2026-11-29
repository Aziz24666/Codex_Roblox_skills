# V46 tests

Install the test-only dependency and run:

```bash
python -m pip install -r v46/tests/requirements-test.txt
python -m unittest discover -s v46/tests -v
```

The suite covers manifest validation, schema/example compatibility, streaming and budget invariants, server-authority declarations, recipe fingerprints, blocked comparisons, duplicate JSON keys, path safety, input limits, and atomic report writes. The suite does not execute Roblox Studio or the Luau world generator.
