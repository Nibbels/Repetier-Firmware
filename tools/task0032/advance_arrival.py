"""Conservative full-width E compare arrival bound.

A cooldown chunk consumes one invocation even if no pulse is due.
For K = ceil(maximum calibrated period/254), charge the potential
K*abs(pending) + ceil(remaining/254) + mismatch + armed.
A pulse reduces the first term by K and schedules at most K-1 further
chunks. A chunk, alignment or disarm reduces the potential by >=1.
Every external mutation (including resets/calibration, drains and policy
changes) can raise the latter terms by at most K+2. This deliberately
overcharges arbitrary cancellation/rearm and includes the carry-in.
A numerical count is conditional on a complete mutation and period envelope.
"""
MAX_INTERVAL = 0xffffffff

def service_budget(carry, magnitude, mutations, maximum_interval=MAX_INTERVAL):
    assert 0 <= carry <= 32768 and min(magnitude, mutations) >= 0
    assert 1 <= maximum_interval <= MAX_INTERVAL
    k = (maximum_interval+253)//254
    return k*(carry+magnitude)+k+2+(k+2)*mutations

def ordered_budget(events, carry, maximum_interval=MAX_INTERVAL):
    assert type(carry) is int and 0 <= carry <= 32768
    magnitude = mutations = runs = controls = 0
    previous = 0
    for event in events:
        if event is None:
            controls += 1
            previous = 0
            continue
        value, count = event
        assert type(value) is int and value != 0
        assert type(count) is int and 1 <= count <= abs(value)
        magnitude += abs(value)
        mutations += count
        sign = 1 if value > 0 else -1
        if sign != previous:
            runs += 1
        previous = sign
    potential = service_budget(carry,magnitude,mutations+controls,maximum_interval)
    return dict(carryPending=carry,absAdditions=magnitude,
        atomicAdditions=mutations,controlTransitions=controls,signRuns=runs,
        maximumIntervalTicks=maximum_interval,potentialServices=potential,
        upperServices=potential,releaseProof=False)


def gap_count_upper(window, ordinary_gap, exceptions=()):
    """Maximum selected entries plus one invocation crossing the left edge.

    A pair of successive selections has an ordinary minimum gap, except
    for the supplied counted shorter classes (count, minimum gap).
    Classes may be overcounted, never undercounted. Integer half-open
    [start,end) windows; the carry-in is charged separately.
    """
    assert type(window) is int and window > 0
    assert type(ordinary_gap) is int and ordinary_gap >= 65
    saved = 0
    for count, gap in exceptions:
        assert type(count) is int and count >= 0
        assert type(gap) is int and gap >= 65
        saved += count * max(0, ordinary_gap-gap)
    return 2 + (window-1+saved)//ordinary_gap


