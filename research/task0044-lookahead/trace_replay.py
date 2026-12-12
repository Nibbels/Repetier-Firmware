"""Replay XY/E series using firmware queue, Timer1 and physical E host bindings."""
import argparse
from pathlib import Path
import re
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


def with_capacity(src, dst, size, field):
    # Only the queue and fixture constants change in the temporary tree.
    body, hits = re.subn(rf"\buint8_t {field} = \d+;", f"uint8_t {field} = {size};", src.read_text())
    assert hits == 1
    dst.write_text(body)


def replay(paths, *, capacity=None, schedules=None, unpaced=None, diagonal=False, root=ROOT, env=None):
    # Use the maintained full executor overlay. Replace only its scenario
    # dispatch in a temporary copy. Each case gets fresh firmware state.
    with tempfile.TemporaryDirectory(prefix="rfx-trace-") as directory:
        tmp = Path(directory)
        (tmp/"research").symlink_to(root/"research")
        if capacity is None:
            (tmp/"Repetier").symlink_to(root/"Repetier")
        else:
            (tmp/"Repetier").mkdir()
            for src in (root/"Repetier").iterdir():
                dst = tmp/"Repetier"/src.name
                if src.name == "MoveQueue.h":
                    with_capacity(src, dst, capacity, "capacity")
                else:
                    dst.symlink_to(src)
        tests = tmp/"tests"
        tests.mkdir()
        for src in (root/"tests").iterdir():
            dst = tests/src.name
            if src.name == "pause-sense-offset.cpp" and capacity is not None:
                with_capacity(src, dst, capacity, "fixtureQueueCapacity")
            elif src.name == "start-line-motion-case.inc":
                body = src.read_text()
                if env and "RFX_DIAG_TRACE" in env:
                    compare = "        assert(fireAdvanceCompare());"
                    assert body.count(compare) == 1
                    body = body.replace(compare, """        const auto previousReverse=Extruder::current->reversePulses;
        assert(fireAdvanceCompare());
        if (Extruder::current->reversePulses!=previousReverse)
            std::fprintf(stderr,"E-timer tick=%llu\\n",
                (unsigned long long)(elapsedCpu-(uint64_t(ticks)*64+timer0Phase)));""")
                dst.write_text(body + "\n" + (root/"research/task0044-lookahead/trace_replay.inc").read_text())
            elif src.name == "start-line-motion.py":
                text = src.read_text()
                key = '    if (!std::strcmp(argv[1],"prime-motion-complete")'
                assert text.count(key) == 1
                entry = "trace(true)" if schedules is not None else "trace(false)"
                if diagonal:
                    entry = "trace(false,true)"
                text = text.replace(key, '    if (!std::strcmp(argv[1],"trace")) { '+entry+'; return 0; }\n'+key)
                start = text.index('        for scenario in ("prime-motion-complete"')
                end = text.index("''' + py[end:]", start)
                dst.write_text(text[:start] + '''        for line in sys.stdin:
            subprocess.run([str(executable), "trace"], input=line, text=True, check=True, timeout=30)
''' + text[end:])
            else:
                dst.symlink_to(src)
        lines = unpaced if unpaced is not None else (cases(paths) if schedules is None else schedules)
        return subprocess.run([sys.executable, "-B", tests/"start-line-motion.py"],
                              input="".join(lines), text=True, check=True, cwd=tmp, env=env,
                              stdout=subprocess.PIPE if schedules is not None or unpaced is not None else None).stdout


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*", help="Local metric G-code. Always run the synthetic control.")
    replay(parser.parse_args().paths)
