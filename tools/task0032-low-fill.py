"""Reproduce the low-fill comparisons with the actual production sources.

Pass a source tree and one of basic, extended, wide, jump, switch, startup or burst. Optional third
argument linear or short applies a rejected policy to a disposable copy
of #303/#304. Use the same script on both trees. See task0032-print-sweep
for the meaning of the first twenty counters. No real-time claims.
"""
from pathlib import Path
from hashlib import sha256
import json
import runpy
import sys
import tempfile

SWEEP = runpy.run_path(str(Path(__file__).with_name('task0032-print-sweep.py')))
SIZES = dict(basic=2017,extended=2394,wide=1152,jump=432,switch=896)
UNPRIMED = dict(startup=612,burst=8400)


def cases(group):
    if group=='startup':
        for us in (1000,4000,8000,10000,12000,14000,15000,16000,18000,20000,
                   22000,23000,24000,25000,30000,40000,50000):
            for batch in (2,4,8,16):
                for gap in (0,16000,32000,64000,80000,96000,120000,150000,250000):
                    yield 'coldstart',50,60,us,batch,gap,'straight',20
    if group=='burst':
        for steps in (2,3,7,8,12,16,24,25,32,38,48,64):
            for us in (1100,4000,8000,15000,24000,25000,30000,50000,80000,125000):
                for batch in (2,3,4,5,8,16,32):
                    for gap in (0,16000,64000,80000,100000,120000,150000,200000,250000,500000):
                        yield 'unprimed',steps,60,us,batch,gap,'straight',20
    if group=='basic':
        yield from SWEEP['cases']()
    if group=='extended':
        for adv in (0,20):
            for chord in (40,50,80,110,130,140,160):
                for us in range(20000,60001,500):
                    yield 'slow',chord,60,us,1000,0,'straight',adv
                for batch in (2,4,8,16,32):
                    for us in (1100,4750,15000):
                        for pause in (16000,32000,40000,48000,64000,80000):
                            yield 'gap',chord,60,us,batch,pause,'straight',adv
    if group=='wide':
        for adv in (0,20):
            for chord in (14,20,40,50,80,110,130,160):
                for us in (50000,60000,64000,70000,72000,80000,85000,90000,95000,100000,110000,115000,
                           120000,123000,124000,125000,126000,127000,128000,130000,135000,140000,145000,150000):
                    yield 'cold',chord,60,us,1000,0,'straight',adv
                for us in (5000,15000,40000,80000):
                    for batch in (4,8,32):
                        for pause in (120000,125000,130000,250000):
                            yield 'late',chord,60,us,batch,pause,'straight',adv
    if group=='switch':
        for adv in (0,20):
            for chord in (31,32,33,38,48,60,64):
                for us in (32000,40000,50000,60000,85000,110000,115000,120000,123000,124000,125000,126000,127000,128000,130000,140000):
                    for step in (2,8,16,30):
                        yield 'switch',chord,60,us,step,0,'straight',adv
    if group=='jump':
        for n in (2,6,16):
            for us in (32000,40000,50000,60000,80000,125000):
                for batch in (22,30,62):
                    for gap in (40000,80000,125000,126000,250000,400000,1000000,1001000):
                        yield 'jump',n,60,us,batch,gap,'steps',20


def stimulus(case):
    if case[0]=='unprimed':
        _,steps,_,us,batch,gap,_,adv=case
        mm=steps*0.0065625
        pts=' '.join(f'{10+i*mm} 10 {i*mm/25} 3600' for i in range(1,97))
        return f'1 96 0 {adv} 10 10 0 {96*mm} {us} {batch} {gap} {pts}\n'
    if case[0]=='coldstart':
        _,_,_,us,batch,gap,_,_=case
        pts=' '.join(f'{10+i/20} 10 {i/500} 3600' for i in range(1,97))
        return f'0 96 0 20 10 10 0 {us} {batch} {gap} {pts}\n'
    if case[0]=='switch':
        # First 60 small moves, 290 larger ones, then 650 three-step moves.
        # Batch encodes the small length. The gap stays zero.
        _,large,_,us,small,_,_,adv=case
        total,g=0,[]
        for i in range(1000):
            total+= (small if i<60 else large) if i<350 else 3
            mm=total*0.0065625
            g.append(f"{10+mm} 10 {mm/25} 3600")
        return f"1 1000 0 {adv} 10 10 0 {us} {small} 0 "+" ".join(g)+"\n"
    if case[0]!='jump':
        return SWEEP['stimulus'](case)
    # First 20 are staged. After command batch there is a gap and a
    # burst of six 64-step commands. The rest of the 1000 moves use 8.
    _,n,_,interval,batch,gap,_,_=case
    total,g=0,[]
    for i in range(1000):
        total+=n if i<batch else (64 if i<batch+6 else 8)
        mm=total*0.0065625
        g.append(f"{10+mm} 10 {mm/25} 3600")
    return f"1 1000 0 20 10 10 0 {interval} {batch} {gap} "+" ".join(g)+"\n"


