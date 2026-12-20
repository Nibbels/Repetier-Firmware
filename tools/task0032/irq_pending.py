"""Finite conditional IRQ envelopes for Canonical 2929, attempt 2.

Run python3 irq_pending.py firmware.zip with assertions enabled.
Use only awake 16 MHz, valid object/stack ownership, intact timer/IRQ
configuration, nonterminal code and continuous pending+enabled targets.
Each cap counts all handler spans intersecting the wait, including a
selected or nested carry-in. Counts are hypotheses, never inferred from
an average frequency. Neither a failed sufficient bound nor a negative
margin demonstrates a missed event. No physical or release claim.
"""
from hashlib import sha256
from bisect import bisect_left, bisect_right
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

SHA = '5d4b3a188efc128fde2696e277eb536787b5f308'
ZIP = '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
ENTRY = 10  # charge 5-cycle PC save + vector JMP (3) and two extra
OVF = 256*64


def vectors(elf, symbols, heaters):
    """Check all 56 interrupt slots using ELF .text, not just CFG keys."""
    h = struct.unpack_from('<16sHHIIIIIHHHHHH',elf)
    assert h[0][:6] == b'\x7fELF\x01\x01' and h[2] == 83 and h[11] == 40
    table = [struct.unpack_from('<10I',elf,h[6]+40*i) for i in range(h[12])]
    names = table[h[13]]
    names = elf[names[4]:names[4]+names[5]]
    section, = [s for s in table if names[s[0]:].split(b'\0',1)[0] == b'.text']
    assert section[3] == 0 and section[5] >= 57*4
    syms = {row[-1]:(row[-2],int(row[0],16))
            for row in map(str.split,symbols.splitlines()) if len(row)>=3 and row[-2] in ('W','T')}
    bad = syms['__bad_interrupt'][1]
    handlers = {}
    for i in range(1,57):
        op, low = struct.unpack_from('<HH',elf,section[4]+i*4)
        assert op & 0xfe0e == 0x940c
        pc = 2*(low | ((op&1)<<16) | ((op&0x1f0)<<13))
        assert syms[f'__vector_{i}'] == ('W' if pc==bad else 'T',pc)
        if pc!=bad:
            handlers[i] = pc
    assert set(handlers) == {17,21,22,23,25,26} | set(range(32,32+heaters))
    assert len(set(handlers.values())) == 7
    assert all(pc==handlers[32] for i,pc in handlers.items() if i>=32)
    return list(handlers)


