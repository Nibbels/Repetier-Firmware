"""Reconcile 20 complete streams, four supply profiles and actual X/E slots."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import joint_eservice
import joint_flow
import joint_ledger
import joint_three
import solo_booking as book
from solo_endpoint_stream import STARTS, profile

SUPPLY = ('fixed', 'batch', 'hold', 'drain')


def terms(path):
    report = json.loads(path.read_text())
    assert (report['board'], report['build'], report['elf'], report['archive'], report['commit']) == (
        'RF2000-X44', 2995, profile.ELF, book.DIGEST, book.SHA)
    assert report['conditional'] and not report['releaseProof']
    timing = report['timing']
    assert (timing['block'], timing['first'], timing['drain'], timing['foreground']) == (6666,19585,18530,1002)
    assert report['atFixed'] == book.bounds(timing)
    response = timing['block'] - 38*64
    start = 2*64 + response + 2*(42*64 + response) + 1
    bound = joint_eservice.price(dict(arm=timing['first']-start, drain=timing['drain']-start,
                                 response={'pricedEeprom':{'withRetainedEnable':response}}), 2103, 1, 17)
    assert bound['firstIfEligible'] == timing['first'] and bound['block'] == timing['block']
    return bound


def geometry(slots):
    # Three 144-step movements precede the 256 absolute G1 destinations.
    assert len(slots) == 256
    f = book.f32
    x, e, remainder = -1372, 0, 0
    for i, (n, amount, carry, period, gain) in enumerate(slots, 1):
        next_x = int(f(f(i/5)*f(152.38))+.5)
        target = f(i/80)
        demand = f(f(target-e)*280)
        assert next_x-x == n and n in ((1402,) if i == 1 else (30,31))
        assert period >= (1072 if i == 1 else 2103)
        assert amount in (3,4) and -.5 <= carry < .5
        assert demand + remainder == amount + carry
        assert gain == int(f(f(demand/n)*f(20*f(65.536)))) <= 152
        x, e, remainder = next_x, target, carry
    assert sum(s[0] for s in slots)+3*144 == 9606 and sum(s[1] for s in slots) == 896
    return [[n, amount, carry, gain] for n, amount, carry, _, gain in slots]


def controls(slots):
    for i, column, delta in [(0,0,1), (255,1,1), (5,2,2**-23), (7,4,-1), (1,3,2102-slots[1][3])]:
        copy = [s[:] for s in slots]
        copy[i][column] += delta
        try:
            geometry(copy)
        except AssertionError:
            continue
        raise AssertionError((i,column))


def check(case, path, bound):
    name = 'x19' if case in SUPPLY else case
    lines = path.read_text().splitlines()
    pin, = (s.split()[-1] for s in lines if s.startswith('M400 INPUT '))
    assert pin == profile.ELF or (case == 'batch' and pin == profile.LOCAL)
    row = joint_ledger.read(name, path, profile.FLASH, '0xe7a0', refill=case=='drain')
    es = joint_eservice.check(name, path, bound, image=profile.FLASH, entry='0xe7a0', refill=case=='drain')
    j, = (json.loads(s[9:]) for s in lines if s.startswith('JUNCTION '))
    mid, = (r for r in j['motion'] if r['window']=='N17-269')
    assert all(r['ACKs_all']==256 and r['reserved_peak_all']==110 for r in j['motion'])
    assert j['wire']['ringUpper'] <= 127 and j['wire']['queueMax'] <= 40
    assert es['pulses'] == 896 + 2*mid['E_back_all']
    w = j['work']
    assert not w['releaseProof'] and sum(w['exclusiveG1'].values()) == w['g1']
    assert sum(w['timer1'].values()) == w['irq']['17'] and w['calls']['25']==128*22
    assert w['g1']+sum(w['irq'].values())+w['foregroundOther']==w['end']-w['start']==w['elapsed']
    row.update(case=case, elf=pin, singleton=es['singleton'], multiple=es['multiple'],
               balance=es['physicalMinusBase'], pulses=es['pulses'], back=mid['E_back_all'],
               fastest=mid['fastest_mm_s'], variation=mid['cv8_pct'], gap=mid['max_us'],
               minimumPeriod=min(s[3] for s in j['segments'][1:]))
    if case in SUPPLY:
        row['supply'] = joint_flow.read(case, path, image=profile.FLASH, entry='0xe7a0')
    if case == 'x19':
        controls(j['segments'])
    return row, geometry(j['segments'])


def report(booking, root):
    bound = terms(booking)
    with patch.dict(joint_three.ALL_TRACES, STARTS):
        assert len(joint_three.ALL_TRACES) == 20
        rows, slots = [], []
        for name in [*joint_three.ALL_TRACES, *SUPPLY]:
            path = root if name in SUPPLY else root/'full'
            row, g = check(name, path/(name+'.log'), bound)
            assert not slots or slots == g
            slots = g
            rows.append(row)
    a, b = [next(row for row in rows if row['case']==case) for case in ('x19','batch')]
    assert all(a[k]==b[k] for k in a if k not in ('case','elf'))
    def span(field):
        data = [row[field] for row in rows[:20]]
        return min(data), max(data)
    return dict(bound=bound, streams=rows[:20], supply=rows[20:],
        totals={k:sum(r[k] for r in rows[:20]) for k in ('epochs','samples','batches','z','wraps')},
        ranges={k:span(k) for k in a if k not in ('balance','case','elf')}, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply booking.json and directory with full/NAME.log and NAME.log for supply')
    print(json.dumps(report(*(Path(arg).resolve() for arg in sys.argv[1:])), indent=2))
