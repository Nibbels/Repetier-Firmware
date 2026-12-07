#!/usr/bin/env python3
"""Verify the retired Arduino CMake SDK modules have no live consumers.

The standard native/canonical/CMake/pair workflows remain the build proof.
This additional source-inventory check runs in the existing host suite.
"""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve().relative_to(ROOT).as_posix()
ARCHIVE = "https://github.com/Nibbels/Repetier-Firmware/tree/fff85c49e71a8505be1ccd98c28c1bb5dd6a5a6c/Repetier/cmake"
PATTERN = (r"ArduinoToolchain|Platform[/\\]Arduino\.cmake|ARDUINO_SDK_PATH|"
           r"generate_arduino_(firmware|library)|CMAKE_SYSTEM_NAME[[:space:]]+Arduino|"
           r"Repetier[/\\]cmake([/\\]|[^[:alnum:]_]|$)|CMAKE_TOOLCHAIN_FILE|"
           r"arduino-cmake")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


tracked = git("ls-files", "-z").split(b"\0")
assert not git("ls-files", "-z", "--", "Repetier/cmake"), "Retired module path still tracked"
scan = subprocess.run(
    ["git", "-c", "core.quotepath=false", "grep", "-n", "-I", "-i", "-E",
     PATTERN, "--", ".", ":(exclude)" + SELF],
    cwd=ROOT, capture_output=True, text=True, errors="replace")
assert scan.returncode in (0, 1), scan.stderr

historical = []
unexpected = []
for hit in scan.stdout.splitlines():
    path, line, content = hit.split(":", 2)
    if path == "docs/native-avr.md" and ARCHIVE in content and content.startswith("The former Arduino-CMake"):
        historical.append(hit)
    elif (path.startswith(("coordination/", "task0032/", "research/", "audits/"))
          and Path(path).suffix.lower() in (".md", ".rst", ".txt", ".json", ".jsonl", ".log")):
        # Explicit historical/coordination records are not build inputs.
        # Do not silently exclude scripts or production/source files.
        historical.append(hit)
    else:
        unexpected.append(hit)

print("Retired Arduino CMake reference inventory (%d tracked files, text matches):" %
      sum(bool(p) for p in tracked))
for hit in historical:
    print("  retained provenance/coordination:", hit)
assert not unexpected, "Unreviewed retired-toolchain references:\n" + "\n".join(unexpected)
assert any(hit.startswith("docs/native-avr.md:") and ARCHIVE in hit for hit in historical), "Missing immutable source/notice link in active build guide"
print("Retired Arduino CMake: no tracked module files or unreviewed live references PASS")
