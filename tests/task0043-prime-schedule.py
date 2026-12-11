"""Task0043: compare actual M3912 producer with a test-only speed schedule.

No firmware changes or motion execution. All queue/periodic calls are
fixtures. The conditioning boolean is external and NOT a production proof.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review StartLine source anchor: {old!r}")
    return source.replace(old, new, 1)


def extract(source):
    start = source.index("struct Settings {")
    end = source.index("\n};", start) + len("\n};")
    functions = source.index("enum PrimeAxes : uint8_t")
    stop = source.index("\nstruct ExtrusionState", functions)
    return source[start:end] + "\n\n" + source[functions:stop]


def candidate(source):
    source = replace_once(source,
        "    if (PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY))\n"
        "        != QueueMoveResult::Rejected)",
        "    const auto result=PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,false,axes & (PrimeX | PrimeY));\n"
        "    task0043ObservePrimeResult(result);\n"
        "    if (result != QueueMoveResult::Rejected)")
    source = replace_once(
        source,
        "        for (float progress = 0.0025f; progress <= 1.0f; progress += 0.0025f) {",
        """        // External conditioning witness; producer-side scheduling only.
        const auto schedule = PrimeSchedule::plan(length, settings.speed, 1726,
                                                   line == 1 && f.conditioned);
        uint16_t segment = 0;
        for (float progress = 0.0025f; progress <= 1.0f; progress += 0.0025f) {""",
    )
    return replace_once(
        source,
        "                                  0.0f, startE + (e - startE) * progress, settings.speed);",
        "                                  0.0f, startE + (e - startE) * progress, schedule.feed(segment++, settings.speed));",
    )


def main():
    tests = Path(__file__).resolve().parent
    original = extract((tests.parent / "Repetier" / "StartLine.cpp").read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="rfx-task0043-prime-schedule-") as directory:
        build = Path(directory)
        (build / "prime-original.inc").write_text(original, encoding="utf-8")
        (build / "prime-scheduled.inc").write_text(candidate(original), encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"prime-schedule-{tools}"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                "-fno-sanitize-recover=all", "-I", str(build),
                "-I", str(tests.parent / "Repetier"), f"-DNUM_EXTRUDER={tools}",
                str(tests / "task0043-prime-schedule.cpp"), "-o", str(exe),
            ], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
