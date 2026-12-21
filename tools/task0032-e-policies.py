"""Explore E reversal policies under the ideal Task0044 timer fixture.

Use a separate process for each trajectory. Position is sampled after each
Timer1 return. An inactive Compare A with one pending step is logged as held.
Count X positions with Compare A off. This is not time-to-edge. Calibrated E step
interval, direction setup and natural stream completion remain in place.

Modes 0 baseline, 1 allow +1 at zero lead, 2 either sign at zero lead,
3 either sign always, 4 either sign during true E-free host travel,
5 the same for travel over 64 steps, 6 allow +1 regardless of lead.
7 allow +1 at a positive host segment ending at rest with no lead
until the next queue activation. 8 allow either sign on unknown DIR.
These are disposable host overlays. The travel latch models only a normal
uninterrupted queue. No cancellation, manual moves or fault transitions.

Columns: group, trial, advance, mode, longest and total held X samples,
pending just before final drain, net E, X edges, forward and reverse E
including drain, peak lead, ideal motion ticks, Timer0 A calls incl. drain,
attempts at rest and balances still positive by next activation (or
natural end, reported separately).
"""
from pathlib import Path
from itertools import product
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(sys.argv[1]).resolve()
HERE=ROOT/'research/task0044-lookahead'
sys.path.insert(0,str(HERE))
import trace_replay

def sub(body, old, new):
    assert body.count(old)==1,old
    return body.replace(old,new)


def owner(body):
    key='class ExtrusionOutput {'
    body=sub(body,key,'static unsigned testMode, testTravel, testRest, attempts, late, endRest;\n'+key)
    key='        return !advanceEnabled_ || pending >= 2'
    return sub(body,key,"""        if (testMode==1 && !leadSteps_ && pending>0) return true;
        if (testMode==2 && !leadSteps_) return true;
        if (testMode==8 && !direction_) return true;
        if (testRest && pending>0 && !leadSteps_) return true;
        if (testMode==6 && pending>0) return true;
        if (testMode==3 || testTravel) return true;
"""+key)


def executor(body):
    key='    updateAdvanceSteps(move,entry);'
    body=sub(body,key,"""
    if (testRest) {
        late+=Printer::extrusionOutput.pendingSteps()!=0;
        testRest=0;
    }
    testTravel=0;
""" + key+"""
    // Test only. The real drain flag and admission state are undisturbed.
    {
        InterruptProtectedBlock lock;
        auto& out=Printer::extrusionOutput;
        testTravel=(testMode==4 || testMode==5) && (move.joinFlags&FLAG_JOIN_HOST) &&
            !(move.joinFlags & (FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING)) &&
            !move.isEMove() && !move.stepProfile.advanceL &&
            (testMode==4 || move.delta[move.primaryAxis]>64);
        if (testTravel && out.pendingSteps()) {
            assert(!out.leadSteps_);
            out.armTimer(out.pendingSteps());
        }
    }
""")
    key="    updateAdvanceSteps(move,0);\n    finishMove(move,true);"
    return sub(body,key,"""    updateAdvanceSteps(move,0);
    if (testMode==7 && (move.joinFlags&FLAG_JOIN_HOST) && (move.joinFlags&FLAG_JOIN_EXTRUDING)) {
        InterruptProtectedBlock lock;
        auto& out=Printer::extrusionOutput;
        if (out.advanceEnabled() && out.pendingSteps()==1 && !out.leadSteps_) {
            assert(!testRest);
            ++attempts;
            testRest=1;
            out.armTimer(1);
        }
    }
    finishMove(move,true);""")


def fixture(body):
    body=sub(body,'        GCode c;', '        GCode c; c.explicitE=true;')
    body=sub(body,'    primeMotionFixture=true;',"""
    assert(std::scanf("%u",&testMode)==1 && testMode<=8);
    unsigned run=0,longest=0,held=0;
    int previous=0;
    auto& out=Printer::extrusionOutput;
    primeMotionFixture=true;""")
    body=sub(body,'    for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);','')
    body=sub(body,' && !m.isENegativeMove()', '')
    body=sub(body,'        primeTimerTick();',"""
        const unsigned old=xyPulseRise[X_AXIS];
        primeTimerTick();
        if (xyPulseRise[X_AXIS]!=old) {
            assert(xyPulseRise[X_AXIS]==old+1);
            const int due=out.pendingSteps();
            if (due && !advanceTimerArmed()) {
                assert(advance && std::abs(due)==1);
                ++held;
                run=previous==due ? run+1 : 1;
                longest=std::max(longest,run);
                previous=due;
            } else {
                run=0;
                previous=0;
            }
        }""")
    # finishMove clears the high direction bits but preserves the E sign.
    body=sub(body,'        e+=m.delta[E_AXIS]*(1+repeat);',
        '        e+=((m.dir&8)?1:-1)*m.delta[E_AXIS]*(1+repeat);')
    body=sub(body,'    const auto motionTicks=elapsedCpu;',"""
    const int atEnd=out.pendingSteps();
    endRest=testRest;
    testRest=0;
    testTravel=0;
    const auto motionTicks=elapsedCpu;""")
    body=sub(body,'    assert(advance || (!peakLead && !tool.reversePulses));',r"""
    assert(advance || !peakLead);
    assert(!paced && !omitted && !warmups && empty==1);
    std::printf("held %u %u %u %d %d %u %u %u %d %llu %u %u %u %u\n",testMode,
        longest,held,atEnd,int(e),xyPulseRise[X_AXIS],tool.forwardPulses,tool.reversePulses,
        peakLead,(unsigned long long)motionTicks,timer0Calls,attempts,late,endRest);""")
    return body


