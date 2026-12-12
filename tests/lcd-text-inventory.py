#!/usr/bin/env python3
"""Conservative whole-tree inventory of LCD text macro consumers.

Inspect unpreprocessed sources (including inactive board branches), maintained
tests and tooling, and research source. A reference in a comment or literal
is deliberately a reason to investigate/retain, not evidence of live code.
Print possible generated-name prefixes separately for manual review.
"""
from collections import defaultdict
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HEADER = "Repetier/UiLang.h"
SELF = "tests/lcd-text-inventory.py"
PREFIX = rb"UI_TEXT_"
TOKEN = re.compile(rb"\b" + PREFIX + rb"[A-Za-z0-9_]+\b")
DEFINE = re.compile(rb"(?m)^[ \t]*#[ \t]*define[ \t]+(" + PREFIX + rb"[A-Za-z0-9_]+)\b")
BARE_PREFIX = re.compile(rb"\b" + PREFIX + rb"(?![A-Za-z0-9_])")
# These historical names were retired in CU-021/CU-070, including both LCD widths.
# Retain a direct token check so a stale source fixture cannot hide a consumer.
RETIRED = frozenset((
    b"UI_TEXT_COLOR",
    b"UI_TEXT_HEATING",
    b"UI_TEXT_MIN_REACHED_UNHOMED",
    b"UI_TEXT_UNKNOWN",
    b"UI_TEXT_UPDATE",
    b"UI_TEXT_UPDATE_MESH",
    b"UI_TEXT_WHITE",
    b"UI_TEXT_WOBBLE_FIX_AMPZ",
    b"UI_TEXT_X_AXIS",
    b"UI_TEXT_Y_AXIS",
    b"UI_TEXT_Z_AXIS",
    b"UI_TEXT_TEMPERATURE_MANAGER",
    b"UI_TEXT_INVALID_MESH",
    b"UI_TEXT_MIN_REACHED",
    b"UI_TEXT_MAX_REACHED",
    b"UI_TEXT_O_SCAN_NEEDFIX",
    b"UI_TEXT_UP",
    b"UI_TEXT_DOWN",
))
PASTE = re.compile(rb"(?:UI_TEXT_\s*##|##\s*UI_TEXT_|UI_\s*##|##\s*TEXT_)")

def main():
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Repetier", "tests", "tools",
         ".github", "research", "flash_arduino.sh"], cwd=ROOT
    ).decode("utf-8").split("\0")
    paths = sorted(p for p in paths if p and p != SELF)
    source = (ROOT / HEADER).read_bytes()
    definitions = defaultdict(list)
    for m in DEFINE.finditer(source):
        definitions[m.group(1)].append(source.count(b"\n", 0, m.start()) + 1)
    uses = defaultdict(set)
    retired_uses = defaultdict(set)
    prefixes = []
    for path in paths:
        data = (ROOT / path).read_bytes()
        if path == HEADER:
            # Remove only the defining token; still see aliases in replacement text.
            data = DEFINE.sub(lambda m: b" " * len(m.group(0)), data)
        for m in TOKEN.finditer(data):
            if m.group(0) in definitions:
                uses[m.group(0)].add(path)
            if m.group(0) in RETIRED:
                retired_uses[m.group(0)].add(path)
        if path.startswith("Repetier/"):
            assert not PASTE.search(data), ("potential generated LCD name", path)
        for m in BARE_PREFIX.finditer(data):
            line = data.count(b"\n", 0, m.start()) + 1
            snippet = data.splitlines()[line - 1].decode("utf-8", "replace")
            prefixes.append((path, line, snippet[:300]))
    assert definitions, "LCD text definitions unexpectedly absent"
    print(f"Scanned {len(paths)} tracked files; {len(definitions)} distinct LCD text names")
    candidates = []
    for name in sorted(definitions):
        spelling = name.decode("ascii")
        if not uses[name]:
            candidates.append(spelling)
        print(f"{spelling} definitions={definitions[name]} consumers={','.join(sorted(uses[name])) or '-'}")
    print("NO_TOKEN_CONSUMER:", " ".join(candidates))
    print("POSSIBLE_GENERATED_PREFIXES:")
    for path, line, snippet in prefixes:
        print(f"{path}:{line}: {snippet}")
    assert not RETIRED.intersection(definitions), "retired LCD macro redefined"
    assert not retired_uses, ("retired LCD macro still referenced", dict(retired_uses))
    print(f"{len(RETIRED)} retired LCD macro names absent from the complete inventory")
    print("LCD text inventory complete")

if __name__ == "__main__":
    main()