def replace(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)


def overlay(path,group,variant):
    if path.name=='trace_replay.py':
        return path.read_text()
    if path.name=='trace_replay.inc' and group in UNPRIMED:
        # Warm motors, no staged moves. The first G1 starts immediately.
        # All other intervals run from the previous successful admission.
        text=replace(path.read_text(),
                     'for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);','')
        assert text.count('i>=20')==2
        text=text.replace('i>=20','i>=1')
        text=replace(text,'n==1000','n==96')
        if group=='burst':
            # Read the expected full stroke separately from the producer
            # clock. Use geometric limits at 10% and 90% for each length.
            text=replace(text,'unsigned interval=0,burst=0,pause=0;',r"""
    float span=0;
    assert(std::scanf("%f",&span)==1 && span>0);
    unsigned interval=0,burst=0,pause=0;""")
            return replace(text,'distance>=5.f && distance<=45.f','distance>=0.1f*span && distance<=0.9f*span')
        text=replace(text,'xyPulseRise[X_AXIS]==7619 && e==512','xyPulseRise[X_AXIS]==731 && e==49')
        return replace(text,'distance>=5.f && distance<=45.f','distance>=0.48f && distance<=4.32f')
    if path.name=='start-line-motion-case.inc' and group in ('wide','switch'):
        # The longest input lasts 150 s. Extend only the fixture's call limit.
        return replace(path.read_text(),'++timer1Calls < 500000','++timer1Calls < 1200000')
    if path.name=='trace_replay.inc' and group=='jump':
        text=replace(path.read_text(),'interval+(i%burst?0:pause)',
                     'i<burst ? interval : i==burst ? pause : 1100')
        return replace(text,'        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;',r"""
        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;
        if(i>=burst && i<burst+6) {
            auto& tail=ring.slot((ring.writeIndex()+39)%40);
            assert(tail.delta[0]==64 && tail.stepProfile.vMax);
            std::printf("jump %u %u\n",i,tail.stepProfile.vMax);
        }""")
    if path.name=='MotionPlanner.cpp' and variant:
        assert sha256(path.read_bytes()).hexdigest()=='7a0e2ed49eafba81a80a9396ac51fef7aef6515ff3fb78b7822d1180a0dd2c09'
        if variant=='short':
            return replace(path.read_text(),
                'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);',
                '''paceShortMove(float(F_CPU) * lookahead.distance / feedrate,
            ordinaryHost && queuedEntries==1 && !supply.count && move.primaryAxis<=Y_AXIS &&
            !move.isZMove() && ShortRun::accepts(primarySteps) ? 0 : queuedEntries);''')
        assert variant=='linear'
        return replace(path.read_text(),'(LOW_TICKS_PER_MOVE - ticks) * 3 / (queuedEntries + 1)',
                       '(LOW_TICKS_PER_MOVE-ticks)*(MOVE_CACHE_LOW-queuedEntries)*0.1f')
    return None


def run(root,group,variant):
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for directory in ('Repetier','tests','research','research/task0044-lookahead'):
            (tmp/directory).mkdir()
            for item in (root/directory).iterdir():
                if item.name=='task0044-lookahead':
                    continue
                dest=tmp/directory/item.name
                text=overlay(item,group,variant)
                if text is None:
                    dest.symlink_to(item)
                else:
                    dest.write_text(text)
        sys.path.insert(0,str(tmp/'research/task0044-lookahead'))
        from trace_replay import replay
        trials=list(cases(group))
        assert len(trials)==(UNPRIMED[group] if group in UNPRIMED else SIZES[group])
        results=replay((),capacity=40,schedules=map(stimulus,trials))
    rows,jumps=[],[]
    for line in results.splitlines():
        if line.startswith('jump '):
            jumps.append(list(map(int,line.split()[1:])))
        if line.startswith('pace '):
            rows.append((list(map(int,line.split()[1:])),jumps))
            jumps=[]
    assert len(rows)==len(trials) and not jumps
    for case,(v,rates) in zip(trials,rows):
        samples=585 if group=='startup' else min(v[14],6857)-761
        if group=='burst':
            x=96*case[1]
            assert v[14:16]==[x,round(x*0.0065625*256/25)]
            # Either boundary can coincide with a step. Binary32
            # geometry can put a boundary just outside the interval.
            samples=v[5]
            assert abs(5*samples-4*x)<=5
        assert v[:6]==[40,case[-1],*case[3:6],samples]
        assert v[15]==v[16]-v[17] and v[18]<=v[19]
        assert [i for i,_ in rates]==(list(range(case[4],case[4]+6)) if group=='jump' else [])
        print(json.dumps([case,v+[r for _,r in rates]]))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4):
        raise SystemExit('Pass root and group, optionally a rejected policy')
    run(Path(sys.argv[1]).resolve(),sys.argv[2],sys.argv[3] if len(sys.argv)==4 else None)