def stimulus(mode,advance,moves):
    x=1000
    e=0
    values=[1,len(moves),0,advance,x/152.38,10,0,mode]
    for dx,de in moves:
        x+=dx
        e+=de
        values += [x/152.38,10,e/256,3600]
    return ' '.join(map(str,values))+'\n'


def trials():
    for adv in (0,20):
        for dx in (305,1524):
            for de in (-1,1):
                yield 'reverse',adv,[(32,-2),(16,1),(dx,0),(16,de)]
        yield 'release',adv,[(76,3),(305,0),(16,-1)]
        yield 'initial',adv,[(16,1),(305,0),(16,-1)]
    for adv,dx in product((20,32),(8,16,30,64,65,76,152,305)):
        for de in (1,2,4):
            yield 'deposition',adv,[(dx,de),(dx,0)]*28
        for sign in (-1,1):
            yield 'alternating',adv,[(dx,sign*2),(dx,-sign),(dx,0),(dx,sign)]*12
    for adv,mm in product((0,20,24,32,40),(.05,.0625,.11,.2)):
        points=[(round(i*mm*152.38),round(i*mm*256/25)) for i in range(501)]
        moves=[(x-u,e-v) for (x,e),(u,v) in zip(points[1:],points)]
        yield 'grid',adv,moves
        yield 'linear',adv,[(mm*152.38,mm*256/25)]*500
    for adv,dx in product((0,20,32,40),(8,16,30,64,76,152)):
        for phase in (.0625,.25,.5):
            yield 'small',adv,[(dx,phase),(dx,1),(dx,phase),(dx,-phase)]*24
            yield 'travel',adv,[(dx,-2),(dx,1),(1524,0),(dx,1+phase)]*8
            yield 'jump',adv,[(dx,phase),(dx,phase),(dx,2),(dx,1)]*24


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    series=list(trials())
    jobs=[stimulus(m,a,moves) for _,a,moves in series for m in range(9)]
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        (tmp/'research').symlink_to(ROOT/'research')
        (tmp/'tests').mkdir()
        for src in (ROOT/'tests').iterdir():
            dst=tmp/'tests'/src.name
            if src.name=='pause-sense-offset.cpp':
                # Absolute zero is present in the source, including the final E0.
                dst.write_text(sub(src.read_text(),'bool hasE() const { return E != 0; }',
                    'bool explicitE=false; bool hasE() const { return explicitE || E != 0; }'))
            else:
                dst.symlink_to(src)
        firmware=tmp/'Repetier'
        firmware.mkdir()
        modify={'ExtrusionOutput.h':owner,'StepExecutor.cpp':executor}
        for src in (ROOT/'Repetier').iterdir():
            dst=firmware/src.name
            if src.name in modify:
                dst.write_text(modify[src.name](src.read_text()))
            else:
                dst.symlink_to(src)
        (tmp/'trace_replay.inc').write_text(fixture((HERE/'trace_replay.inc').read_text()))
        with patch.multiple(trace_replay,ROOT=tmp,HERE=tmp):
            output=trace_replay.replay((),unpaced=jobs)
    rows=[list(map(int,l.split()[1:])) for l in output.splitlines() if l.startswith('held ')]
    assert len(rows)==len(jobs)
    it=iter(rows)
    for i,(name,adv,moves) in enumerate(series):
        for mode in range(9):
            row=next(it)
            assert mode==row[0]
            assert abs(row[4]-sum(e for x,e in moves))<1
            assert row[5]==round(sum(x for x,e in moves))
            if mode:
                assert row[4:6]==original[3:5]
            if not mode:
                original=row[1:]
            if not adv:
                assert row[1:]==original
            print(name,i,adv,*row)


if __name__=='__main__':
    main()
