#!/usr/bin/env python3
"""Pair-planner admission count envelope; never infer arithmetic WCET.

The newest slot is unpublished. The foreground owns the sole producer.
In one IRQ-masked transaction, only when count>=3, it can block the
previous tail, which is neither the current front nor its successor.
There is no speculative scan, retry, or directional multi-slot pass.
Both the tail and newest profile are prepared before releasing the tail.
Timer1 retirement after the lock cannot retire the blocked slot.
"""
import argparse
import json
from pathlib import Path


def upper(n, costs):
    assert 0 <= n <= 23
    assert set(costs) == {"transaction", "junction", "profile", "publication"}
    assert all(type(v) is int and v >= 0 for v in costs.values())
    join = int(n >= 3)
    profiles = 1 + join
    return dict(cycles=costs["transaction"] + join*costs["junction"] +
                profiles*costs["profile"] + costs["publication"],
                initial=n, transactions=1, scanSteps=0, failedAttempts=0,
                replanOldSlots=join, profileCalls=profiles)


def self_test():
    from random import Random
    rng=Random(3201597)
    count=0
    for _ in range(32):
        costs={k:rng.randrange(1000) for k in ("transaction","junction","profile","publication")}
        for n in range(24):
            for read in range(24):
                write=(read+n)%24
                tail=(write-1)%24
                candidates=[False,True] if n>=3 else [False]
                if n>=3:
                    assert tail not in (read,(read+1)%24)
                    assert (tail-read)%24==n-1
                cases=[costs["transaction"]+costs["publication"]+
                       costs["profile"]*(1+int(j))+costs["junction"]*int(j) for j in candidates]
                assert upper(n,costs)["cycles"]==max(cases)
                count+=1
    return count


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--costs",type=Path,help="Explicit conditional role upper costs, not samples")
    a=p.parse_args()
    result=dict(selfTestCases=self_test(),maxInitialExisting=23,maxScanSteps=0,
                maxFailedAttempts=0,maxProfileCalls=2,maxReplanOldSlots=1,
                releaseProof=False,conditionalCpuBound=None)
    if a.costs:
        result["conditionalCpuBound"]=upper(23,json.loads(a.costs.read_text()))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
