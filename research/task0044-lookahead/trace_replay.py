"""Replay XY/E series using firmware queue, Timer1 and physical E host bindings."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from trace_profile import longest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEVELS = (0, 20, *range(24, 33), 35, 40)


def cases(paths):
    # Synthetic 50 um control from the G1 fixture for comparison.
    series = [(0, (10, 10, 0), [(10+i/20, 10, i/500, 3600) for i in range(1, 1001)])]
    for limit in (50, 100):
        run = max((longest(p, limit) for p in paths), key=len, default=[])
        if run:
            series.append((limit, run[0][:3], [r[3:7] for r in run]))
    for limit, start, targets in series:
        values = " ".join(" ".join(map(str, row)) for row in (start, *targets))
        for carry in ((0, 0.25) if limit else (0,)):
            for advance in LEVELS:
                yield f"{limit} {len(targets)} {carry} {advance} {values}\n"


def replay(paths):
    # Use the maintained full executor overlay. Replace only its scenario
    # dispatch in a temporary copy. Each case gets fresh firmware state.
    with tempfile.TemporaryDirectory(prefix="rfx-trace-") as directory:
        tmp = Path(directory)
        for folder in ("Repetier", "research"):
            (tmp/folder).symlink_to(ROOT/folder)
        tests = tmp/"tests"
        tests.mkdir()
        for src in (ROOT/"tests").iterdir():
            dst = tests/src.name
            if src.name == "start-line-motion-case.inc":
                dst.write_text(src.read_text() + "\n" + (HERE/"trace_replay.inc").read_text())
            elif src.name == "start-line-motion.py":
                text = src.read_text()
                key = '    if (!std::strcmp(argv[1],"prime-motion-complete")'
                assert text.count(key) == 1
                text = text.replace(key, '    if (!std::strcmp(argv[1],"trace")) { trace(); return 0; }\n'+key)
                start = text.index('        for scenario in ("prime-motion-complete"')
                end = text.index("''' + py[end:]", start)
                dst.write_text(text[:start] + '''        for line in sys.stdin:
            subprocess.run([str(executable), "trace"], input=line, text=True, check=True, timeout=30)
''' + text[end:])
            else:
                dst.symlink_to(src)
        subprocess.run([sys.executable, "-B", tests/"start-line-motion.py"],
                       input="".join(cases(paths)), text=True, check=True, cwd=tmp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*", help="Local metric G-code. Always run the synthetic control.")
    replay(parser.parse_args().paths)
