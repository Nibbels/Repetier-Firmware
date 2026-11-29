#!/usr/bin/env python3
"""Check scan range semantics and exactly one libc draw per nonempty range."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r"""
#include <cassert>
#include <cstdlib>
#include "ScanRandom.h"

int main() {
    const long bounds[][2] = {{-3, 3}, {1, 21}, {2, 22}, {2, 2}, {7, 1}, {-5, -4}};
    long expected[600];
    srandom(1);
    for (unsigned i=0; i<600; ++i) {
        const long first = bounds[i%6][0], end = bounds[i%6][1];
        expected[i] = end <= first ? first : first + random() % (end-first);
    }
    const long next = random();
    srandom(1);
    for (unsigned i=0; i<600; ++i)
        assert(scanRandomRange(bounds[i%6][0], bounds[i%6][1]) == expected[i]);
    assert(random() == next);
}
"""

with TemporaryDirectory(prefix="rfx-scan-random-") as directory:
    src = Path(directory) / "test.cpp"
    exe = Path(directory) / "test"
    src.write_text(PROGRAM)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "Repetier"),
                    str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
