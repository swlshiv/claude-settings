# Strict reads a child's test map on code files, not on every path

- **What.** A strict run asks about every code file. Not asked: data files, SQL, templates, Dockerfile and Makefile, the design folder, and a test that other tests import. A recent change to such a file is still judged, so its miss goes away once 20 newer changes land.
- **Where.** test-pick probe; skills/ci-hygiene/pick_check.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Class `ChildTestMap` in `lint/test_compliance_probes.py` shows the breach red.

Holes: 37
