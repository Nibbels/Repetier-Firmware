"""Small controlled comparison on the current production host replay.

Nothing is compiled into an AVR image. Delays count from prior publication.
Run each candidate on the same otherwise unchanged disposable source tree.
"""

from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

POLICIES = ("reference", "floor", "pair", "both")
XY = 152.38


def replace(text, key, new):
    assert text.count(key) == 1, key
    return text.replace(key, new)


def variant(text, policy):
    assert policy in POLICIES
    if policy in ("floor", "both"):
        # Three 512-clock periods per primary step as a fixed input to the
        # old negative weights. Take max across T as well as below it.
        key = "paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);"
        text = replace(text, key, """(ordinaryHost && queuedEntries < 2 && move.primaryAxis <= Y_AXIS &&
         !move.isZMove() && ShortRun::accepts(primarySteps)) ?
            RMath::max(float(F_CPU)*lookahead.distance/feedrate,
                       queuedEntries ? 375000.0f - 768.0f * primarySteps :
                                       750000.0f - 3072.0f * primarySteps) :
            """ + key)
    if policy in ("pair", "both"):
        text = replace(text, "(queued==1 && intervals==1)", "(queued<=2 && intervals==1)")
        text = replace(text, "if (queued==1) {",
                       "if (queued==1 || (queued==2 && count==1 && !rate)) {")
    return text


def cases():
    # Earlier counterexamples and the current 98 mm/s path. All cases
    # begin at rest with no staged lead. Keep E and X rounding separate.
    for n, f, spacing, batch, pause in product(
            (8, 16, 30, 31, 38, 64), (600, 3600, 5880), (1100, 4000, 12000, 20000),
            (2, 4, 8, 16), (0, 64000, 80000, 150000)):
        yield n, f, spacing, batch, pause


def stimulus(case):
    n, feed, spacing, batch, pause = case
    fields = [1, 96, 0, 20, 10, 10, 0, 0, 0, 0]
    for i in range(96):
        if i:
            fields.append(spacing + (0 if i%batch else pause))
        distance = (i+1)*n/XY
        fields.extend((10+distance, 10, distance/16, feed))
    return " ".join(map(str, fields)) + "\n"


def run(root, policy, mixed=False):
    import trace_replay

    directory = root / "research/task0044-lookahead"
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        for folder in ("tests", "research"):
            (tmp/folder).symlink_to(root/folder)
        (tmp/"Repetier").mkdir()
        for src in (root/"Repetier").iterdir():
            dst = tmp/"Repetier"/src.name
            if src.name == "MotionPlanner.cpp":
                dst.write_text(variant(src.read_text(), policy))
            else:
                dst.symlink_to(src)
        with patch.object(trace_replay, "ROOT", tmp):
            if mixed:
                import mixed_refill

                return mixed_refill.main()
            fixture = directory/"trace_replay.inc"
            code = replace(fixture.read_text(), "0.f,256.f", "0.f,280.f")
            code = replace(code, "for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);",
                           "assert(!ring.count());")
            (tmp/fixture.name).write_text(code)
            with patch.object(trace_replay, "HERE", tmp):
                result = trace_replay.replay((), schedules=map(stimulus, cases()))
        outputs = [tuple(map(int, row.split()[1:])) for row in result.splitlines()
                   if row.startswith("timed ")]
        for inputs, outputs_row in zip(cases(), outputs, strict=True):
            assert len(outputs_row) == 7 and outputs_row[0] == inputs[0] * 96
            print(*inputs, *outputs_row)


def read(file):
    results = {}
    for case, line in zip(cases(), file.read_text().splitlines(), strict=True):
        row = tuple(map(int, line.split()))
        assert len(row) == 12 and row[:5] == case
        n, feed, spacing, batch, pause = case
        assert row[5] == 96*n and abs(row[6] - 96*n/XY*280/16) < 0.501
        assert min(row[7:]) >= 0 and row[-1] >= row[-2] > 0
        # The four batch lengths without extra pauses give identical
        # stimuli. Keep them as a determinism check and count only once.
        key = (n, feed, spacing, batch if pause else 0, pause)
        assert results.setdefault(key, row[5:]) == row[5:]
    assert len(results) == 936
    return results


def compare(directory):
    base = read(directory / "reference.rows")
    for policy in POLICIES[1:]:
        test = read(directory / (policy + ".rows"))
        assert all(test[k][:2] == base[k][:2] for k in base)
        for feed in (None, 5880):
            keys = [k for k in base if not feed or k[1] == feed]
            print(policy, feed or "all", len(keys))
            for i, metric in enumerate(("reverse", "empty", "stops", "gap", "time"), 2):
                diff = [test[k][i] - base[k][i] for k in keys]
                print(metric, "worse", sum(d > 0 for d in diff), "better", sum(d < 0 for d in diff))
            worst = max(keys, key=lambda k: test[k][-1] / base[k][-1])
            print("max time ratio", test[worst][-1] / base[worst][-1], worst)
        for case in ((38, 600, 20000, 8, 150000), (16, 3600, 4000, 2, 80000),
                     (16, 3600, 4000, 2, 64000), (30, 5880, 12000, 16, 64000)):
            print(case, base[case], test[case])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("Pass qualification checkout, policy and optional mixed, or compare and row directory")
    if sys.argv[1] == "compare":
        assert len(sys.argv) == 3
        compare(Path(sys.argv[2]))
        sys.exit(0)
    checkout = Path(sys.argv[1]).resolve()
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() == (
        "ce532c78757fd675aa8905cb166600bee2ee52e3"
    )
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "tests",
                                        "research", "Repetier"], cwd=checkout)
    sys.path.insert(0, str(checkout/"research/task0044-lookahead"))
    assert sys.argv[2] in POLICIES
    assert sys.argv[3:] in ([], ["mixed"])
    run(checkout, sys.argv[2], bool(sys.argv[3:]))
