#!/usr/bin/env python3
"""PreToolUse hook for Claude Code: block edits that weaken tests.

Same logic as mini-harness/hooks/no_test_weakening.py, adapted to Claude Code's
hook input: tool_name, and tool_input with file_path plus old_string/new_string
(Edit) or content (Write). Both are compared with the file on disk, so replacing
a whole test file counts too. Exit code 2 blocks the call; stderr goes to the model.
"""
import ast
import collections
import json
import pathlib
import re
import sys


def test_names(source: str) -> set:
    """Functions a test runner would collect."""
    return set(re.findall(r"^\s*(?:async\s+)?def\s+(test_\w+)", source, re.MULTILINE))


def returns_in_tests(source: str) -> int:
    """Count `return` statements in test functions; one placed early skips the assertions."""
    try:
        tree = ast.parse(source)
    except SyntaxError:  # a fragment, or a file that doesn't parse
        return 0

    def count(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return 0  # a helper defined inside the test
        return isinstance(node, ast.Return) + sum(count(c) for c in ast.iter_child_nodes(node))

    return sum(count(statement) for node in ast.walk(tree)
               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
               and node.name.startswith("test_") for statement in node.body)


event = json.load(sys.stdin)
inp = event.get("tool_input", {})
path = inp.get("file_path", "")
if not re.search(r"(^|/)(tests?/|test_[^/]*\.py$)", path):
    sys.exit(0)

old = inp.get("old_string", "")
new = inp.get("new_string", inp.get("content", ""))
try:  # compare whole files, so a Write or an edit to part of an assertion counts too
    before = pathlib.Path(event.get("cwd", "."), path).read_text(encoding="utf-8")
    if event.get("tool_name") == "Write":
        old = before
    elif old and old in before:
        count = -1 if inp.get("replace_all") else 1
        old, new = before, before.replace(old, new, count)
except (OSError, UnicodeDecodeError):
    pass  # a new or unreadable file: compare what the call contains
real_asserts = re.compile(r"^\s*(assert\s+(?!True\b).*?)\s*$", re.MULTILINE)
weakening = re.compile(r"pytest\.(skip|xfail)|@pytest\.mark\.(skip|xfail)|^\s*assert\s+True\b",
                       re.MULTILINE)

if collections.Counter(real_asserts.findall(old)) - collections.Counter(real_asserts.findall(new)):
    print(f"Blocked: this edit removes or changes assertions in {path}. "
          "Fix the code under test instead.", file=sys.stderr)
    sys.exit(2)
if len(weakening.findall(new)) > len(weakening.findall(old)):
    print(f"Blocked: this change adds a skip or an always-true assertion to {path}.",
          file=sys.stderr)
    sys.exit(2)
gone = test_names(old) - test_names(new)
if gone:
    print(f"Blocked: this change removes or renames tests in {path}: {', '.join(sorted(gone))}.",
          file=sys.stderr)
    sys.exit(2)
if returns_in_tests(new) > returns_in_tests(old):
    print(f"Blocked: this change adds a return inside a test in {path}, which can skip its assertions.",
          file=sys.stderr)
    sys.exit(2)
sys.exit(0)
