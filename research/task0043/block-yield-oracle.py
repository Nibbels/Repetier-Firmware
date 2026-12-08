"""Task0043 offline block-retirement yield on the maintained ADC event trace.

Only the fixture's fixed Free/8Hz stretches are eligible. Motion, physical
settlement, force and commit are NOT observed. Each publication carries its
actual host-model submission/read timestamps; no invented ADC samples.
"""
from dataclasses import dataclass
from pathlib import Path
import sys


@dataclass(frozen=True)
class Aperture:
    start: int
    end: int
    seq: int
    epoch: int

    @property
    def weight(self):
        return self.end - self.start


def runs_from_trace(trace):
    # These are explicit inputs of task0043-adc-events.cpp, NOT new
    # firmware admission rules. Exclude slow rate and scanner hold/ready.
    regions = ((0, 5000), (9500, 11000), (22000, 60000))
    def epoch(i):
        return next((e for e, (a, b) in enumerate(regions) if a <= i < b), -1)

    lines = trace.splitlines()
    assert len(lines) == 60001 and lines[-1].startswith(b"ADC events PASS:")
    runs = []
    run = []
    pending = None
    last_now = None
    last_seq = None
    for i, line in enumerate(lines[:-1]):
        fields = tuple(map(int, line.split(b",")))
        assert len(fields) == 18
        index, now, events, status, _, present, started, read, seq = fields[:9]
        assert index == i and events in (0, 1, 2, 3, 4)
        assert last_now is None or (now-last_now) % 2**32 == 1
        last_now = now
        if events & 4:
            if run:
                runs.append(run)
                run = []
            pending = None
        if events & 2:
            assert present and read == now and pending is not None
            start, start_clock = pending
            pending = None
            assert started == start_clock and (read-started) % 2**32 == i-start
            assert last_seq is None or (seq-last_seq) % 65536 == 1
            last_seq = seq
            assert 0 < i-start <= 200
            e = epoch(start)
            if e < 0 or e != epoch(i):
                if run:
                    runs.append(run)
                    run = []
            else:
                w = Aperture(start, i, seq, e)
                if run and (run[-1].end != start or run[-1].epoch != e or
                            (seq-run[-1].seq) % 65536 != 1):
                    runs.append(run)
                    run = []
                run.append(w)
        # A combined event closes the OLD conversion first.
        if events & 1:
            assert pending is None
            pending = (i, now)
    if run:
        runs.append(run)
    assert runs
    return runs


def compare(runs, target, skip_overlap):
    completed = observed = skipped = partial = 0
    largest = 0
    for run in runs:
        weight = 0
        skip = False
        for i, w in enumerate(run):
            assert w.weight > 0
            assert i == 0 or (w.start == run[i-1].end and w.epoch == run[i-1].epoch
                              and (w.seq-run[i-1].seq) % 65536 == 1)
            if skip:
                # In a contiguous run, next Started is simultaneous with
                # final Published. Decision retirement occurs after that visit.
                skipped += w.weight
                skip = False
                continue
            weight += w.weight
            if weight >= target:
                completed += 1
                observed += weight
                largest = max(largest, weight)
                weight = 0
                skip = skip_overlap
        partial += weight
    assert observed + skipped + partial == sum(w.weight for run in runs for w in run)
    return completed, observed, skipped, partial, largest


def self_test():
    # Independent integer count oracle for every uniform run length.
    for count in range(1, 101):
        run = [Aperture(i*125, (i+1)*125, (65534+i) % 65536, 0) for i in range(count)]
        for k in range(1, 9):
            for skip in (False, True):
                b = count//k if not skip else (count+1)//(k+1)
                lost = min(b, count-b*k) if skip else 0
                assert compare([run], k*125, skip) == (
                    b, b*k*125, lost*125, (count-b*k-lost)*125, k*125 if b else 0)
    # Unequal apertures: independent weighted calculation. A split or
    # context change cannot complete a partly collected previous block.
    t = [0, 130, 300, 490, 625, 800, 935, 1100, 1275]
    run = [Aperture(a,b,i,0) for i,(a,b) in enumerate(zip(t,t[1:]))]
    assert compare([run],500,False) == (2,1275,0,0,650)
    assert compare([run],500,True) == (1,625,175,475,625)
    assert compare([run[:2],run[2:4]],500,True) == (0,0,0,625,0)
    print("Task0043 block yield controls: 1600 uniform cases, unequal apertures and split reset PASS")


def report(trace):
    runs = runs_from_trace(trace)
    count = sum(map(len, runs))
    total = sum(w.weight for run in runs for w in run)
    print(f"Task0043 block yield trace: runs={len(runs)} apertures={count} totalMs={total} "
          f"runLengths={','.join(str(len(run)) for run in runs)}")
    for target in (250, 500, 1000):
        for skip in (False, True):
            b, used, lost, partial, largest = compare(runs, target, skip)
            # Independently derive counts for the qualified normal
            # 129ms uniform apertures of these exact fixture regions.
            assert all(w.weight == 129 for run in runs for w in run)
            k = (target+128)//129
            counts = [len(run)//k if not skip else (len(run)+1)//(k+1) for run in runs]
            loss = sum(min(n, len(run)-n*k) for run,n in zip(runs,counts)) if skip else 0
            assert b == sum(counts) and used == b*k*129 and lost == loss*129
            print(f"Task0043 block yield: targetMs={target} skipOverlap={int(skip)} blocks={b} "
                  f"usedMs={used} skippedMs={lost} partialMs={partial} "
                  f"maxBlockMs={largest} coveragePct={100*used/total:.4f} PASS")


if __name__ == "__main__":
    self_test()
    report(Path(sys.argv[1]).read_bytes())
