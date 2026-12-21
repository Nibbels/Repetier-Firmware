#!/usr/bin/env python3
"""H1 diagnostics for a held E singleton, using the existing C++ clock fixture.

Run python3 -B task0032-e-episodes.py FIRMWARE_ROOT PROBE_ROOT ZIP SHA256 COMMIT.
Test sources must match the pinned revisions. The three production C++ files
must agree with all four archive sketches, stripping just the #line directive.
A source model exercises admitted owner transitions, not complete AVR paths.
The conditional times inherit all fixed-sign queue and COMPA service premises.
No interarrival guarantee, mechanical tolerance or release proof is inferred.
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile


CHECK = r"""
static void checkHeld() {
    unsigned cases = 0;
    for (unsigned phase=0; phase<64; ++phase)
    for (uint32_t interval : {36u,40u,255u})
    for (int sign : {-1,1})
    for (int known : {0,1})
    for (int action=0; action<7; ++action) {
        ExtrusionOutput out;
        TestTimer::init(phase,0);
        dir=0; pulses=0; signedPulses=0; lastEdge=lastDirection=0;
        physicalPeriod=interval;
        out.setStepInterval(interval);
        out.setAdvanceEnabled(action!=6);
        if (known) {
            out.addSteps(-2*sign);
            settle(out);
        }
        const int oldDir=dir, oldNet=signedPulses;
        const unsigned oldCount=pulses;
        assert(oldDir==(known ? -sign : 0));
        out.addSteps(sign);
        if (action==6) { // Advance off
            assert(armed()); settle(out);
            assert(dir==sign && signedPulses==oldNet+sign && !out.pendingSteps());
        } else {
            assert(!armed());
            out.postponeRelaxation();
            for(unsigned tick=0;tick<256;++tick) {
                TestTimer::advance(now+16384);
                out.onIdleTick();
                assert(!armed() && out.pendingSteps()==sign && dir==oldDir);
            }
            assert(out.relaxDelayElapsed() && out.nominalBalanceLocked()==sign);
            if(action==0) { // opposite input cancels without a pulse
                out.addSteps(-sign);
                assert(!armed() && !out.pendingSteps() && pulses==oldCount);
            } else if(action==1) { // sustained same-sign addition
                out.addSteps(sign); assert(armed()); settle(out);
                assert(!out.pendingSteps() && signedPulses==oldNet+2*sign);
            } else if(action==2) { // explicit drain
                assert(!out.drain() && armed()); settle(out);
                assert(out.drain() && !out.pendingSteps() && signedPulses==oldNet+sign);
            } else if(action==3) { // brief crossings do not force alignment
                for(unsigned j=0;j<16;++j) {
                    out.addSteps(sign); assert(armed() && out.pendingSteps()==2*sign);
                    out.addSteps(-sign); settle(out);
                    assert(out.pendingSteps()==sign && dir==oldDir && pulses==oldCount);
                }
            } else if(action==4) { // once aligned, a singleton can be served
                out.addSteps(sign);
                for(unsigned n=0;dir!=sign;++n) {assert(n<8);service(out);}
                assert(pulses==oldCount && out.pendingSteps()==2*sign);
                out.addSteps(-sign); settle(out);
                assert(!out.pendingSteps() && signedPulses==oldNet+sign);
            } else { // inhibition explicitly discards, not settlement
                assert(out.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled)==sign);
                assert(!out.pendingSteps() && !armed() && pulses==oldCount);
            }
        }
        ++cases;
    }
    std::printf("H1 owner transitions %u PASS\n",cases);
}
"""


def owner(root):
    path = root/'tests/e-clock-owner.py'
    source = path.read_text()
    assert sha256(path.read_bytes()).hexdigest() == 'd5bc7f4981cad0e7d3a73d27c451a6afef4553db01ebbe5c8f9df49e0f06441d'
    assert sha256((root/'tests/e-clock-timer.h').read_bytes()).hexdigest() == 'cd59958db3a949687a3b8378d29a54f8cac8b7fec759ec457d495cbc88750089'
    anchor = 'int main(){'
    assert source.count(anchor)==1
    augmented = source.replace(anchor,CHECK+'\n'+anchor+'\n    checkHeld();')
    exec(compile(augmented, str(path), 'exec'), {'__file__':str(path)})


def controls(root):
    path = root/'tools/task0032/advance_arrival.py'
    assert sha256(path.read_bytes()).hexdigest() == '214dc728148e0f81105efa6efad0f40c45037edb3b906c99524585414a3d6a22'
    mod = runpy.run_path(str(path))
    for sequence, expected in (((-1,1)*3,3), ((-2,1)*3,4)):
        weights = mod['signed_excursion_weights']([[(v,False)] for v in sequence])
        # Abstract chain with arbitrarily long gaps and enough time for
        # complete service after each event under a proposed new policy.
        gap = 1_000_000
        old = mod['signed_excursion_window']([gap]*6,weights,10*gap)
        assert old['directionServicesUpper']==expected
        assert sum(a*b<0 for a,b in zip((1,)+sequence,sequence))==6
        print('hypothetical full service',sequence,'6 alignments, current bound',expected)

    # Until a pulse or sign loss, σp=1+σA+σ(L-L0). A counts net base+ECMP
    # since p=σ. In a monotone σ stream h+1 further units ensure |p|>=2.
    # With arbitrary signs this condition must persist, not merely be reached.
    count = 0
    for limit in (*range(16),40,16383):
        for initial in range(limit+1):
            for sign in (-1,1):
                h = initial if sign==1 else limit-initial
                u = limit-h
                # Both extrema suffice since the expression is affine in L.
                for net in (-u-1,-u,h,h+1):
                    low,high=sorted(1+net+sign*(lead-initial) for lead in (0,limit))
                    assert (low>=2)==(net>=h+1)
                    assert (high<=0)==(net<=-u-1)
                    count+=1
    print('signed lead boundary cases',count,'PASS')


def main(root,probe,path,digest,commit):
    assert sha256(path.read_bytes()).hexdigest()==digest
    bounds = probe/'tools/task0032-point5/queue_e_bounds.py'
    assert sha256(bounds.read_bytes()).hexdigest() == '870b903d8952cd5feea2a9057ecb4442046cdab5a30554e2318ae4adebc43742'
    q = runpy.run_path(str(bounds))
    with ZipFile(path) as z:
        summary = json.loads(z.read('summary.json'))
        data = json.loads(z.read('task0032/advance-service.json'))
        ticks = json.loads(z.read('task0032/e-service-admission.json'))
        assert summary['sha']==data['testedMerge']==ticks['testedMerge']==commit
        assert not summary['failures'] and data['releaseProof'] is False
        for board in q['BOARDS']:
            for name in ('HAL.cpp','ExtrusionOutput.h','PhysicalEClock.h'):
                mark,body = z.read(board+'/build/sketch/'+name).split(b'\n',1)
                assert mark.startswith(b'#line 1 ') and body==(root/'Repetier'/name).read_bytes()
            info = data['boards'][board]
            assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==info['elfSha256']
            r = info['pendingAdmission']['pendingToSelectionUpperCycles']+info['ownInvocationUpperCycles']
            interval=ticks['boards'][board]['periodTicks']
            assert interval==(40 if board=='RF2000v2' else 36)
            b,f=q['service'](interval,r)
            assert b+f==sum(q['service'](40,r))==3*r+5505
            print(board,'ticks',interval,'R',r,'F+B',f+b,'F+2B',f+2*b)
    controls(root)
    owner(root)
    print('Conditional only, releaseProof=False')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(*map(Path,sys.argv[1:4]),*sys.argv[4:])
