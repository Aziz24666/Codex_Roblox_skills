# V50 tests

Run: python -m unittest discover -s v50/tests -v

The suite covers bounded project reconnaissance, skill routing, task graph validation, path and secret safety, checkpoint transitions, plan fingerprints, evidence requirements, CLI reporting, and readiness boundaries.

CI installs jsonschema to validate the Draft 2020-12 plan schema. The CLI itself uses only the Python standard library.
