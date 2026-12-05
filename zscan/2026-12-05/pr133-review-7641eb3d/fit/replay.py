"""Build and compare the two fit implementations under identical host arithmetic."""
from pathlib import Path
import argparse
import os
import subprocess
import tempfile

BASE = "9fb264ee63f16d806495b809f337a18eec6b6eb1"
HEAD = "72ecd72aa6961f769008e7bd2d8e948f6bfe55c2"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware_checkout", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        for sha, name in ((BASE, "base.h"), (HEAD, "head.h")):
            blob = subprocess.check_output(["git", "-C", str(args.firmware_checkout), "show",
                                            sha + ":Repetier/PressureMeasurement.h"])
            (dest / name).write_bytes(blob)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O2", "-ffp-contract=off",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", temp,
                        str(Path(__file__).with_name("compare.cpp")), "-o", str(dest / "compare")], check=True)
        subprocess.run([str(dest / "compare")], check=True)
