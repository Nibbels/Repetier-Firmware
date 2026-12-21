"""Measure intermediate zero rates as well as empty queues on the ideal host.

Pass the baseline tree (4e487094 or equivalent), optionally the candidate.
All overlays use the baseline's trace fixture. A candidate is tested with
its own unmodified planner. Methods 0, 3 and 24 are the reference, the
two-slope adaptive proposal, and the complete-window 3/16 limit.
"""
from pathlib import Path
from itertools import product
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch
import random
import sys
import tempfile

if not __debug__ or len(sys.argv) not in (2,3):
    raise SystemExit('Pass the baseline checkout and optionally a candidate with assertions enabled')
spec=spec_from_file_location('pairs',Path(__file__).with_name('task0032-rise-pairs.py'))
pairs=module_from_spec(spec)
spec.loader.exec_module(pairs)


def schedules():
    for dx,seed,delay,gap,level in product([.0625,.11,.20],[4000,8000],
                                         [1300,2500,4000,8000],[0,150000],[0,20]):
        yield (dx,seed,delay,gap,level,0)
    yield from product(['alternating','blocks'],[4000,8000],[1300,2500,4000,8000],
                       [150000],[0,20],[1,17,31])
    for seed in [320044, 441932]:
        rng=random.Random(seed)
        seen=set()
        while len(seen)<512:
            dx=rng.choice([.05,.0625,.08,.10,.11,.15,.20,.25,'alternating','blocks'])
            warm=rng.randint(3,10)*1000
            delay=rng.randrange(900,5100,50)
            gap=rng.choice([0,90000,120000,150000,180000,220000,350000])
            offset=rng.randrange(0,47)
            key=dx,warm,delay,gap,offset
            if key in seen:
                continue
            seen.add(key)
            for level in [0,20]:
                yield (dx,warm,delay,gap,level,offset)


def planner(text):
    key='            const unsigned change=std::min'
    return pairs.sub(pairs.planner(text),key,"""
            if (methodForTest==24)
                cap=count==8 ? std::max(1U,3U*rate/16) : 31250;
""" + key)


def fixture(candidate):
    text=pairs.fixture((pairs.HERE/'trace_replay.inc').read_text())
    text=pairs.sub(text,'unsigned initial,offset,matched=0;',
                   'unsigned initial,offset,matched=0,zeros=0,lastZero=0;')
    key='            edge[j]=elapsedCpu;'
    text=pairs.sub(text,key,key+'''
            if (j>ends[1] && !StepExecutor::queuedRate) {++zeros; lastZero=j;}''')
    text=pairs.sub(text,r'%.9f %.9f %u %u\n',r'%.9f %.9f %u %u %u\n')
    text=pairs.sub(text,'jump8,resetsForTest,matched);',
                   'jump8,resetsForTest,matched,zeros-(lastZero==ends[n]));')
    if candidate:
        text=('static unsigned divisorForTest,holdForTest,methodForTest,'
              'deepForTest,limitedForTest,heldForTest,resetsForTest;\n'+text)
    return text


def run(root, trials, modes, candidate=False):
    jobs=[pairs.stimulus(t,(128 if m else 0,0,m)) for t in trials for m in modes]
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        for folder in ('research','tests'):
            (tmp/folder).symlink_to(root/folder)
        firmware=tmp/'Repetier'
        firmware.mkdir()
        for src in (root/'Repetier').iterdir():
            dst=firmware/src.name
            if src.name=='MotionPlanner.cpp' and not candidate:
                dst.write_text(planner(src.read_text()))
            else:
                dst.symlink_to(src)
        (tmp/'trace_replay.inc').write_text(fixture(candidate))
        with patch.multiple(pairs.trace_replay,ROOT=tmp,HERE=tmp):
            output=pairs.trace_replay.replay((),schedules=jobs)
    rows=[line.split()[1:] for line in output.splitlines() if line.startswith('rise ')]
    assert len(rows)==len(jobs) and all(len(r)==18 for r in rows)
    return iter(rows)


def main():
    trials=list(schedules())
    assert len(trials)==2240
    modes=(0,3,24)
    rows=run(pairs.ROOT,trials,modes)
    actual=run(Path(sys.argv[2]).resolve(),trials,[0],True) if len(sys.argv)==3 else None
    print('mm seed_us next_us pause_us L offset divisor hold method eligible limited held packed X E reverse drains ticks gap jump jump8 resetRisk matched stops')
    for t in trials:
        for mode in modes:
            row=next(rows)
            assert int(row[2])==mode and row[15:17]==['0','0']
            if not mode:
                original=row
            assert row[7:9]==original[7:9]
            if not int(row[4]):
                assert row[6:]==original[6:]
            if mode==24 and actual is not None:
                assert next(actual)[6:]==row[6:],t
            print(*t,*row)


if __name__=='__main__':
    main()
