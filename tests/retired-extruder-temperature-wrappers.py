#!/usr/bin/env python3
"""CU-029: obsolete temperature wrappers must not survive as hidden consumers.

Tracked-source inventory complements the normal four-board builds. Include
maintained fixtures and tools, not detached research/evidence snapshots.
"""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RETIRED = ("hasActiveHotendTarget", "getHeatedBedTemperature")
SCOPES = (
    "Repetier", "tests", "tools", ".github", "flash_arduino.sh",
    ":(exclude)tests/retired-extruder-temperature-wrappers.py",
)


def grep(pattern, scopes, whole_word=False):
    args = ["git", "grep", "-nI", "-E"]
    if whole_word:
        args.append("-w")
    result = subprocess.run(
        [*args, pattern, "--", *scopes], cwd=ROOT, text=True,
        encoding="utf-8", errors="replace", capture_output=True,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    return result.stdout


def main():
    for scope in ("Repetier", "tests", "tools", ".github"):
        if not subprocess.check_output(["git", "ls-files", "--", scope], cwd=ROOT):
            raise RuntimeError("Missing maintained scope: " + scope)
    pattern = "(" + "|".join(RETIRED) + ")"
    hits = grep(pattern, SCOPES, whole_word=True)
    if hits:
        raise AssertionError("Retired temperature-wrapper reference(s):\n" + hits)
    # Report candidate token-paste spellings for review, without changing
    # unrelated macros or rewriting detached historical witness inputs.
    generated = grep(r"(HotendTarget|BedTemperature).*##|##.*(HotendTarget|BedTemperature)", SCOPES)
    if generated:
        print("Possible generated-name candidates:\n" + generated)
    historical = grep(pattern, ("research", "task0032"), whole_word=True)
    if historical:
        print("Detached/historical token hits (review, not production):\n" + historical)
    print("CU-029: both retired wrappers absent from maintained source, tests and tools")


if __name__ == "__main__":
    main()
