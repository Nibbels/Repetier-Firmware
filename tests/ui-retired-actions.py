#!/usr/bin/env python3
"""Retired RF panel actions and menu definitions must not regain maintained consumers."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RETIRED = (
    "UI_ACTION_RF_MIN_REPEATABLE",
    "UI_ACTION_RF_MAX_REPEATABLE",
    "UI_ACTION_RF_MIN_SINGLE",
    "UI_ACTION_RF_MAX_SINGLE",
    "UI_ACTION_RF_SET_SCAN_DELTA_X",
    "UI_ACTION_RF_SET_SCAN_DELTA_Y",
    "UI_ACTION_RF_SET_SCAN_XY_START",
    "UI_ACTION_RF_SET_SCAN_XY_END",
    "UI_ACTION_RF_RESET",
    "UI_ACTION_SET_E_ORIGIN",
    "UI_TEXT_SET_E_ORIGIN",
    "ui_menu_ext_origin",
    "ui_menu_quick",
    "UI_MENU_QUICK",
    "UI_MENU_QUICK_SETTINGS_ENTRY",
    "UI_TEXT_QUICK_SETTINGS",
    "UI_TEXT_GENERAL",
    "UI_ACTION_DIGIT_HOMING",
    "UI_TEXT_DIGIT_HOMING",
    "ui_menu_zero_digits_homing",
    "UI_ACTION_DIGIT_COMPENSATION",
    "UI_TEXT_DO_DIGIT_COMPENSATION",
    "ui_menu_digits_cmp",
)
SCOPES = (
    "Repetier", "tests", "tools", ".github", "flash_arduino.sh",
    ":(exclude)tests/ui-retired-actions.py",
)


def grep(pattern, scopes, whole_word=False):
    command = ["git", "grep", "-nI", "-E"]
    if whole_word:
        command.append("-w")
    result = subprocess.run(
        [*command, pattern, "--", *scopes], cwd=ROOT, text=True,
        encoding="utf-8", errors="replace", capture_output=True,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)
    return result.stdout


def main():
    # git grep covers all tracked files, not just the selected board's
    # preprocessor branches or the subset of sources compiled by host replays.
    for scope in ("Repetier", "tests", "tools", ".github"):
        if not subprocess.check_output(["git", "ls-files", "--", scope], cwd=ROOT):
            raise RuntimeError("Missing maintained scope: " + scope)
    pattern = "(" + "|".join(RETIRED) + ")"
    hits = grep(pattern, SCOPES, whole_word=True)
    if hits:
        raise AssertionError("Retired panel identifier reference(s):\n" + hits)

    # Report indirect name-generation candidates as review evidence; not every
    # token-paste or partial name is an action producer. Preserve historic
    # research inputs rather than rewriting detached historical witnesses.
    generated = grep(r"UI_ACTION.*##|##.*UI_ACTION", SCOPES)
    if generated:
        print("Action-name generation candidates:\n" + generated)
    historical = grep(pattern, ("research", "task0032"), whole_word=True)
    if historical:
        print("Historical/research token hits (review, not production):\n" + historical)
    print(f"Retired UI: {len(RETIRED)} identifiers absent from maintained source, tests and tools")


if __name__ == "__main__":
    main()
