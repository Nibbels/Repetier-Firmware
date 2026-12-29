"""X44 #2995, exclude early Timer0 phases for a ready STEP at heater CLI.

Use after step_clock, step_grant_entry and progress. Here A won neither
at foreground IN nor at any of the three pre-TX openings of the old T1.
"""
from functools import reduce
from operator import or_
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import ready_grid as g, step_clock as c

s,f = g.s,g.f
QUIET = s.pwmprice.tighten(s.pwmprice.timer.B[1])


def intervals(rx_age,age,*,quiet=False):
    """Previous B row, inclusive intervals of admissible following B times."""
    assert 0<=rx_age<=s.LONG_RX and 0<=age<=s.BO_AGE
    assert rx_age<=s.RX_AGE or age<=s.SHORT_BO
    entry = 196
    # T1 at IN and then again after its one clock would require a
    # positive carried remainder. This entry has none. B at IN cannot
    # be selected a second time in the first three slots (step_clock).
    assert c.limits(entry)['pwmSpan']<4096
    assert s.tx.pwm.order.B_MIN==232
    earliest = -min(age,entry+1+max(s.O,s.R,84,111)+4)
    assert QUIET==(582,691,651,651)
    prices = QUIET if quiet else s.B
    for q,b in enumerate(prices):
        # If B is served in the old T1 it is ready no later than
        # THIRD. Include O+R as peers for q=0, even when O awaited
        # service longer than B. At least 141 own clocks follow.
        two = max(2*s.R,s.O+s.R if q==0 else 0)
        yield q,4096+earliest-177-b-two,4096-232-141
    # Only O+R+R can remain when B was already served before the NOP.
    # B took place 64 after O (flag times), in row 0. No later B in
    # this TX prefix. Bound the time to target end as well.
    span = 177+s.O+2*s.R
    if rx_age+span+84>=2*s.BYTE:
        yield 0,4096+64-age-span,4096-232-1-118-143


def possible(rx_age,age,*,quiet=False):
    grid = f.cost.geometry()
    result = 0
    for q,lo,hi in intervals(rx_age,age,quiet=quiet):
        if lo<=hi:
            result |= grid[(q+1)%4] & s.phase.visible(2,hi) & ~s.phase.visible(2,lo-1)
    # The independent older estimate uses only the age at the first
    # NOP. Keep its extra 64-clock credit in the joint O+B case.
    return result & g.possible(s.STEP,age)


def eligible(rx_age,age):
    return possible(rx_age,age,quiet=True)


def first(rows,mask):
    return max((x+1 for (x,y),bits in rows.items() if bits&mask),default=1)


def apply(branches,mask):
    """Count all remaining objections, including those without a T1 floor."""
    out = {}
    for kind,row in branches.items():
        worst = first(row,mask)
        assert worst<=f.LIMIT
        out[kind] = [worst,(reduce(or_,row.values(),0)&mask).bit_count()]
    return out


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    for args in ((691,1523),(968,1206)):
        print(args,list(intervals(*args,quiet=True)),eligible(*args).bit_count(),
              'conditional=True releaseProof=False')
