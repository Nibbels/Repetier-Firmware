"""Task0043: actual M3912 exit chronology in the maintained lifecycle replay.

Compile only the four targeted cases from a private scratch tree. The
canonical shared runner continues to execute its complete unmodified
suite. The hook observes necessary exit premises; it is not a shipping
reference owner or physical terminal-cleanup proof.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-prime-outcome-") as directory:
        root = Path(directory)
        fw, ts = root / "Repetier", root / "tests"
        fw.mkdir()
        ts.mkdir()
        (root / "research").symlink_to(tests.parent / "research", target_is_directory=True)
        for source in firmware.iterdir():
            if source.name != "StartLine.cpp":
                (fw / source.name).symlink_to(source, target_is_directory=source.is_dir())
        start = (firmware / "StartLine.cpp").read_text(encoding="utf-8")
        anchor = "    const bool settled = Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume);"
        start = replace_once(start, anchor, anchor + "\n    task0043AfterPrimeWait(settled);")
        anchor = "        phase_ = Phase::Idle;"
        start = replace_once(start, anchor,
            "        task0043PrimeExit(settled, skipRequested());\n" + anchor)
        (fw / "StartLine.cpp").write_text(start, encoding="utf-8")
        for source in tests.iterdir():
            if source.name not in ("pause-sense-offset.cpp", "pause-sense-offset.py"):
                (ts / source.name).symlink_to(source, target_is_directory=source.is_dir())
        case = (tests / "pause-sense-offset.cpp").read_text(encoding="utf-8")
        anchor = "#include \"pause-sense-offset-firmware.inc\""
        case = replace_once(case, anchor, '#include "task0043-prime-outcome.inc"\n' + anchor)
        case = replace_once(case, "}\n\nvoid primeParameters() {",
            "    task0043CheckPrimeOutcome(skipAt,abortAt);\n}\n\nvoid primeParameters() {")
        anchor = "    else if (!std::strcmp(argv[1], \"prime-complete\"))\n        primeFlowCleanup(0, 0);"
        case = replace_once(case, anchor,
            '    else if (!std::strcmp(argv[1], "prime-late-terminal")) {\n'
            '        task0043LateTerminal=true;\n        primeFlowCleanup(0,0);\n    }\n' + anchor)
        (ts / "pause-sense-offset.cpp").write_text(case, encoding="utf-8")
        shared = (tests / "pause-sense-offset.py").read_text(encoding="utf-8")
        anchor = "        subprocess.run([*compile_replay, \"-o\", str(executable)], check=True)"
        assert shared.count(anchor) == 1
        tail = shared.index("\n\n\nif __name__", shared.index(anchor))
        shared = shared[:shared.index(anchor)] + anchor + """
        for scenario in ("prime-complete", "prime-skip", "prime-abort", "prime-late-terminal"):
            subprocess.run([str(executable), scenario], check=True, timeout=10)
""" + shared[tail:]
        (ts / "pause-sense-offset.py").write_text(shared, encoding="utf-8")
        subprocess.run([sys.executable, str(ts / "pause-sense-offset.py")], check=True)


if __name__ == "__main__":
    main()
