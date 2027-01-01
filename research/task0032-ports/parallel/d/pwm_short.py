"""X44 warm non-publishing Timer0 COMPB paths, eight-clock entry incl. JMP."""
from pathlib import Path
import json
import sys
from unittest.mock import patch


# The compensation ping is separate from the 39- and 391-B publications.
FRAME, KEY, PING, SCAN, TEMP, FEATURE, SAMPLE = [1<<i for i in range(7)]
MARK = {0xdf3a:FRAME,0xe14a:KEY,0xdf16:PING,0xe2f0:SCAN,0xe2e4:TEMP,0xe002:FEATURE,0xe34a:SAMPLE}
PUBLICATION = 0xe042


def charge(rows,entry,reti):
    from parallel.d import thermal_current as thermal
    pwm = thermal.pwmprice
    assert (entry,reti) == (10,5)
    pending = {0:{(0,0):entry-2}}
    ends = {}
    for i,(pc,edges) in enumerate(rows):
        reached = pending.pop(i,{})
        if pc is None or pc == PUBLICATION:
            continue
        if reached:
            # Publication must precede every clock synchronization or retry.
            assert pc not in pwm.SYNC | {0xde68,0xe102}
        for (events,bits),value in reached.items():
            events |= MARK.get(pc,0)
            bits |= pwm.EVENTS.get(pc,0)
            if not pwm.compatible(bits):
                continue
            if not edges:
                ends[events] = max(ends.get(events,0),value+reti)
            for dst,extra in edges:
                assert dst > i
                dest = pending.setdefault(dst,{})
                key = events,bits
                dest[key] = max(dest.get(key,0),value+extra)
    assert not pending and ends
    return ends


def price(events,miss=0):
    """Miss counts *proven* heater-duty inequalities at the old heater phase."""
    if (events & (FRAME|KEY) == FRAME|KEY or events & TEMP and not events & FEATURE
            or miss not in (0,1,2) or miss and events & FRAME or events & ~127):
        raise ValueError('unsupported event combination')
    return (241 + 109*bool(events & FRAME) + 69*bool(events & KEY)
            + 68*bool(events & PING) + 6*bool(events & SCAN)
            + (10 if events & TEMP else -3 if events & FEATURE else 0)
            + 29*bool(events & SAMPLE) - 3*miss)


def by_index(n,*,sample=True,miss=0):
    """One-based B number, initialized counters and no ADC publication."""
    if n < 1:
        raise ValueError('expected first or later B')
    events = SAMPLE if sample else 0
    if n%128 == 1:
        events |= FRAME
    if n%4 in (2,3):
        events |= KEY
    if n%125 in (0,62):
        events |= PING
    if n%39 == 0:
        events |= SCAN
    if n%391 in (0,196):
        events |= FEATURE
    if n%391 == 0:
        events |= TEMP
    return price(events,miss)


def validate(rows,entry,reti):
    actual = []
    for omit in (set(),{0xdf6a},{0xdf7c},{0xdf6a,0xdf7c}):
        reduced = [(None,[]) if pc in omit else (pc,succ) for pc,succ in rows]
        ends = charge(reduced,entry,reti)
        expected = {}
        for label in range(128):
            if label & FRAME and (omit or label & KEY) or label & TEMP and not label & FEATURE:
                continue
            expected[label] = price(label,len(omit))
        assert {k:v for k,v in ends.items() if k in expected} == expected
        assert all(k in expected or k & FRAME for k in ends)
        actual.append(ends)
    return actual


def check(source,*paths):
    from parallel.d import thermal_current as thermal
    pwm = thermal.pwmprice
    linked,tables = pwm.linked,pwm.tables
    images = []
    def probe(g,root,ins,cost,target,q,tags):
        sites = q['eventCostDiagnostic']['eventSites']
        assert sites == dict(heaterFrame='0xdf3a',compensation='0xdf1a',
                             adcPublication='0xe102',keyScan='0xe14a')
        for pc,arg in {0xdf16:'0x04fc, r24',0xe2f0:'0x04f3, r24',0xe2e4:'0x04d0, r24',
                       0xe002:'0x04d1, r24',0xe34a:'0x04cd, r24'}.items():
            _,op,args = ins[pc]
            assert op == 'sts' and args.split(';')[0].strip().lower() == arg
        assert {p[0] for u in g if u[0] == 0xdf1a for p in g.pred[u]} == {0xdf16}
        assert {p[0] for u in g if u[0] == 0xdf16 for p in g[u]} == {0xdf1a}
        def measure(rows,entry,reti,**kw):
            if not kw:
                images.append(validate(rows,entry,reti))
            return tables(rows,entry,reti,**kw)
        with patch.object(pwm,'tables',measure):
            return linked(g,root,ins,cost,target,q,tags)
    with patch.object(pwm,'linked',probe):
        report = thermal.check(source,*paths)
    assert len(images) == 2 and images[0] == images[1]
    result = images[0][0]
    return dict(sha=report['sha'],states=report['prices']['states'],entry=8,
                maxima={label:max(t for k,t in result.items() if k & 7 == flags)
                        for flags,label in ((0,'plain'),(1,'frame'),(2,'key'),(4,'ping'),
                                            (5,'framePing'),(6,'keyPing'))},
                noTicksNoMatch=[price(mask|SAMPLE,2) for mask in (0,KEY,PING,KEY|PING)],
                conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