def check(name, z, irq, row, serial, advance):
    elf = z.read(name+'/build/Repetier.ino.elf')
    digest = sha256(elf).hexdigest()
    assert digest == row['hashes']['build/Repetier.ino.elf'] == serial['elf_sha256'] == advance['elfSha256']
    assert digest == irq['17']['conditionalOwnCpuBudget']['elfSha256']
    active = vectors(elf,z.read(name+'/symbols.txt').decode(),3 if name in BOARDS[1:3] else 2)
    assert set(row['interrupts']) == set(irq) == {'17','21','22','23','25','26','32'}
    own, masked = {}, {}
    for k,item in irq.items():
        m = item['acyclicAdmissionMaskedBodyCycles']
        assert m>0 and not item['unresolvedAdmissionMaskedCycles'] and not item['maskedDelayReturnChains']
        assert m == row['interrupts'][k]['acyclicAdmissionMaskedBodyCycles']
        masked[int(k)] = m
        if k!='17':
            assert not item['interruptOpenSites'] and not item['unresolvedOwnCpuCycles']
            assert item['ownCpuBodyCycles']==m
            own[int(k)] = m+ENTRY
    t1 = irq['17']
    assert t1['selfMask']['statePairs'] and t1['conditionalOwnCpuBudget']['closedConditionalGraph']
    f = row['foregroundMask']
    assert f['maskedCalleesAllClosed'] and f['unresolvedContexts']==f['changedReturnIContexts']==0
    assert f['maxInFlightInstructionCycles']==5
    fg = f['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount']
    curves = t1['cumulativeAdmission']
    t = curves['maxOwnClocksByOpenInstructionCount']
    ep = curves['endpointPathClocks']
    assert t[0]==masked[17] and fg[0]+5==f['continuousForegroundHeaterResponseCycles']
    assert all(sorted(v)==v and len(v)==64 for v in (t,fg,*ep.values()))

    def charge(n, other, higher):
        # Bound own CPU work before target selection. Every open instruction
        # consumes an in-flight or post-RETI opportunity. Give two boundary
        # credits and one per intervening vector, including carry-in. Timer1
        # is self-masked, so no Timer1 RETI can return into another Timer1.
        # Overcharge each path independently with the entire available count.
        fore = fg[n+other+2]
        k = other+2
        if n!=1:
            return fore+n*(t[k]+ENTRY)
        # One intersecting Timer1. An internal fragment with neither
        # endpoint at entry/RETI excludes all foreground. A returning path
        # uses the suffix bound (also covers a complete invocation). A
        # *new*, unfinished entry after visibility has no in-flight opcode
        # or nested carry. Only higher-priority-than-target handlers can
        # consume open opportunities inside it, one resumed opcode each.
        return ENTRY+max(t[k],fore+max(ep['returnSuffix'][k],ep['entryPrefix'][higher]))

    low = max(own[i] for i in (23,25,26,32))
    # No prior COMPB still executing. One lower handler may be active at
    # visibility. Assume at most one T1 and one COMPA through selection.
    p = irq['22']['eventCostDiagnostic']
    phase = p['phaseAndRearmDiagnostic']
    deadline = phase['visibleFlagToNextEqualityCycles']
    assert deadline == 4032 and phase['entryCyclesExcluded']
    rearm = charge(1,2,1)+low+own[21]+ENTRY+phase['bodyThroughOcr0bWriteUpperCycles']
    # A distinct shape: B becomes visible INSIDE an active T1, that T1
    # returns without a nested selection, E executes wholly in foreground,
    # then a new T1 admits B with no intervening vector. The old T1 can
    # execute only one in-flight/mandatory opcode (<=5) before its blocked
    # suffix: any later open boundary would already admit E or B. The new
    # T1 cannot consume any open opcode. Do not apply to arbitrary 2xT1.
    split = (5+t[0]+2*ENTRY+fg[5]+own[21]+ep['entryPrefix'][0]+ENTRY+
             phase['bodyThroughOcr0bWriteUpperCycles'])
    # The same entry and carry restrictions also bound a direct
    # T1 -> T1 handoff. No E service or resumed instruction due to E.
    # Retain the five foreground opportunities from the larger shape.
    direct = split - own[21]
    assert 0 < direct < split and max(rearm,split)<deadline

    def wrap(n, e, b, frequency=False):
        # One possible lower nonnesting carry-in, no fresh lower vector.
        # Charge target entry in full, even though acknowledgement is earlier.
        pwm = b*own[22]
        if frequency:
            # Optional wider case assumes the existing consecutive-invocation
            # bounds on the PWM counter, compensation divider and ADC.
            assert p['candidateMinAverageSpacingInvocations']==dict(heaterFrame=128,compensation=62,adcPublication=32,keyScan=2)
            assert b==6
            count = dict(heaterFrame=1,compensation=1,adcPublication=1,keyScan=4)
            assert set(p['eventSurchargeCycles'])==set(count)
            pwm = b*(ENTRY+p['baseBodyCycles'])+sum(count[k]*s for k,s in p['eventSurchargeCycles'].items())
        return charge(n,e+b+1,e+b)+max(own[j] for j in (25,26,32))+own[21]*e+pwm+ENTRY

    wraps = [wrap(2,1,1),wrap(2,5,4),wrap(3,9,6,True),wrap(4,9,6,True)]
    assert max(wraps[:3])<OVF<=wraps[3]
    assert all(v['first_read']==[33] and v['reads']==1 for v in serial['rx'])
    # UDR read cost includes the hardware's eight entry clocks.
    bare_rx = fg[2]+33+(ENTRY-8)
    tx_blocks_rx = fg[3]+own[26]+33+(ENTRY-8)
    # Sensitivity only, no claim of an arbitrary TX response or ACK bound.
    tx = charge(1,34,33)+own[32]+own[21]+own[22]+own[23]+30*own[25]+own[26]
    # Conditional nonnested T1 selection with no prior Timer1 alive.
    start1 = fg[3]+max(own.values())+ENTRY
    assert advance['flagToRearmOrDisarmUpperCycles'] < advance['flagToNextUnchangedEqualityCycles']
    print(name, 'vectors', active, 'blocked',masked,'foreground',fg[0],
          'T1_start_no_T1_carry',start1, 'E_flag_to_rearm_or_disarm',advance['flagToRearmOrDisarmUpperCycles'],
          'PWM_rearm',rearm, 'PWM_split',split,'PWM_direct',direct,'PWM_min_margin',deadline-max(rearm,split), 'wrap',wraps,
          'RX_idle_and_TX_carry', [bare_rx,tx_blocks_rx], 'TX_with_30_RX',tx,
          'conditional_lease',row['conditionalLeaseResponse']['fromCompareEqualityCycles'])


