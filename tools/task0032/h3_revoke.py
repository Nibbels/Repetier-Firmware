"""Optional A73 timing check for the linked foreground heater revocations.

Run from h3_control.py after image, switch, source-context and edge closure.
Assume the separately checked channel-to-PORT stores before helper return.
No claim about earlier admission, an external pad, or a power-stage delay.
"""
from copy import deepcopy


def verify(board, row, target, ins, labels, pred, img, reject):
    n = 3 if board in ('RF2000','RF2000v2') else 2
    entry = {name:pc for pc,name in labels.items()}
    fn = entry['revokeHeaterLocked(unsigned char)']
    all_off = entry['HAL::revokeAllHeaters()']
    setter = entry['HAL::setHeaterDuty(unsigned char, unsigned char, HAL::HeaterSample*)']
    check = entry['(anonymous namespace)::checkHeaterLeases()']
    singles = {setter+0x30}
    group = {all_off+8+6*i for i in range(n)}
    test = fn + (0x26 if n==3 else 0x20)
    timing = row['renewBound']
    assert timing == target['renewal_bound'] and timing['clock_hz'] == 16000000
    guard = timing['guard_cycles']
    assert guard == 4*256
    def name(pc):
        return labels[pc]+'+0x0'
    rows = {(r['function'], r['entryI']):r for r in row['foregroundMask']['rows']}

    def verify_edges(p, raw):
        # The predecessor inventory includes branches, skips, resolved
        # tables, fall-throughs and call continuations.
        assert p[fn] == singles | group and test in p[check]
        for lo in (fn,check):
            hi = min(pc for pc in labels if pc > lo)
            assert all(lo<=src<hi for pc in range(lo+2,hi,2) for src in p.get(pc,()))
        assert all(ins[x][:2]==(4,'call') for x in group|singles|{test})
        # The zero-duty branch saves I, masks, calls and restores I.
        a = setter+0x30
        assert raw[a-4:a] == bytes.fromhex('0fb7 f894') and raw[a+4:a+6]==bytes.fromhex('0fbf')
        assert p[a]=={a-2} and p[a-2]=={a-4}
        # One protected straight-line group, one CALL per channel.
        assert raw[all_off:all_off+6]==bytes.fromhex('cf93 cfb7 f894')
        last = all_off+6+6*n
        assert raw[last:last+6]==bytes.fromhex('cfbf cf91 0895')
        for i,x in enumerate(sorted(group)):
            assert raw[x-2:x]==bytes((0x80+i,0xe0))
            assert p[x]=={x-2} and p[x-2]=={x-(6 if i else 4)}
        # One TCNT3 snapshot. Every channel tests the guarded window
        # (uint16_t)(OCR3x - 5 - snapshot) < 12496. The earliest live
        # expiry is five timer ticks away, with one tick of unknown phase.
        assert raw[check+16:check+24]==bytes.fromhex('4091 9400 5091 9500')
        fail = check+0x18+0x22*n
        leaf = row['foregroundMask']['terminalHeaterOffProof']['leaf']
        assert ins[fail][:2]==(4,'call') and fail in p[leaf]
        for i in range(n):
            x = check+0x20+0x22*i
            assert raw[x:x+8]==bytes((0x20,0x91,0x98+2*i,0,0x30,0x91,0x99+2*i,0))
            assert raw[x+8:x+20]==bytes.fromhex('2550 3109 241b 350b 203d 3043')
            assert ins[x+20][1]=='brcc' and x+20 in p[fail]

    def duration(records):
        def closed(pc):
            r = records[name(pc),0]
            assert r['returnI']==[0] and r['maskedStates']==r['states']>0
            limit = r['fullyMaskedAcyclicCalleeCycles']
            assert limit==r['localPlusClosedCalleeCycles'] and 0<limit<guard
            return limit
        def sites(owner, initial, child, expected):
            r = records[name(owner),initial]
            calls = {(c['site'],c['entryI']) for c in r['maskedCalls'] if c['function']==name(child)}
            assert calls=={(labels[owner]+'+'+hex(x-owner),0) for x in expected}
        sites(setter,1,fn,singles)
        for initial in (0,1):
            sites(all_off,initial,fn,group)
        sites(fn,0,check,{test})
        # The A73 DAG includes all masked descendants and RET. Charge
        # the full invocation even for a sample-to-PORT subinterval.
        clocks = closed(check), closed(fn), closed(all_off)
        assert clocks == { 'RF1000':(92,182,388), 'RF2000-X44':(87,174,372),
                           'RF2000':(116,209,657), 'RF2000v2':(116,209,657) }[board]
        one = 1+5+clocks[1]  # CLI and CALL
        many = 1+n*(1+5+clocks[1])  # CLI, then LDI and CALL per channel
        assert one<many<guard and clocks[2]==3+many+8  # save & restore SREG, RET
        return clocks,one,many

    verify_edges(pred,img)
    clocks,one,many=duration(rows)
    for x in (fn, setter+0x30):
        reject(verify_edges,{**pred,x:pred[x]|{0}},img)
    for x in (all_off+4, setter+0x2e, check+0x28):
        bad=bytearray(img)
        bad[x]^=1 if x==check+0x28 else 0x80  # SUBI 4, or SEI in place of CLI
        reject(verify_edges,pred,bad)
    for key,field,value in (((name(fn),0),'maskedStates',0), ((name(all_off),1),'maskedCalls',[]),
                            ((name(fn),0),'fullyMaskedAcyclicCalleeCycles',guard)):
        bad=deepcopy(rows)
        bad[key][field]=value
        if field=='fullyMaskedAcyclicCalleeCycles':
            bad[key]['localPlusClosedCalleeCycles']=guard
        reject(duration,bad)
    print(board,'A73 check, single, group',clocks,'CLI to return of last helper',one,many,
          'guard',guard,'8 controls rejected, releaseProof=false',flush=True)
