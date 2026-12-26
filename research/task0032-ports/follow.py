"""Use the pinned production E clock test's real owner and register adapter."""

from pathlib import Path
import os
import runpy
import subprocess
import sys
import tempfile

if not __debug__ or len(sys.argv) != 2:
    raise SystemExit("Supply the clean ce532c78 checkout with assertions enabled")
root = Path(sys.argv[1]).resolve()
sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
assert sha == "ce532c78757fd675aa8905cb166600bee2ee52e3"
assert not subprocess.check_output(
    ["git", "status", "--porcelain", "--", "tests", "Repetier"], cwd=root
)
cpp = runpy.run_path(str(root / "tests/e-clock-owner.py"))["cpp"]
prefix, marker, _ = cpp.partition("static void settle(")
assert marker and "void ExtrusionOutput::serviceTimerCompare()" in prefix
with tempfile.TemporaryDirectory() as work:
    src = Path(work) / "follow.cpp"
    handoff = Path(__file__).with_name("handoff.inc").read_text()
    admission = Path(__file__).with_name("admission.inc").read_text()
    src.write_text(prefix + admission + handoff + Path(__file__).with_suffix(".inc").read_text())
    exe = src.with_suffix("")
    subprocess.run(
        [
            os.environ.get("CXX", "c++"),
            "-std=c++11",
            "-O3",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fsanitize=undefined",
            "-fno-sanitize-recover=all",
            "-I",
            str(root / "Repetier"),
            "-I",
            str(root / "tests"),
            str(src),
            "-o",
            str(exe),
        ],
        check=True,
    )
    subprocess.run([str(exe)], check=True, timeout=180)