def coverage(row):
    """Check the count and topology assumptions on a finite trace only."""
    s = row.get('irqSpans') or row['actualForeground']['jointSpans']
    starts = {i:sorted(r['start'] for r in s if r['vector']==i) for i in {r['vector'] for r in s}}
    ends = {i:sorted(r['end'] for r in s if r['vector']==i) for i in starts}
    wraps = pwm = split = 0
    for target,key in ((22,'actualPwmServices'),(23,'actualOverflowServices')):
        for r in row['actualPeripherals'][key]:
            lo,hi = r['due'],r['start']
            assert hi>=lo
            if target==22:
                assert r['rearm']-lo<4032
                pwm+=1
            else:
                assert r['acknowledge']-lo<OVF
                wraps+=1
            if hi==lo:
                continue
            counts = {i:bisect_left(starts[i],hi)-bisect_right(ends[i],lo) for i in starts}
            assert counts.get(target,0)==0 and counts.get(21,0)<=1
            assert sum(v for i,v in counts.items() if i>target)<=1
            if target==23:
                assert counts.get(17,0)<=2 and counts.get(22,0)<=1
            elif counts.get(17,0)>1:
                parts=sorted((r['start'],r['end'],r['vector'],r['nested']) for r in s
                             if r['start']<hi and lo<r['end'])
                if [v for a,b,v,child in parts]==[17,17]:
                    # #2959, RF2000v2 V1. Both T1 invocations must be
                    # top level. B becomes visible in the first and must
                    # be selected inside the second, with no intervening
                    # service. Reconcile the entire target handler too.
                    x,w=parts
                    assert not x[3] and not w[3]
                    assert x[0]<lo<x[1]<=w[0]<hi<r['rearm']<=r['end']<=w[1]
                    assert any(u['vector']==22 and u['nested'] and
                               (u['start'],u['end'])==(hi,r['end']) for u in s)
                    print('PWM direct T1 carry/gap/prefix/service',lo,
                          x[1]-lo,w[0]-x[1],hi-w[0],r['rearm']-hi)
                else:
                    assert [v for a,b,v,child in parts]==[17,21,17]
                    assert all(not child for a,b,v,child in parts)
                    x,y,w=parts
                    assert x[0]<lo<x[1]<=y[0]<y[1]<=w[0]<hi<w[1]
                split+=1
    return wraps,pwm,split


def main(path, *, merge=SHA, digest=ZIP):
    """Defaults preserve #2929. Supply both exact pins for a comparison."""
    if not __debug__:
        raise SystemExit('Python assertions required')
    assert sha256(path.read_bytes()).hexdigest()==digest
    with ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        a,irq,s,e = [json.loads(z.read(x+'.json')) for x in
            ('a73-linked','task0032/irq-cpu','task0032/linked-transport','task0032/advance-service')]
        assert a['merge']==irq['testedMerge']==s['candidate_sha']==e['testedMerge']==merge
        assert s['clock_hz']==16000000 and s['uart_baud']==250000 and s['character_cycles']==640
        assert not a['archiveFailures']
        for name in BOARDS:
            check(name,z,*(q['boards'][name] for q in (irq,a,s,e)))
        print('P0 software gate:',a['p0SoftwareGate']['releaseProof'],'Global release proof:',a['releaseProof'])


if __name__=='__main__':
    main(Path(sys.argv[1]))
    if len(sys.argv)>2:
        results = [coverage(row) for f in sys.argv[2:] for row in json.loads(Path(f).read_bytes())]
        print('traces',len(results),'OVF/PWM/split',*[sum(r) for r in zip(*results)])
