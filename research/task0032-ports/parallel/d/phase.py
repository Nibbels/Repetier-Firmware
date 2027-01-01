"""Receive service after a fresh start or a settled Z in a quiet queue.

Bound the first continuous backlog. Phase is measured at TX selection,
or at the last open CLI for an explicitly quiet wire. No older flags.
"""
from collections import Counter
import json
from parallel.d import first_e

# Table columns: TX, remaining Timer1, heater, B prices by service number
# modulo 4. 333 is a conditional service class, never a global PWM bound.
FAST = (333,)*4
ROWS = {
    'warm': (84,487,392,first_e.PWM),
    'short': (84,487,392,FAST),
    'hot': (74,487,381,FAST),
    'paired': (84,487,392,(264,333,333,333)),
    'activeSettled': (84,217,392,FAST),
    'newHot': (84,487,334,FAST),
    'skipProbe': (84,352,392,FAST),
    'settled': (84,317,392,FAST),
    'quietSettled': (0,317,392,FAST),
}


def choices(base, wrap, pwm, price):
    """Charge each possible contender once, at its earliest eligible slot."""
    flags = sorted(((wrap,first_e.OVF),(pwm,price)))
    t = base
    for _ in range(3):
        while flags and flags[0][0] <= t:
            _,cost = flags.pop(0)
            t += cost+2
        yield t
        t += first_e.RX+2


def required(starts, until, extra=0):
    """Smallest sufficient first completion x, or None without a certificate."""
    x = 1
    best = None
    for j,t in enumerate(starts):
        if t >= until:
            break
        # Every read, including the subsequent ones, precedes the
        # corresponding third completion (extra=0) or fourth start (+32).
        x = max(x, t+first_e.READ+1-(j+2)*640-extra)
        # A strict gap at RETI requires no new frame by that time.
        done = max(x,t+first_e.RX+1-(j+1)*640)
        best = done if best is None else min(best,done)
    return best


def clocks(until):
    if not 1179 <= until <= 1532:
        raise ValueError('unsupported Timer1 deadline')
    # Each limit prohibits the next COMPA through the final selection.
    return dict(zPlusCounter=6002-until-4, rest0=3000-until-4,
                rest36=min(458+2470,449+2370)-until-4,
                rest40=min(458+2470,449+2626)-until-4)


def sweep(row, until=1532):
    tx,tail,grant,prices = ROWS[row]
    total = Counter()
    latest = 0
    first = 0
    worst = 1
    for wrap,pwm,k in first_e.geometry():
        slots = tuple(choices(tx+tail+grant,wrap,pwm,prices[k]))
        assert slots[-1]+82 < 4096
        latest = max(latest,slots[2])
        first = max(first,slots[0]+33)
        strict = required(slots,until)
        model = required(slots,until,32)
        assert strict is None or model <= strict
        if worst is not None:
            worst = max(worst,strict) if strict is not None else None
        total['strict'] += strict == 1
        total['model'] += model == 1
        total['beyondTX'] += model is None or model>max(1,tx)
    return dict(**total,thirdCharge=latest,firstCharge=first,strictFrom=worst)


def check():
    if not __debug__:
        raise ValueError('enable assertions')
    no_ovf = list(choices(84+487+392,5000,1,333))
    assert no_ovf == [1298,1382,1466]
    assert [required(no_ovf,1467,m) for m in (0,32)] == [52,20]
    assert clocks(1467) == dict(zPlusCounter=4531,rest0=1529,rest36=1348,rest40=1457)
    return dict(phases=16384, until=1532, limits=clocks(1532),
                rows={k:sweep(k) for k in ROWS}, conditional=True,runHistory=False,
                releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
