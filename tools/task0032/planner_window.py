#!/usr/bin/env python3
"""Joint planner loop-count envelope: no invented arithmetic WCET.

For an unpublished newest slot, n<=23 existing slots may retire but cannot
be replaced by the sole foreground producer during updateLookahead().
The speculative scan excludes the front; forward and backward scan regions
are disjoint. A failed read-index recheck witnesses at least one retirement.
The forward scan executes at least once when m>=2 (reserve starts at zero).
A successful snapshot m can replan r<=max(m-2,0) old slots, not the
original n-1 after maximal retries. Each directional pass and the old-slot
profile publication loop traverse exactly that region. A short circuit
can only reduce work. The supplied costs must be actual proven upper costs
per role, including callees; samples are not accepted as a WCET.
"""
import argparse
import json
from pathlib import Path


def upper(n, costs):
    assert 0 <= n <= 23
    keys = ("attempt", "forward", "backward", "fixed", "junction",
            "deceleration", "acceleration", "profile")
    assert set(costs)==set(keys)
    assert all(type(v) is int and v>=0 for v in costs.values())
    best = None
    def failed_scan_cost(k):
        if k<2:
            return 0
        return costs["forward"]+(k-2)*max(costs["forward"],costs["backward"])
    # All costs nonnegative. At a fixed final occupancy m, charging an
    # attempt at every intermediate occupancy maximizes the failed prefix.
    for m in range(n+1):
        failed_scan = sum(max(k-1,0) for k in range(m+1,n+1))
        failed = (n-m)*costs["attempt"]+sum(failed_scan_cost(k) for k in range(m+1,n+1))
        # r cannot exceed the backward scan distance. On a fixed-join
        # early exit r=0 and no directional replan costs are required.
        for f in range(int(m>=2),max(m-1,0)+1):
            for b in range(max(m-1,0)-f+1):
                for r in range(b+1):
                    work = (failed + costs["attempt"] + f*costs["forward"] +
                            b*costs["backward"] + costs["fixed"] +
                            (costs["junction"] if r else 0) +
                            r*(costs["deceleration"]+costs["acceleration"]) +
                            (r+1)*costs["profile"])
                    row = dict(cycles=work,initial=n,successfulSnapshot=m,
                               failedAttempts=n-m,failedScanSteps=failed_scan,
                               successfulForward=f,successfulBackward=b,
                               replanOldSlots=r,profileCalls=r+1)
                    if best is None or work>best["cycles"]:
                        best=row
    return best


def brute(n,c):
    """Independent recursion over possible retirement jumps and scan splits."""
    def solve(k):
        rows=[]
        for f in range(int(k>=2),max(k-1,0)+1):
            for b in range(max(k-1,0)-f+1):
                scan=c["attempt"]+f*c["forward"]+b*c["backward"]
                for r in range(b+1):
                    rows.append(scan+c["fixed"]+(c["junction"] if r else 0)
                                +r*(c["deceleration"]+c["acceleration"])
                                +(r+1)*c["profile"])
                rows.extend(scan+memo[j] for j in range(k))
        return max(rows)
    memo=[]
    for k in range(n+1):
        memo.append(solve(k))
    return memo[n]


def self_test():
    from random import Random
    rng=Random(3201436)
    count=0
    keys=("attempt","forward","backward","fixed","junction",
          "deceleration","acceleration","profile")
    for _ in range(32):
        costs={k:rng.randrange(1000) for k in keys}
        for n in range(24):
            assert upper(n,costs)["cycles"]==brute(n,costs)
            count+=1
    assert upper(23,{k:int(k in ("forward","backward")) for k in keys})["cycles"]==253
    assert upper(23,{k:int(k=="profile") for k in keys})["cycles"]==22
    return count


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--costs",type=Path,help="Explicit conditional role upper costs, not samples")
    a=p.parse_args()
    result=dict(selfTestCases=self_test(),maxInitialExisting=23,
                maxScanSteps=253,maxFailedAttempts=23,maxProfileCalls=22,
                releaseProof=False,conditionalCpuBound=None)
    if a.costs:
        result["conditionalCpuBound"]=upper(23,json.loads(a.costs.read_text()))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
