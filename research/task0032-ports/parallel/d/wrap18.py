"""Regular X44 Timer0 windows, 18..254 ticks. SOURCE 3002.zip 1438.zip."""
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_irq_preserve as raw
from parallel.d import wrap_current as w

CURVES = '803c41e0fccc9293ac126b711ae44ae44829ff278db225fb90c127684646ae40'
TICK, SERVICE, LOWER = 64, 236, 111
BEFORE, AFTER = 101, 48
GATE, FINAL = 400, 404
DIRECT = w.GRID-TICK


def sample_tails(code):
    """Price every COMPA counter read through RETI on raw linked instructions."""
    edges = {}
    sites = raw.audit(code, 21, edges=edges)[1]
    assert not any(stack for pc,stack in edges)
    reads = sorted(pc for pc in sites if raw.word(code,pc)&0xfe0f == 0xb406)
    assert reads == [0xd990,0xda80,0xdae8]
    tails = []
    for pc in reads:
        clocks = 0
        seen = set()
        while True:
            assert pc not in seen
            seen.add(pc)
            word = raw.word(code,pc)
            if word == 0x9518:  # ATmega2560, three-byte return address
                assert not edges.get((pc,()))
                tails.append(clocks+5)
                break
            if word >> 12 == 12 or word & 0xfe0f == 0x900f:  # RJMP, POP
                clocks += 2
            else:
                # IN, SUBI, ADD, OUT and LDI only.
                assert (word & 0xf000 in (0x5000,0xb000,0xe000) or
                        word & 0xfc00 == 0x0c00)
                clocks += 1
            (pc,_), = edges[pc,()]
    assert tails == [47,48,48]
    return tails


def spacing(ticks, heavy):
    if not 1 <= ticks <= 254:
        raise ValueError('invalid autonomous interval')
    flag = (ticks+1)*TICK+1
    gap, after = BEFORE+flag, flag-AFTER
    if after <= heavy+2:
        raise ValueError('A,B,A not excluded')
    return gap,after


def split(suffix, prefix, budget, last, passes):
    """Max-plus composition. One old return, then up to two complete gates."""
    if not (0 <= passes <= 2 and 3*passes <= budget <= w.LIMIT and 0 <= last <= budget):
        raise ValueError('invalid Timer1 allocation')
    if not passes:
        return suffix[last]
    return max(prefix[i]+split(suffix,prefix,budget-i,min(last,budget-i),passes-1)
               for i in range(3,budget-3*(passes-1)+1))


def windows(proof, heavy=1132, ordinary=690):
    """The bounds apply only with the verified curves and regular Timer1 paths."""
    fg,fragment,prefix,suffix = proof
    assert all(len(c)==w.LIMIT+1 and list(c)==sorted(c) for c in proof)
    assert 0 < ordinary <= heavy < w.GRID
    gap,after = spacing(18,heavy)
    assert 2*SERVICE+fragment[3] < 2*gap  # no third unpaid A in old T1
    deadline = DIRECT-w.wrap.PREFIX
    assert deadline < 3*gap
    remaining = deadline-after-2*gap
    assert 0 < remaining <= SERVICE

    def window(h,b,tail,shift):
        a = 1+(h+w.A)//gap
        base = 6+tail-shift+(heavy+b*ordinary if b else 0)
        rows = []
        # In a direct window the fourth A must begin before the cut.
        # Its residual excludes a simultaneous lower-priority carry.
        counts = ((3,LOWER+3*SERVICE),(4,remaining+3*SERVICE)) if not b else (
            (a,LOWER+a*SERVICE),)
        assert not b and a==4 or b in (1,4)
        for count,work in counts:
            frag = 1+count+b+2
            assert frag <= w.LIMIT
            stays = base+work+fragment[frag]
            leaves = []
            for m in range(1+b//2):
                kt = 1+count+1+m+2+b
                kf = count+6+b-m
                ko = 4 if not b else 1+count+1+b
                assert max(kt,kf) <= w.LIMIT
                price = split(suffix,prefix,kt,ko,m)
                end = base+work+price+GATE*m+fg[kf]+FINAL
                leaves.append(dict(m=m,kT=kt,kF=kf,kOld=ko,split=price,bound=end))
            rows.append(dict(a=count,stay=stays,returns=leaves,
                             bound=max(stays,*(item['bound'] for item in leaves))))
        return dict(h=h,b=b,rows=rows,bound=max(r['bound'] for r in rows))

    direct = window(DIRECT,0,w.wrap.PREFIX,0)
    prior = window(DIRECT+w.GRID,1,w.wrap.PREFIX,w.GRID)
    if max(direct['bound'],prior['bound']) >= DIRECT:
        raise ValueError('OCR0B deadline not closed')
    ack = window(w.WRAP,4,TICK+w.ENTRY,0)
    if ack['bound'] >= w.WRAP:
        raise ValueError('Overflow deadline not closed')
    return dict(gap=gap,after=after,carry=remaining,direct=direct,prior=prior,ack=ack)


def run(source, arduino, native):
    # Reuse the complete D image, graph, EEPROM and ownership-site checks.
    # Run the restricted B analysis only after obtaining its unrestricted bound.
    original = w.compose
    found = {}

    def inspect(advance, stats, fg, q, costs, curves):
        row = original(advance,stats,fg,q,costs,curves)
        assert row['curvesSha256'] == CURVES
        assert costs['sample'] == BEFORE
        assert row['prices'][:2] == [1402,690]
        assert w.ENTRY+q[17]['pendingAdvanceGate']['entryBeforeGateUpperCycles'] == GATE
        assert curves[1][2]+GATE == FINAL
        assert (w.A,w.LIMIT,w.GRID,w.WRAP,w.wrap.PREFIX) == (262,23,4096,16384,112)
        from pwm_sample_state import timer3_prerequisite
        prereq = timer3_prerequisite(q[22])
        assert prereq['passed'] and prereq['unrestrictedBodyCycles']==1557
        found.update(proof=(fg,*curves),prereq=prereq)
        return row

    with patch.object(w,'compose',inspect):
        base = w.run(source,arduino,native)
    with ZipFile(arduino) as z, ZipFile(native) as n:
        tails = [sample_tails(x.read(w.ROOT+'Repetier.ino.elf')[148:]) for x in (z,n)]
        assert tails[0] == tails[1] and max(tails[0]) == AFTER
        _,(_,_,irq) = w.source_tools(source)
        q = irq['inventory'](z,w.BOARD,True,True,True,pwm_sample_state=True)
        sample = q[22]['sampleStateDiagnostic']
        sample['timer3WrapPrerequisite'] = found['prereq']
        ci = json.loads(z.read('task0032/irq-cpu.json'))['boards'][w.BOARD]['22']
        assert json.loads(json.dumps(sample)) == ci['sampleStateDiagnostic']
        body = sample['originalGraph']['edgeCostBodyCycles']
        assert body == 1122 and sample['sampleCoherentFullGraph']['edgeCostBodyCycles']==1098
    bounds = windows(found['proof'],body+w.ENTRY,base['prices'][1])
    assert [bounds[k]['bound'] for k in ('direct','prior','ack')] == [3952,3271,15334]
    return dict(sha=base['sha'],board=w.BOARD,curvesSha256=CURVES,minimumTicks=18,
                tails=tails,unrestrictedBody=1557,originalBody=body,conditional=True,
                regularOnly=True,releaseProof=False,**bounds)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
