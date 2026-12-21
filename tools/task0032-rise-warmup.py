"""Redistribute four real warmup waits without adding any startup ticks.

Pass the same 4e487094 fixture checkout as task0032-rise-stops.py, optionally
followed by a checkout whose production firmware should execute. Motors are
ready. Start with an empty ring and the normal, elapsed relaxation delay.
Apply each distribution at every actual warmup, including after drains.
This is the ideal host with no AVR instruction, UART, CMP or IRQ timing costs.
"""
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

probe = runpy.run_path(str(Path(__file__).with_name('task0032-rise-stops.py')))
pairs = probe['pairs']
sub = pairs.sub

# Durations in CPU clocks, indexed by chronological warmup retirement.
WAITS = (
    (100000, 100000, 100000, 100000),
    (150000, 150000, 50000, 50000),
    (125000, 125000, 125000, 25000),
    (112500, 112500, 112500, 62500),
    (100000, 100000, 125000, 75000),
)


def fixture():
    body = probe['fixture'](True)
    body = sub(body, '    Printer::extrusionOutput.postponeRelaxation();',
               '    assert(Printer::extrusionOutput.relaxDelayElapsed());')
    body = sub(body, '    for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);',
               '    assert(!ring.count());')
    table = ',\n'.join('        {' + ','.join(map(str, waits)) + '}' for waits in WAITS)
    key = '    unsigned ends[257]={};'
    body = sub(body, key, key + '''
    static_assert(F_CPU==16000000 && MoveQueue::warmupLines==4 &&
                  MoveQueue::warmupDelayTicks==100000, "warmup contract");
    constexpr uint32_t waits[][4]={
''' + table + '''
    };
    assert(!holdForTest && !divisorForTest && methodForTest<sizeof(waits)/sizeof(waits[0]));
    unsigned n1Rate=65535, n2Rate=65535, n2Depth=0, before2=0, before3=0;
    uint64_t dueWarmup=0;''')
    key = '            edge[j]=elapsedCpu;'
    body = sub(body, key, key + '''
            if (j==ends[1]) n1Rate=StepExecutor::queuedRate;
            if (j==ends[2]) { n2Rate=StepExecutor::queuedRate; n2Depth=ring.count(); }''')
    key = '        if (m.isWarmUp()) { ++warmups; return; }'
    body = sub(body, key, '''
        if (m.isWarmUp()) {
            // The producer cannot reuse this retired slot until tick() returns.
            const unsigned index=warmups%4;
            assert(m.getWaitForXLinesFilled()==3-index && nextTimer1==100000);
            if (!warmups || index) assert(elapsedCpu==dueWarmup);
            if (methodForTest) nextTimer1=waits[methodForTest][index];
            dueWarmup=elapsedCpu+nextTimer1;
            ++warmups;
            if (warmups==4) assert(dueWarmup==400000);
            return;
        }''')
    key = '        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;'
    body = sub(body, key, '''
        if (i==1) before2=ring.count();
        if (i==2) before3=ring.count();
''' + key + '''
        if (!i) assert(ring.count()==5 && ring.slot(ring.readIndex()).isWarmUp());''')
    key = '        assert(ends[n]==xyPulseRise[X_AXIS] && worst>0);'
    return sub(body, key, key + r'''
        assert(warmups && !(warmups%4) && n1Rate<=31250 && n2Rate<=31250);
        std::printf("warmup %u %u %u %u %u %u\n",warmups/4,before2,before3,n1Rate,n2Rate,n2Depth);''')


def replay(root, trials):
    assert all(len(w)==4 and min(w)>0 and sum(w)==400000 for w in WAITS)
    jobs = [pairs.stimulus(trial, (0,0,i)) for trial in trials for i in range(len(WAITS))]
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        (tmp/'trace_replay.inc').write_text(fixture())
        with patch.multiple(pairs.trace_replay, ROOT=root, HERE=tmp):
            output = pairs.trace_replay.replay((), schedules=jobs)
    rows = [line.split()[1:] for line in output.splitlines() if line.startswith('rise ')]
    starts = [line.split()[1:] for line in output.splitlines() if line.startswith('warmup ')]
    assert len(rows)==len(starts)==len(jobs)
    for k,(row,start) in enumerate(zip(rows,starts)):
        i = k % len(WAITS)
        assert len(row)==18 and len(start)==6 and int(row[2])==i
        assert row[15:17]==['0','0']
        if not i:
            original = row
        assert row[7:9]==original[7:9]
        trial = trials[k//len(WAITS)]
        # No foreground overlap. Timer wins ties. The 10 mm lead is still
        # waiting when N2 and N3 are admitted at 3..10 and 6..20 ms.
        for j in (1,2):
            at = trial[1]*16*j
            retained = sum(sum(WAITS[i][:h])>at for h in range(4))
            assert int(start[j])==j+retained
        yield (*trial, '-'.join(map(str,WAITS[i])), *start, *row[6:15], row[17])


def main():
    root = Path(sys.argv[-1]).resolve()
    trials = list(probe['schedules']())
    assert len(trials)==2240
    print('mm seed_us next_us pause_us L offset waits groups before2 before3 n1Rate n2Rate n2Depth packed X E reverse drains ticks gap jump jump8 stops')
    for row in replay(root, trials):
        print(*row)


if __name__=='__main__':
    main()