def window_service_budget(window, carry, magnitude, mutations, interval=None,
                          cold_starts=None, direction_services=None, guard_arms=None):
    """Intersection of the potential bound and independent elapsed-time bounds.

    The exact owner samples TCNT0 after any previous selection, uses a
    fresh offset >=2, clears only OCF0A before the earliest new equality,
    and is nonnested. A disabled owner can only be armed by startTimer
    using that same fresh chronology. Thus successive entries are >=65
    CPU cycles apart even with a late, wrapped or cancelled old compare.
    Count one invocation already executing at the left boundary.

    With stable valid calibration for the entire intersecting cooldown,
    ordinary gaps have at least min(interval,254)*64+1 clocks. A final
    partial chunk, direction delay or idle guard may be shorter. Charge
    at most one partial chunk for each pulse/cold-start cooldown and one
    in-flight cooldown. Every physical rise starts a full calibrated
    cooldown before any next rise, including after a reset (which can
    only restart the full cooldown). Count the partial chunks with this
    independent physical-rise upper bound, not signed debt capacity.

    Optional inputs bound successful non-pulse cold-start blocks, direction
    alignments and idle guard arms, including any relevant boundary state.
    Absent independent evidence, charge every external mutation as each
    kind of start, plus a possible carry-in direction alignment. These
    are conditional on complete atomic mutation/control counts. Stable
    calibration excludes period changes during the window; if unknown,
    use the universal 65-clock bound and the full representation potential.
    No throughput, response-time, mechanical tracking or release assertion.
    """
    assert type(window) is int and window > 0
    assert interval is None or type(interval) is int and 1 <= interval <= MAX_INTERVAL
    assert interval is not None or all(v is None for v in
        (cold_starts,direction_services,guard_arms))
    potential = 1 + service_budget(carry,magnitude,mutations,
                                   MAX_INTERVAL if interval is None else interval)
    universal = gap_count_upper(window,65)
    weighted = None
    details = None
    if interval is not None:
        cold = mutations if cold_starts is None else cold_starts
        directions = mutations+1 if direction_services is None else direction_services
        guards = mutations if guard_arms is None else guard_arms
        assert all(type(v) is int and v >= 0 for v in (cold,directions,guards))
        chunks = (interval+253)//254
        rise_gap = interval*64+chunks
        pulses = 1+(window-1)//rise_gap
        normal_gap = min(interval,254)*64+1
        tail_gap = ((interval-1)%254+1)*64+1
        # A partial final chunk occurs at most once per started full
        # cooldown. For interval <=254 its gap is ordinary.
        tails = pulses+cold+1 if tail_gap < normal_gap else 0
        weighted = gap_count_upper(window,normal_gap,(
            (tails,tail_gap),(directions,40*64+1),(guards,65)))
        details = dict(intervalTicks=interval,chunksPerPulse=chunks,
            minimumPhysicalRiseGapCycles=rise_gap,
            physicalRiseUpper=pulses,ordinaryMinimumGapCycles=normal_gap,
            partialChunkMinimumGapCycles=tail_gap,partialChunkUpper=tails,
            coldStartUpper=cold,directionServiceUpper=directions,
            guardArmUpper=guards,guardMinimumGapCycles=65)
    upper = min(potential,universal) if weighted is None else min(potential,universal,weighted)
    return dict(windowCycles=window,potentialIncludingCarryIn=potential,
        universalElapsedUpper=universal,calibratedElapsedUpper=weighted,
        calibratedDetails=details,upperServices=upper,releaseProof=False)


def window_self_test():
    """Exhaust class sequences and half-open boundary arithmetic, not IRQ proof."""
    from itertools import product
    count = 0
    for interval in (1,2,36,40,41,254,255,256,508,100000,MAX_INTERVAL):
        ordinary=min(interval,254)*64+1
        tail=((interval-1)%254+1)*64+1
        gaps=(ordinary,tail,40*64+1,65)
        for size in range(6):
            for classes in product(range(4),repeat=size):
                elapsed=sum(gaps[i] for i in classes)
                exceptions=tuple((classes.count(i),gaps[i]) for i in (1,2,3))
                assert gap_count_upper(elapsed+1,ordinary,exceptions)>=size+2
                assert gap_count_upper(elapsed+1,65)>=size+2
                count+=1
        for window in (1,64,65,66,4096,16384,160000):
            result=window_service_budget(window,4,100,50,interval)
            assert 2<=result["upperServices"]<=result["universalElapsedUpper"]
            assert result["upperServices"]<=result["potentialIncludingCarryIn"]
            assert result["upperServices"]<=result["calibratedElapsedUpper"]
            count+=1
    assert window_service_budget(160000,4,100,50)["upperServices"]==2463
    assert window_service_budget(160000,4,100,50,36)["upperServices"]<150
    assert window_service_budget(160000,1,0,0,MAX_INTERVAL)["upperServices"]<20
    return count

def self_test():
    assert ordered_budget([],0,36)["upperServices"] == 3
    assert ordered_budget([(100,100)],0,36)["upperServices"] == 403
    assert ordered_budget([(100,100)],0,255)["upperServices"] == 604
    changed = ordered_budget([(10,10),(-1,1),None,(-2,1)],5,36)
    assert changed["signRuns"] == 3 and changed["controlTransitions"] == 1
    assert changed["absAdditions"] == 13 and changed["atomicAdditions"] == 12
    assert ordered_budget([(4,4),(1,1)],0) == ordered_budget([(5,5)],0)
    assert service_budget(32768,0,0,MAX_INTERVAL)>32768

if __name__ == "__main__":
    self_test()
    print("Elapsed-window class sequences and boundary cases:",window_self_test())
