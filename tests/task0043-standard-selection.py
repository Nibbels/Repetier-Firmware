"""Task0043: actual positive selection owner and unchanged record layout.

This supersedes the old private P0/AutoStart/activation comparison. Actual
job/home lifetimes, panel/store failures and full EEPROM transactions are
exercised by the maintained lifecycle, limits and load/storage runners.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    live = (fw / "EepromZoneLive.cpp").read_text(encoding="utf-8")
    # Production keeps selective persistence and the full apply owner.
    # This test-only reverse projection observes the restored record; it
    # does not restore the retired production bulk encoder.
    projection = (tests / "eeprom-storage.cpp").read_text(encoding="utf-8")
    fragments = {
        "standard-decode.inc": section(live.split("bool LiveSettings::applyBlock(", 1)[1],
                                       "    case SenseOffset: {", "    case Pressure: {"),
        "standard-encode.inc": section(projection, "    case SenseOffset: {", "    case Pressure: {"),
    }
    with TemporaryDirectory(prefix="rfx-task0043-standard-selection-") as temp:
        build = Path(temp)
        for name, source in fragments.items():
            (build / name).write_text(source, encoding="utf-8")
        for name in ("selection-domain", "standard-selection"):
            exe = build / name
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                            str(tests / ("task0043-" + name + ".cpp")), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
