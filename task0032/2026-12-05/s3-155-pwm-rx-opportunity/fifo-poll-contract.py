#!/usr/bin/env python3
"""Independent integer FIFO2 poll-contract diagnostic; no production admission.

Arrival means a completed, unread character becomes visible in the FIFO.
All arrivals are retained and ties occur before checks/releases. A poll
contains at most two ordered status checks/UDR releases, no waiting for
future input. An empty check ends the poll; the elapsed bound is retained.
"""
from itertools import combinations_with_replacement
import json
from pathlib import Path


def arrivals_after(last, first, end, T):
    """Exhaustive future completions (at least T clocks apart)."""
    yield ()
    for t in range(max(first, last+T), end+1):
        for tail in arrivals_after(t, t+T, end, T):
            yield (t,)+tail


def simulate(initial, arrivals, start, duration, checks, reads):
    q=list(initial); future=list(arrivals); at=0; released=[]
    def advance(t):
        nonlocal at
        while at<len(future) and future[at]<=t:
            q.append(future[at]);at+=1
            if len(q)>2:return False
        return True
    for s,r in zip(checks,reads):
        assert 0<=s<=r<=duration
        if not advance(start+s):return None,released
        if not q:break
        if not advance(start+r):return None,released
        released.append(q.pop(0))
    if not advance(start+duration):return None,released
    assert at==len(future)
    return q,released


def exhaustive():
    cases=0
    # At the end of the preceding qualified poll all older (pre-start)
    # characters have been read. Its duration is <T, hence at most one
    # unread completion from within that poll. Empty may have any last
    # completion phase; only the last T clocks affect future arrivals.
    for T in range(2,7):
        for prev_duration in range(1,T):
            for duration in range(1,T):
                for s1,r1,s2,r2 in combinations_with_replacement(range(duration+1),4):
                    for G in range(prev_duration,2*T-r1):
                        for last in range(-T,prev_duration+1):
                            for initial in ((),(last,)) if 0<=last<=prev_duration else ((),):
                                for future in arrivals_after(last,prev_duration+1,G+duration,T):
                                    q,_=simulate(initial,future,G,duration,(s1,s2),(r1,r2))
                                    assert q is not None, (T,prev_duration,duration,G,(s1,r1,s2,r2),initial,future)
                                    assert len(q)<=1 and all(t>=G for t in q)
                                    cases+=1
    return cases


def one_read_counterexample():
    T,G=640,963
    q=[];idx=0;arrivals=list(range(0,6000,T));reads=[]
    for t in range(0,6000,G):
        while idx<len(arrivals) and arrivals[idx]<=t:
            q.append(arrivals[idx]);idx+=1
            if len(q)>2:return dict(T=T,G=G,firstOverflowAt=q[-1],unread=q,readAt=reads,nextPoll=t)
        if q:reads.append([t,q.pop(0)])
    raise AssertionError('expected backlog counterexample')


def main():
    tested=exhaustive()
    root=Path(__file__).parent
    checkpoint=json.loads((root/'checkpoint.json').read_text())
    rows={}
    for board,d in checkpoint['boards'].items():
        bounds=d['batchBeforeIndexAndAfterHeaterPublication']
        # Only the middle is between the TWO hypothetical checkpoints.
        # Other regions require externally established service endpoints.
        rows[board]=dict(originalBodyRegionBounds=bounds,
                         internalRegionClocks=bounds[2],
                         maxCombinedPreviousPollDurationAndNextFirstReadPrefix=1279-bounds[2],
                         maxCombinedIfAllRegionsHadProvenAdjacentPolls=1279-max(bounds),
                         releaseProof=False)
    result=dict(exhaustiveTransitions=tested,oneReadCounterexample=one_read_counterexample(),boards=rows,
                assumptions='integer FIFO-availability timestamps with min gap T; strict two completed slots, tie before release; two ordered status/read attempts with empty early exit; duration < T; G+firstReadPrefix < 2T; initial empty/induction',releaseProof=False)
    (root/'fifo-poll-result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
