"""Sufficient two-completed-character capacity check on a declared finite trace.

This is not another USART simulator: it never uses DOR, detected starts or
the optional third holding place. Supply ALL offered completions, ordered
initial unread IDs, and actual UDR slot-release endpoints. Completion ties
precede releases regardless of the receiver model's chosen bus ordering.
See coordination/tasks/Task0032-uart-fifo2.md for the counting proof and scope.
"""


def certify_fifo2(initial_ids, arrivals, releases):
    """Check ordered (cycle, unique integer ID) sequences; never credit lost IDs.

    At arrival k, q+k+1 characters have completed. If q+k+1>2, the
    (q+k-1)-th offered character must have been released strictly earlier.
    Up to two unread tail characters may be safe; drainage is separate.
    """
    initial_ids, arrivals, releases = list(initial_ids), list(arrivals), list(releases)
    assert all(type(t) is int and t >= 0 for t, _ in arrivals+releases)
    assert all(a[0] <= b[0] for a, b in zip(arrivals, arrivals[1:]))
    assert all(a[0] <= b[0] for a, b in zip(releases, releases[1:]))
    ids = initial_ids+[i for _, i in arrivals]
    assert all(type(i) is int for i in ids+[i for _, i in releases])
    assert len(ids) == len(set(ids))
    completed = {i: t for t, i in arrivals}
    identity = ([i for _, i in releases] == ids[:len(releases)]
        and len(releases) <= len(ids)
        and all(t >= completed.get(i, 0) for t, i in releases))
    read_at = {i: t for t, i in releases}
    first_bad = None
    minimum_slack = None
    constraints = 0
    for k, (arrival, arrival_id) in enumerate(arrivals):
        needed = len(initial_ids)+k-1
        if needed <= 0:
            continue
        constraints += 1
        required_id = ids[needed-1]
        released = read_at.get(required_id)
        slack = arrival-released if released is not None else None
        if slack is not None:
            minimum_slack = slack if minimum_slack is None else min(minimum_slack, slack)
        if first_bad is None and (released is None or released >= arrival):
            first_bad = dict(arrivalId=arrival_id, arrivalCycle=arrival,
                requiredReadId=required_id, readComplete=released, slackCycles=slack)
    initial_safe = len(initial_ids) <= 2
    return dict(sufficient=initial_safe and identity and first_bad is None,
        capacityCompletedCharacters=2, arrivalBeforeReleaseOnTies=True,
        initialCompletedUnreleased=len(initial_ids), initialIds=initial_ids,
        initialCapacitySatisfied=initial_safe, sequenceAndCausalityValid=identity,
        deadlineConstraints=constraints, minimumObservedPairSlackCycles=minimum_slack,
        firstFailedConstraint=first_bad, allOfferedIdsRead=identity and len(releases)==len(ids),
        offered=len(arrivals), udrReads=len(releases), releaseProof=False,
        scope='Finite declared completion/release trace; no silicon-loss or global service claim')
