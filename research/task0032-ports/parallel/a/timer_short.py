"""X44 #3000 / #1436, conditional Timer0 windows for E intervals 18..254.

Same inputs as timer_pair.py. This also runs that calculation.
"""
from pathlib import Path
import json
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import timer_pair as pair
from timer_pair import BOARD, P, Native, chunks, hold


def samples(root, arduino, native):
    sys.path.insert(0,str(Path(chunks.__file__).resolve().parent/'advance'))
    import spacing
    tools = root/'tools/task0034'
    sys.path.insert(0,str(tools))
    from pwm_sample_state import timer3_prerequisite
    with ZipFile(arduino) as a, ZipFile(native) as n:
        q = json.loads(a.read('task0032/irq-cpu.json'))['boards'][BOARD]['22']
        prereq = timer3_prerequisite(q)
        assert prereq['passed'] and prereq['unrestrictedBodyCycles']==1557
        for z in (Native(a,n,root), a):
            code = z.read(P+'build/Repetier.ino.elf')[148:]
            minimum, tails = spacing.prefixes(code)
            assert minimum == (101,175,119) and tails == (47,48,48)
            irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
            result = irq['inventory'](z,BOARD,True,True,True,pwm_sample_state=True)
            data = result[22]['sampleStateDiagnostic']
            data['timer3WrapPrerequisite'] = prereq
            # The in-memory operand tuples are JSON arrays in the CI report.
            assert json.loads(json.dumps(data)) == q['sampleStateDiagnostic']
            assert data['originalGraph']['edgeCostBodyCycles']==1122
            assert data['sampleCoherentFullGraph']['edgeCostBodyCycles']==1098
            print('SAMPLE',minimum,tails,'B before sample pruning',1122+10,flush=True)


def short(raw, switched, fg, fragment, prefix, suffix):
    # A between two autonomous selections, charged on the rearm store,
    # cannot shorten either separation to the next unpaid selection.
    bmax = 1122 + 10  # before sample-coherence pruning
    gap = 101 + 19*64 + 1
    after = 19*64 + 1 - 48
    assert (gap, after) == (1318, 1169)
    assert bmax+2 < after
    assert 18*64+1-48 <= bmax+2  # 17 ticks fail this sufficient test
    assert [max(x) for x in (fragment, prefix, suffix, fg, switched)] == [2030,2027,2027,1455,1041]
    assert 2*236+fragment[3] < 2*gap
    assert suffix[4] == 1384
    assert hold.carry.LIMIT == 23

    for h,b,tail,shift in ((4032,0,112,0),(8128,1,112,4096),(16384,4,74,0)):
        a = 1+(h+262)//gap
        j = hold.bounded_returns(raw,b)
        assert (a,j) == {4032:(4,2),8128:(7,3),16384:(13,3)}[h]
        for m in range(1+b//2):
            # Before a new hold: no mechanical return. If the switch
            # occurred before open instruction 24, the first 23 contain
            # no foreground arm. This precludes reaching instruction 24.
            assert max(1+a+1+m+2+b, a+6+b-m, a+3+b-m+j, 1+a+b+2) <= 23
        bw = bmax + b*690 if b else 0
        base = 111+6+bw+tail-shift
        held = base+suffix[1+b]+raw[1+b+1+j+1]+j*306+404
        if not b:
            # Work before the target B selection must be < 3920. At most
            # three free A start at/after the flag, or a fourth is a carry
            # with <=115 clocks left and excludes a lower-priority carry.
            deadline = h-tail
            assert deadline == 3920 < 3*gap
            remaining = deadline-after-2*gap
            assert remaining == 115
            def cases(count, fixed):
                stay = max(fragment)
                regular = fg[count+6]+404
                switched_cost = switched[count+3+j]+j*306
                return fixed+max(stay,suffix[4]+max(regular,switched_cost))
            three = cases(3,base+3*236)
            four = cases(4,base-111+remaining+3*236)
            assert (three,four) == (3946,3955)
            bound = max(held,three,four)
        else:
            regular = max(fg)+404
            switched_cost = max(switched)+j*306
            total = max(suffix)+b//2*(400+max(prefix))+max(regular,switched_cost)
            bound = max(held,base+a*236+max(max(fragment),total))
        assert bound == {4032:3955,8128:3593,16384:15991}[h]
        assert bound < (4032 if b<4 else 16384)
        print('SHORT',h,'A',a,'B',b,'held',held,'max',bound,'releaseProof=False',flush=True)


def check(*args):
    original = chunks.compare
    def both(*curves):
        original(*curves)
        short(*curves)
    with patch.object(chunks,'compare',both):
        pair.check(*args)
    samples(*args)
    print('X44 18..254 conditional bounds verified on both images, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    check(*(Path(x).resolve() for x in sys.argv[1:]))
