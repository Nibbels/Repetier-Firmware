"""Measure uncovered positive base steps at simulated Timer0 A edges.

Use the same production tree and sibling task0032-e-policies.py as the
existing H1 direction probe. Mode 0 is unchanged. Mode 1 also permits a
mismatched positive singleton if p>lead (equivalent to +1 with no lead
for the existing hysteresis). Mode 2 admits either sign unconditionally.
No CPU costs or interrupt overlap. No mechanical or release claim.
"""
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

if not __debug__ or len(sys.argv)!=2:
    raise SystemExit('Pass the production checkout with assertions enabled')
base = runpy.run_path(str(Path(__file__).with_name('task0032-e-policies.py')))
sub = base['sub']
replay = base['trace_replay']

TRACK = r"""
struct PositiveLedger {
    // At a Timer1 boundary net + p - lead reconstructs the base prefix.
    // Allocate each positive physical pulse to the oldest uncovered
    // positive step. A negative base command cancels newest shortage.
    // This is a conservative accounting convention, not material identity.
    struct Point { uint64_t time; unsigned x; } fifo[16384];
    int q=0,net=0,nominal=0,lead=0,direction=0;
    unsigned head=0,count=0,peak=0,cancelled=0,delivered=0,dirs=0;
    unsigned heldBase=0,heldPressure=0,heldNegative=0,deliveryX=0,cancelX=0;
    uint64_t deliveryAge=0,cancelAge=0,prior=0,lastEdge=0,lastDir=0;
    void sample(uint64_t at,bool compare) {
        const auto& out=Printer::extrusionOutput;
        const auto& extruder=*Extruder::current;
        const unsigned x=xyPulseRise[X_AXIS];
        const int position=extruder.deliveredSteps;
        const int next=out.nominalBalanceLocked();
        const int delta=position-net;
        const int command=position+next-nominal;
        assert(at>=prior && command-delta==next-q);
        prior=at;
        if (compare) {
            assert(!command && std::abs(delta)<=1);
            if (extruder.stepperDirection!=direction) {
                assert(!delta && extruder.stepperDirection!=0);
                direction=extruder.stepperDirection;
                ++dirs;
                lastDir=at;
            }
            if (delta) {
                assert(delta==direction && at-lastDir>=40*64 && at-lastEdge>=40*64);
                lastEdge=at;
            }
        } else {
            assert(!delta && std::abs(command)<=1);
            if (out.pendingSteps() && !advanceTimerArmed()) {
                const int p=out.pendingSteps();
                assert(std::abs(p)==1 && out.advanceEnabled());
                if (p<0) ++heldNegative;
                else if (next>0) ++heldBase;
                else ++heldPressure;
            }
        }
        if (testMode && next>0) assert(advanceTimerArmed());
        while (count<unsigned(std::max(0,next))) {
            assert(count<16384 && command>0);
            fifo[(head+count++)%16384]={at,x};
        }
        while (count>unsigned(std::max(0,next))) {
            if (delta>0) {
                const auto point=fifo[head++%16384];
                deliveryAge=std::max(deliveryAge,at-point.time);
                deliveryX=std::max(deliveryX,x-point.x);
                ++delivered;
            } else {
                assert(command<0);
                const auto point=fifo[(head+count-1)%16384];
                cancelAge=std::max(cancelAge,at-point.time);
                cancelX=std::max(cancelX,x-point.x);
                ++cancelled;
            }
            --count;
        }
        peak=std::max(peak,count);
        nominal+=command;
        q=next;
        net=position;
        lead=out.leadSteps_;
        assert(net+out.pendingSteps()-lead==nominal);
    }
    void report(int e) {
        assert(!count && !q && !lead && net==e);
        std::printf("ledger %u %u %u %u %u %u %u %llu %u %llu %u\n",
            peak,delivered,cancelled,dirs,heldBase,heldPressure,heldNegative,
            (unsigned long long)deliveryAge,deliveryX,(unsigned long long)cancelAge,cancelX);
    }
};
static PositiveLedger ledger;
"""


def owner(body):
    key = 'class ExtrusionOutput {'
    body = sub(body,key,'static unsigned testMode, testTravel, testRest, attempts, late, endRest;\n'+key)
    key = '        return !advanceEnabled_ || pending >= 2'
    return sub(body,key,'''        if (testMode==1 && pending>leadSteps_) return true;
        if (testMode==2) return true;
''' + key)


def instrument(body):
    key = 'static void serviceEUntil(uint32_t cpuTicks) {'
    body = sub(body,key,TRACK+key)
    key = '        assert(fireAdvanceCompare());'
    body = sub(body,key,key+'''
        // serviceEUntil already advanced elapsedCpu to the interval end.
        const uint64_t at=elapsedCpu-64ULL*ticks-timer0Phase;
        assert(!(at%64) && uint8_t(at/64)==TCNT0);
        ledger.sample(at,true);''')
    key = '#include "prime-timer-dispatch.inc"'
    return sub(body,key,key+'\n    ledger.sample(elapsedCpu,false);')


def run(root,series):
    jobs = [base['stimulus'](mode,adv,moves) for _,adv,moves in series for mode in range(3)]
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        (tmp/'research').symlink_to(root/'research')
        for folder in ('tests','Repetier'):
            (tmp/folder).mkdir()
            for src in (root/folder).iterdir():
                dst = tmp/folder/src.name
                if src.name=='pause-sense-offset.cpp':
                    dst.write_text(sub(src.read_text(),'bool hasE() const { return E != 0; }',
                        'bool explicitE=false; bool hasE() const { return explicitE || E != 0; }'))
                elif src.name=='start-line-motion-case.inc':
                    dst.write_text(instrument(src.read_text()))
                elif src.name=='ExtrusionOutput.h':
                    dst.write_text(owner(src.read_text()))
                else:
                    dst.symlink_to(src)
        body = base['fixture']((base['HERE']/'trace_replay.inc').read_text())
        key = '    assert(advance || !peakLead);'
        (tmp/'trace_replay.inc').write_text(sub(body,key,key+'\n    ledger.report(int(e));'))
        with patch.multiple(replay,ROOT=tmp,HERE=tmp):
            output = replay.replay((),unpaced=jobs)
    held = [list(map(int,l.split()[1:])) for l in output.splitlines() if l.startswith('held ')]
    info = [list(map(int,l.split()[1:])) for l in output.splitlines() if l.startswith('ledger ')]
    assert len(held)==len(info)==len(jobs)
    for k,(row,ledger) in enumerate(zip(held,info)):
        trial,mode = divmod(k,3)
        name,adv,moves = series[trial]
        assert row[0]==mode and len(row)==14 and len(ledger)==11
        assert abs(row[4]-sum(e for x,e in moves))<1 and row[5]==round(sum(x for x,e in moves))
        if not mode:
            original = row[1:],ledger
        elif not adv:
            assert (row[1:],ledger)==original
        assert row[4:6]==original[0][3:5] and row[9]==original[0][8]
        yield (name,trial,adv,*row[:11],*ledger)


if __name__=='__main__':
    series = list(base['trials']())
    assert len(series)==348
    print('group trial L mode maxSamples totalSamples endDebt net X forward reverse peakLead ticks compares qPeak delivered cancelled dirs heldBase heldPressure heldNegative deliveryAge deliveryX cancelAge cancelX')
    for row in run(base['ROOT'],series):
        print(*row)
