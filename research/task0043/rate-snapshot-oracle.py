"""Task0043 host-only sampled active-slot E-rate sensitivity.
Read the independent interval witness of the existing actual motion replay.
No runtime rate observer, ADC weighting or material-output inference.
"""
from dataclasses import dataclass
from math import ceil, isfinite
from pathlib import Path
import sys

CPU = 16000000


@dataclass(frozen=True)
class Interval:
    start: int
    duration: int
    eligible: int  # snapshot gate, not independent future continuity
    stage: int     # independently qualified actual stage interval
    e: int
    primary: int
    period: int    # already armed primary period, not measured duration
    base: int      # independent actual base+ECMP admission count
    reverse: int

    @property
    def end(self):
        return self.start + self.duration

    @property
    def rate(self):
        if not self.eligible or not (0 < self.e <= self.primary and self.period > 0):
            return None
        return self.e / (self.primary * self.period)  # E steps per CPU clock


def verify(rows):
    previous = None
    for w in rows:
        assert w.start >= 0 and w.duration > 0 and w.eligible in (0, 1)
        assert w.stage in (0, 1, 2, 3) and 0 <= w.base <= 2 and 0 <= w.reverse <= 2
        assert previous is None or w.start >= previous.end
        if w.stage:
            # A missing candidate is a coverage loss, not an oracle
            # failure. This independent stage has fixed zero ECMP.
            assert not w.reverse and w.base<=1
        previous = w


def read(path):
    rows = []
    for line in Path(path).read_text().splitlines():
        fields = line.split()
        assert len(fields) == 10 and fields[0] == 'R', line
        rows.append(Interval(*map(int, fields[1:])))
    assert rows
    verify(rows)
    return rows


def windows(rows, target):
    # Diagnostic windows are independent of sampling cadence. Start on
    # actual boundaries after 250ms contiguous same-stage elapsed time;
    # close on first actual boundary at/after target. Never stitch gaps.
    result = []
    prior_stage = 0
    prior_end = -1
    stage_since = 0
    start = None
    count = 0
    for i, w in enumerate(rows):
        if w.stage != prior_stage or w.start != prior_end:
            stage_since = w.start
            start = None
            count = 0
        prior_stage, prior_end = w.stage, w.end
        if not w.stage or w.start - stage_since < CPU // 4:
            continue
        if start is None:
            start = i
        count += w.base - w.reverse
        if w.end - rows[start].start >= target:
            assert count > 0
            result.append((start, i+1, w.stage, count))
            start = None
            count = 0
    return result


def prefix(rows, cadence=0, phase=0):
    # Foreground sampling model: observe at first available boundary at
    # or after each fixed grid time; hold until another observation. The
    # dense comparator uses every boundary, not the independent base count.
    # Never infer an observation from a gap or future interval effect.
    estimated = [0.0]
    missing = [0]
    held = None
    due = rows[0].start + phase
    last_sample = None
    previous_end = None
    for w in rows:
        if previous_end is not None and w.start != previous_end:
            held = None
            last_sample = None
        if not cadence or w.start >= due:
            held = w.rate
            last_sample = w.start
            if cadence:
                due += ((w.start-due)//cadence+1)*cadence
        # No extrapolation across an unobserved long gap. Two nominal
        # periods is an illustrative diagnostic age budget, not selected.
        valid = held is not None and (not cadence or w.end-last_sample <= 2*cadence)
        estimated.append(estimated[-1] + (held*w.duration if valid else 0))
        missing.append(missing[-1] + (0 if valid else 1))
        previous_end = w.end
    return estimated, missing


def errors(wins, pref):
    sums, missing = pref
    result = {stage: [] for stage in (1, 2, 3)}
    rejects = {stage: 0 for stage in result}
    for a, b, stage, true in wins:
        if missing[b] != missing[a]:
            rejects[stage] += 1
            continue
        estimate = sums[b] - sums[a]
        error = abs(estimate-true)/true*100
        assert isfinite(error)
        result[stage].append(error)
    return result, rejects


def stats(xs):
    if not xs:
        return 'n=0 maePct=NA p95Pct=NA maxPct=NA'
    ys = sorted(xs)
    return (f'n={len(ys)} maePct={sum(ys)/len(ys):.4f} '
            f'p95Pct={ys[ceil(.95*len(ys))-1]:.4f} maxPct={ys[-1]:.4f}')


def report(rows):
    verify(rows)
    targets = {ms: windows(rows, ms*CPU//1000) for ms in (125, 500, 1000)}
    for sample_ms in (0, 10, 25, 50, 125):
        cadence = sample_ms*CPU//1000
        phases = [0] if not cadence else [i*cadence//16 for i in range(16)]
        pool = {(ms, stage): [] for ms in targets for stage in (1, 2, 3)}
        lost = {k: 0 for k in pool}
        for phase in phases:
            pref = prefix(rows, cadence, phase)
            for ms, wins in targets.items():
                values, rejected = errors(wins, pref)
                for stage in (1, 2, 3):
                    pool[ms, stage].extend(values[stage])
                    lost[ms, stage] += rejected[stage]
        for (ms, stage), values in pool.items():
            assert len(values)+lost[ms, stage] == len(phases)*sum(w[2]==stage for w in targets[ms])
            print(f'Task0043 rate snapshot: sampleMs={sample_ms} phases={len(phases)} '
                  f'windowMs={ms} stage={stage} rejected={lost[ms,stage]} {stats(values)} PASS')


def control(alias=False):
    # Each 10-primary-slot segment has the declared integer E total.
    # Independent pulse schedule: low delivers one, high delivers nine.
    rows = []
    for i in range(2000):
        local = i % 10
        e = 9 if alias and (i//10)%2 else 1
        base = int(local < e)
        rows.append(Interval(i*16000,16000,1,1,e,10,16000,base,0))
    verify(rows)
    return rows


def self_test():
    for alias in (False, True):
        rows = control(alias)
        wins = windows(rows, 500*CPU//1000)
        assert len(wins)==3
        dense, rejects = errors(wins, prefix(rows))
        assert not rejects[1] and max(dense[1]) < 1e-8
        sparse, rejects = errors(wins, prefix(rows,20*CPU//1000,0))
        assert not rejects[1]
        if alias:
            assert all(abs(v-80)<1e-8 for v in sparse[1])
        else:
            assert max(sparse[1]) < 1e-8
    # A missing actual interval resets windows and a missing candidate
    # snapshot cannot silently be integrated as zero E.
    rows = control()
    from dataclasses import replace
    rows[800] = replace(rows[800],eligible=0,stage=0)
    verify(rows)
    wins = windows(rows, 500*CPU//1000)
    assert all(not a<=800<b for a,b,_,_ in wins)
    raw = prefix(rows)
    assert raw[1][801]-raw[1][800]==1
    print('Task0043 rate snapshot controls: dense exact; sparse periodic alias 80%; gap/missing invalid PASS')


if __name__ == '__main__':
    self_test()
    if len(sys.argv) > 1:
        report(read(sys.argv[1]))
