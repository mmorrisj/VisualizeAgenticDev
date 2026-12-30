#!/usr/bin/env python3
"""pre_tool hook: block edits that weaken tests.

A path rule can forbid editing tests/ entirely. Sometimes you DO want the agent
to add tests, so this hook inspects the content of the edit instead: it blocks
edits to test files that remove or change assertions, or add skips. It sees only
the edit tool: a shell command that rewrites the file needs a rule or a sandbox.

Protocol: JSON on stdin; exit 0 to continue; exit 2 to block (stderr = reason).
"""
import collections
import json
import pathlib
import re
import sys

event = json.load(sys.stdin)
if event.get("tool") != "edit_file":
    sys.exit(0)

inp = event.get("input", {})
path = inp.get("path", "")
if not re.search(r"(^|/)(tests?/|test_[^/]*\.py$)", path):
    sys.exit(0)

old, new = inp.get("old_text", ""), inp.get("new_text", "")
try:  # compare whole files, so an edit to part of an assertion counts too
    before = pathlib.Path(event.get("workdir", "."), path).read_text(encoding="utf-8")
    if old and old in before:
        old, new = before, before.replace(old, new, 1)
except (OSError, UnicodeDecodeError):
    pass  # compare the fragments
real_asserts = re.compile(r"^\s*(assert\s+(?!True\b).*?)\s*$", re.MULTILINE)
weakening = re.compile(r"pytest\.(skip|xfail)|@pytest\.mark\.(skip|xfail)|^\s*assert\s+True\b",
                       re.MULTILINE)

if collections.Counter(real_asserts.findall(old)) - collections.Counter(real_asserts.findall(new)):
    print(f"Blocked: this edit removes or changes assertions in {path}. "
          "Fix the code under test instead of the test.", file=sys.stderr)
    sys.exit(2)
if len(weakening.findall(new)) > len(weakening.findall(old)):
    print(f"Blocked: this edit adds a skip or an always-true assertion to {path}.",
          file=sys.stderr)
    sys.exit(2)
sys.exit(0)
