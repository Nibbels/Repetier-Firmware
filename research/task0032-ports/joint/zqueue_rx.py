"""X44 #2995, receipt before the queued Timer1 can return to the heater."""
from functools import reduce
from operator import or_

from joint import ready_grid

s,f = ready_grid.s,ready_grid.f
FULL = f.chain.phase.FULL
COMMON = ready_grid.COMMON
QUIET = s.pwmprice.tighten(s.pwmprice.timer.B[1])
BASE = {0xec24:(1,231,233,235,237,240,242),0xec26:(230,232,234,236,239,241,243)}


def unblocked(tables):
    rows = {}
    for pc in BASE:
        ticks,returns = tables['unblocked'][pc]
        assert not returns
        rows[pc] = tuple(ticks)
    assert rows==BASE
    return rows


def replay(times,tx,prices,first):
    """Union of unresolved Timer0 phases and the last critical A selection."""
    failed,latest = 0,0
    assert len(times)==7 and all(0<u<v for u,v in zip(times,times[1:]))
    for region,cost in zip(f.cost.geometry(),prices,strict=True):
        args = times,(7,0),cost,tx,first,region,7,s.A,s.O
        short = f.failures(*args)
        full = f.independent(*args)
        assert f.dominates(short,full) and f.dominates(full,short)
        for (a,t),bits in short.items():
            assert t==f.LIMIT and bits and not bits&~region
            latest = max(latest,a)
        failed |= reduce(or_,short.values(),0)
    return failed,latest


def envelope(times,tx):
    """Direct upper bounds alongside the two independent order checks."""
    assert tx in (74,84) and (s.A,s.O,s.R,s.BYTE)==(231,85,82,640)
    assert len(f.chain.grid.ORDERS)==210 and COMMON.bit_count()==10196
    assert QUIET==(582,691,651,651) and s.B==(728,837,797,797)
    assert not COMMON & (s.phase.visible(2,1531)|s.phase.visible(4,1531))
    # RX has priority over all remaining services, including Timer3.
    gap = tx+times[1]+s.A+s.R
    assert gap<s.BYTE
    # In the whole period O and B can both fit only in PWM row 0.
    assert tx+times[-1]+s.A+max(s.B)+s.O+4*s.R<min(2470,4096)
    assert all(not part&s.phase.visible(4,1920) for part in f.cost.geometry()[1:])
    # Two competitors A and B, or all three when O may accompany B.
    read = tx+s.A+max(times[3]+QUIET[0]+s.O,times[2]+max(QUIET))+33
    assert read<2*s.BYTE
    # After the first RX even B with synchronization fits.
    end = tx+times[-1]+s.A+max(s.B[0]+s.O,max(s.B))+3*s.R
    assert end<3*s.BYTE
    # Sufficient time to the next TOV3, including arbitrary divider phase.
    before = tx+times[2]+s.A+max(s.B[0]+s.O,max(s.B))
    assert before<1+6*256
    assert not any(replay(times,tx,QUIET,1))
    failed,latest = replay(times,tx,s.B,1)
    assert not failed&COMMON and 1<=latest<2470
    assert replay(times,tx,s.B,latest)[0] and not any(replay(times,tx,s.B,latest+1))
    return dict(firstReturn=gap,quietRead=read,thirdReturn=end,beforeRX=before,
                warmCovered=(FULL^failed).bit_count(),allWithAFrom=latest+1)


def analyze(rows,tx):
    assert set(rows)==set(BASE)
    for pc,prices in rows.items():
        assert all(t<=v for t,v in zip(prices,BASE[pc],strict=True))
    return {hex(pc):envelope(t,tx) for pc,t in rows.items()}
