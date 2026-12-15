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


def calibrated_elapsed_bound(window, interval, cold, directions, guards):
    """Clock-only upper bound, independent of signed-debt publications.

    Same fresh-compare and stable-calibration premises as
    window_service_budget. The caller must bound all short-gap classes.
    Count a left-edge invocation separately via gap_count_upper.
    """
    assert type(window) is int and window > 0
    assert type(interval) is int and 1 <= interval <= MAX_INTERVAL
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
    return weighted, details


def eligible_epoch_compare_upper(window, interval):
    """Every subwindow of a continuously armed fixed-sign high-debt epoch.

    The E owner is continuously eligible (Advance |pending|>=2, or
    an otherwise admitted continuously eligible fixed-sign stream).
    No inhibition, disarm/rearm, reset, period or direction-policy change.
    A direction mismatch can be aligned at most once; after alignment
    all subsequent pulses have the epoch sign. The first selection can
    inherit a partial cooldown or guard from before the subwindow.
    It has no preceding selection inside the subwindow, so an idle guard
    is not a short inter-selection gap. A full cooldown starts only
    after a pulse; include one in-flight partial tail via the shared bound.
    No nominal-arrival, lead or Timer1 count is inferred from this.
    """
    weighted, details = calibrated_elapsed_bound(window,interval,0,1,0)
    universal = gap_count_upper(window,65)
    count = min(weighted,universal)
    # Sticky single compare: each pending episode ends in a selection.
    # Count both boundary episodes conservatively in addition to the
    # already included in-flight invocation. No count from trace maxima.
    return dict(windowCycles=window,compareInvocationsUpper=count,
                pendingEpisodesUpper=count+2,calibratedElapsedUpper=weighted,
                universalElapsedUpper=universal,calibratedDetails=details,
                conditional=True,releaseProof=False)


def eligible_epoch_self_test():
    """Independent synthetic clock sequences with arbitrary subwindows.

    Exercise chunk tails, one direction alignment, initial partial wait,
    variable selection delays, both window edges and full-width periods.
    This checks count arithmetic, not the AVR source/priority premises.
    """
    from bisect import bisect_left
    import random
    rng=random.Random(3201706)
    cases=0
    for interval in (1,2,36,40,41,254,255,256,508,509,100000,MAX_INTERVAL):
        for initial in sorted({0,max(0,interval-254),max(0,interval-508),interval%254 if interval>254 else 0}):
            for mismatch in (False,True):
                remaining=initial
                # One pending compare at entry, with arbitrary carry-in wait.
                due=-rng.randrange(512); stamp=rng.randrange(512)
                selections=[]; waits=[]; pulses=[]
                for _ in range(48):
                    selections.append(stamp)
                    waits.append((due,stamp))
                    if remaining:
                        ticks=min(remaining,254); remaining-=ticks
                    elif mismatch:
                        ticks=40; mismatch=False
                    else:
                        pulses.append(stamp)
                        ticks=min(interval,254); remaining=interval-ticks
                    # Minimum fresh counter equality plus varying own time
                    # before sampling and independently varying pending delay.
                    due=stamp+ticks*64+1+rng.randrange(8)
                    stamp=due+rng.randrange(600)
                waits.append((due,stamp))
                for _ in range(128):
                    left=rng.choice(selections)+rng.choice((-1,0,1,-65,65))
                    right=rng.choice(selections)+rng.choice((-1,0,1,65))
                    left=max(0,min(left,stamp-1))
                    if right<=left: right=left+rng.choice((1,64,65,640,4096,160000))
                    right=min(stamp,right)
                    row=eligible_epoch_compare_upper(right-left,interval)
                    start=bisect_left(selections,left)
                    selected=bisect_left(selections,right)-start
                    # One possible left-edge in-flight handler.
                    selected+=int(start>0 and selections[start-1]+8>left)
                    pending=sum(a<b and a<right and b>left for a,b in waits)
                    assert selected<=row["compareInvocationsUpper"]
                    assert pending<=row["pendingEpisodesUpper"]
                    cases+=1
                gap=interval*64+(interval+253)//254
                assert all(b-a>=gap for a,b in zip(pulses,pulses[1:]))
    return cases


def window_service_budget(window, carry, magnitude, mutations, interval=None,
                          cold_starts=None, direction_services=None, guard_arms=None):
    """Intersection of the potential bound and independent elapsed-time bounds.

    Fresh-target phase bounds apply to serviced compares only if no old
    OCR match can become visible after W1C, or every such short exception
    is independently covered. A short TCNT0 -> OCR0A -> W1C path alone
    does not establish that premise. The 65-clock universal entry gap
    can instead be justified by the exact nonnested vector's mandatory
    own work; that image obligation does not prove calibrated gaps.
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
    A reset start that preserves a near OCR performs one short wake before
    its full remaining cooldown. Count that wake in the short-gap class.
    Absent independent evidence, charge every external mutation as each
    kind of start, plus a possible carry-in direction alignment. These
    are conditional on complete atomic mutation/control counts. Stable
    calibration excludes period changes during the window. If calibration
    or fresh-compare ownership is unproved, only the separately justified
    universal bound and full representation potential may be transferred.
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
        assert guard_arms is None or type(guard_arms) is int and guard_arms >= 0
        # Each mutation can successfully arm a masked owner at most once.
        # A supplied idle-only guard count must also allow a near-OCR
        # wake at a full-reset start. Preserve one possible boundary arm.
        guards = (mutations if guard_arms is None else
                  min(guard_arms + cold, mutations + 1))
        assert all(type(v) is int and v >= 0 for v in (cold,directions,guards))
        weighted, details = calibrated_elapsed_bound(window,interval,cold,directions,guards)
    upper = min(potential,universal) if weighted is None else min(potential,universal,weighted)
    return dict(windowCycles=window,potentialIncludingCarryIn=potential,
        universalElapsedUpper=universal,calibratedElapsedUpper=weighted,
        calibratedDetails=details,upperServices=upper,releaseProof=False)


class NominalChainEnvelope:
    """Compressed lower E-publication chronology for a prepared chain.

    Each segment is (primarySlots, nominalESlots, sign, minimumSlotCycles).
    MinimumSlotCycles is a proved lower bound on admitted logical-slot
    compare periods including the first slot of each segment. Requires
    the existing queue-anchor contract: no repayment or early compare,
    every base store before its next anchor, unchanged Bresenham phase
    across the segment. E-free segments and the last->first join spacing
    are counted explicitly. For physical-edge-only evidence subtract a
    proved publication jitter instead; do not use this contract unchanged.

    Construct a conservative lower-time sequence of nominal first stores:
    every internal E gap is at least floor(primary/E)*period; each join
    includes all trailing slots of the old segment and the first slot
    of the new one. All pairwise actual first-store distances dominate
    the corresponding lower-time distances. The sequence is stored as
    runs of equal gaps; memory is O(segments), not O(steps).
    Its original use is a complete fixed prepared chain. The separately
    checked delayed-refill contract permits nonnegative publication delays
    for a complete, ordered, immutable ingress manifest, or a terminal prefix
    ending that epoch; see Task0032-refill-arrival.md. It does not cover
    unmanifested work, skipped/shortened then resumed segments, packed groups,
    direct moves, lead/work-class transfer, or a release proof.
    """
    def __init__(self, segments):
        self.ends=[0]
        self.times=[0]
        self.gaps=[]
        self.nominal=0
        self.sign_runs=0
        tail=0
        previous_sign=0
        def append(count,gap):
            if count:
                assert count>0 and gap>0
                self.ends.append(self.ends[-1]+count)
                self.times.append(self.times[-1]+count*gap)
                self.gaps.append(gap)
        for n,e,sign,period in segments:
            assert all(type(v) is int for v in (n,e,sign,period))
            assert 0<n<=0x7fffffff and 0<=e<=n and sign in (-1,1) and period>0
            if not e:
                if self.nominal:tail+=n*period
                continue
            if self.nominal:append(1,tail+period)
            self.nominal+=e
            self.sign_runs+=int(previous_sign!=sign)
            previous_sign=sign
            append(e-1,(n//e)*period)
            last=(e-1)*n//e+1
            tail=(n-last)*period
        assert self.ends[-1]==max(0,self.nominal-1)

    def prefix(self, n):
        """Sum of the first n gaps in the compressed chronology."""
        from bisect import bisect_right
        assert 0<=n<=self.ends[-1]
        if n==self.ends[-1]:return self.times[-1]
        i=bisect_right(self.ends,n)-1
        return self.times[i]+(n-self.ends[i])*self.gaps[i]

    def minimum_span(self,count):
        """Exact minimum span of count events in the LOWER chronology.

        With m=count-1 gaps, prefix(s+m)-prefix(s) is piecewise affine.
        Its integer minimum is attained at a run boundary, a run
        boundary shifted by -m, or one of the two allowed endpoints.
        No enumeration of primary or E steps is needed.
        """
        assert type(count) is int and 1<=count<=self.nominal
        m=count-1
        end=self.ends[-1]-m
        candidates={0,end}
        for b in self.ends:
            candidates.update((max(0,min(end,b)),max(0,min(end,b-m))))
        return min(self.prefix(s+m)-self.prefix(s) for s in candidates)

    def count_upper(self,window):
        """Integer half-open first-store window, including arbitrary phase."""
        assert type(window) is int and window>0
        if not self.nominal:return 0
        lo,hi=1,self.nominal
        while lo<hi:
            mid=(lo+hi+1)//2
            if self.minimum_span(mid)<window:lo=mid
            else:hi=mid-1
        return lo

    def base_upper(self,window,ratio_units):
        """Separate absolute and net base demand, including split stores.

        Nominal sign-run count comes from the entire prepared chain and
        may overcharge a small window. Lead, control, carry-in and extra
        owners are separate. No Q23 production cap selected here.
        """
        assert type(ratio_units) is int and 0<=ratio_units<=1<<23
        n=self.count_upper(window)
        u=1<<23
        extra=(n*ratio_units+u-1)//u
        splits=2 if ratio_units and self.nominal else 0
        absolute_extra=min(n,extra+max(0,min(n,self.sign_runs)-1)) if ratio_units else 0
        return dict(nominalFirstStoresUpper=n,
                    absoluteBaseAdditionsUpper=min(2*self.nominal,n+absolute_extra+splits),
                    absoluteNetBaseUpper=min(2*self.nominal,n+extra+splits),
                    signRunsUpper=min(n,self.sign_runs),
                    splitExtraStoresUpper=splits,releaseProof=False)


def profile_slot_ledger(primary_steps, maximum, acceleration, entry_rate, exit_rate):
    """Pure integer slots for one immutable, unreduced prepared profile.

    The entry is the independently reached/handoff rate. The terminal cap
    uses the nominal exit reserve. No observed root, period or timing enters
    this calculation. The cache is invalid on activation; a later ordinary
    cruise can reuse the period outside the stop horizon or within the exit reserve.
    """
    from math import isqrt
    assert all(type(v) is int for v in
               (primary_steps, maximum, acceleration, entry_rate, exit_rate))
    assert primary_steps >= 0 and maximum > 0 and acceleration > 0
    assert 0 <= entry_rate <= maximum and exit_rate >= 0
    drop = 2*acceleration
    ceiling = maximum**2
    horizon = (ceiling+drop-1)//drop
    before, previous_before = entry_rate**2, None
    rows = []
    for k in range(primary_steps):
        remaining, left = primary_steps-k, primary_steps-k-1
        cap = exit_rate**2+drop*left if left < horizon else ceiling
        target = min(ceiling, cap)
        end = before+max(-drop, min(drop, target-before))
        assert 0 <= end <= min(ceiling, cap), 'unreachable immutable exit reserve'
        r0, r1 = isqrt(before), isqrt(end)
        denominator = r0+r1 or isqrt(min(ceiling, acceleration))
        assert denominator
        reuse = (k > 0 and previous_before == before == ceiling
                 and (remaining > horizon or ceiling <= exit_rate**2))
        rows.append(dict(slotOrdinal=k+1, remainingBefore=remaining,
            beforeEnergy=before, afterEnergy=end, startRoot=r0, endRoot=r1,
            period=(32000000+denominator-1)//denominator,
            periodStoreExpected=not reuse,
            phase='acceleration' if end > before else 'braking' if end < before else 'constant-energy'))
        previous_before, before = before, end
    return tuple(rows)


def fixed_profile_slots(segment_slots, maximum, acceleration, join_rate):
    """Independent integer oracle, only for the small immutable replay chains.

    Stable scale zero, equal nominal start/end joins, ready reservation,
    no braking, suspend, fault, or refill. The actual reached exit root
    (which need not equal the nominal join) is inherited by the successor.
    Mark ordinary nonterminal slots and those whose next arm must
    recompute. Initialization/retirement are charged separately.
    """
    entry=0
    periods=[];plan=[];recompute=[];roots=[]
    for i,n in enumerate(segment_slots):
        exit_rate=join_rate if i+1<len(segment_slots) else 0
        slots=profile_slot_ledger(n,maximum,acceleration,entry,exit_rate)
        for k,slot in enumerate(slots):
            periods.append(slot['period'])
            roots.append(slot['endRoot'])
            plan.append(int(k+1<n))
            recompute.append(int(k+1<n and slots[k+1]['periodStoreExpected']))
        entry=min(exit_rate,slots[-1]['endRoot'] if slots else entry)
    return periods,plan,recompute,roots


def projected_lead(product,previous,pending):
    """Integer projection of a raw unsigned Q16 rate*gain product.

    With no positive pending work the closest endpoint may retain one
    fractional unit. Positive debt or an integral target forces the floor.
    """
    assert 0<=product<16384*65536 and 0<=previous<=16383
    lower=product//65536
    upper=(product+65535)//65536 if pending<=0 else lower
    return min(upper,max(previous,lower))


def fixed_lead_sequence(segments,roots,join_rate):
    """Exact Q16 FLOOR targets after completed slots, not held lead.

    Initial activation publishes zero. Advance mode never waits for a
    nominal E suffix; every terminal slot retires in the same vector.
    A nonterminal completion uses its attained root times Q16 gain;
    a terminal completion either inherits that root into the successor
    (equal nominal joins) using the successor gain, or releases to zero.
    Actual lead additionally depends on previous lead and pending debt
    at each publication (projected_lead).
    """
    return [q//65536 for q in fixed_lead_products(segments,roots,join_rate)]


def fixed_lead_products(segments,roots,join_rate):
    """Raw unsigned products before the slot's pending-dependent projection."""
    assert len(roots)==sum(n for n,_,_,_ in segments)
    products=[];offset=0
    for i,(n,_,_,gain) in enumerate(segments):
        for k in range(n):
            rate=roots[offset+k]
            if k+1<n:q=rate*gain
            elif i+1<len(segments):q=min(join_rate,rate)*segments[i+1][3]
            else:q=0
            products.append(q)
        offset+=n
    assert products[-1]==0
    return products


def possible_held_units(products):
    """Upper bound on L-F at every boundary, including the initial zero.

    L is the actual lead and F its Q16 floor. Holding a fractional unit
    requires the preceding lead to exceed the new floor. The projection
    is monotone in previous lead and largest for nonpositive pending.
    """
    held=[0];upper=0
    for q in products:
        upper=projected_lead(q,upper,0)
        held.append(upper-q//65536)
    return held


def fixed_signed_slots(segments,leads,ratio_nonzero):
    """Ordered atomic base/optional ECMP events, then a lead boundary.

    Include zero floor deltas since a held unit may be released there.
    """
    slots=[];offset=0;old_lead=0
    for n,e,sign,_ in segments:
        for k in range(n):
            due=((k+1)*e+n-1)//n-(k*e+n-1)//n
            assert due in (0,1)
            lead=leads[offset];offset+=1
            events=[(sign,False)] if due else []
            if due and ratio_nonzero:events.append((sign,True))
            events.append((lead-old_lead,False))
            old_lead=lead;slots.append(events)
    assert offset==len(leads)
    return slots


def signed_excursion_weights(slots,held=None):
    """Greedy earliest-end disjoint excursions with signed sum >=2.

    Each new alignment after the first requires such an excursion of
    its own sign since the preceding alignment. Service moves pending
    toward zero and cannot cross it. Starting at the last nonnegative
    (or nonpositive) debt, the signed additions through the alignment
    must sum to at least two in the new direction. These intervals are
    disjoint. For each sign separately allow every favorable optional
    ECMP store and omit every unfavorable one; this dominates any
    actual optional-store sequence. Keep atomic stores separate.
    Max suffix sum clamped to zero locates the earliest qualifying end.
    Greedy earliest end maximizes the number of disjoint intervals.
    Starting at an arbitrary later slot with a fresh seed cannot
    find more ends than the globally started greedy pass in that range:
    its first end is no earlier and its subsequent starts no earlier.

    For floor slots the signed lead sum of ANY interval of atomic
    events differs by h_end-h_start, h=L-F in {0,1}. In the positive
    pass allow an extra h_end only at the tested end. In the negative
    pass seed each candidate start (including resets) with h_start.
    Never add a held unit per event. The last event of each fixed slot
    is its lead boundary, even if the floor does not change.
    """
    positive=[];negative=[];hits=[[],[]];acc=[0,0]
    if held is not None:assert len(held)==len(slots)+1 and held[0]==0
    carry=0
    for j,events in enumerate(slots):
        positive.append(sum(max(0,v) for v,_ in events))
        negative.append(sum(max(0,-v) for v,_ in events))
        count=[0,0]
        for k,(value,optional) in enumerate(events):
            if held is not None and k+1==len(events):carry=held[j+1]
            for i,sign in enumerate((1,-1)):
                v=sign*value
                if optional and v<0:continue
                seed=carry if i else 0
                acc[i]=max(seed,acc[i]+v)
                if acc[i]+(0 if i else carry)>=2:
                    count[i]+=1;acc[i]=seed
        for i in range(2):hits[i].append(count[i])
    return positive,negative,hits[0],hits[1]


def signed_excursion_window(periods,weights,window,held=None):
    pos,neg,p,m=(weighted_slot_window(periods,w,window,held if i==1 else None)
                 for i,w in enumerate(weights))
    # Each disjoint interval also consumes >=2 favorable additions.
    p=min(p,pos//2);m=min(m,neg//2)
    # After the first alignment, signs alternate. Charge two boundary
    # vectors in addition to the first alignment with unknown carry.
    # Initial debt is zero at chain admission; physical service cannot
    # increase magnitude, so sign-specific whole-chain totals bound carry.
    return dict(positiveAdditionsUpper=pos,negativeAdditionsUpper=neg,
                positiveExcursionsUpper=p,negativeExcursionsUpper=m,
                directionServicesUpper=min(p+m+3,2*min(p,m)+4),
                carryPendingUpper=min(32768,max(sum(weights[0]),sum(weights[1]))),
                releaseProof=False)


def signed_excursion_self_test():
    import random
    rng=random.Random(3201741);tested=0
    for _ in range(5000):
        n=rng.randrange(1,33);periods=[rng.randrange(5,100) for _ in range(n)]
        pending=rng.randrange(-20,21);direction=rng.choice((-1,0,1));anchor=end=0
        slots=[];align=[]
        def service(stamp):
            nonlocal pending,direction
            if pending:
                sign=1 if pending>0 else -1
                if sign==direction: pending-=sign
                elif abs(pending)>=2:
                    direction=sign;align.append(stamp)
        for p in periods:
            start=max(end,anchor+p)+rng.randrange(20);anchor=start+32;end=anchor+5
            events=[(rng.choice((-1,1))*rng.randrange(1,8),rng.randrange(3)==0) for _ in range(rng.randrange(5))]
            slots.append(events)
            for k,(v,optional) in enumerate(events):
                for t in range(rng.randrange(4)):service(start+8*k+t)
                if not optional or rng.randrange(2):pending+=v
            for t in range(rng.randrange(4)):service(start+32+t)
        weights=signed_excursion_weights(slots)
        for w in (1,64,640,4096):
            upper=signed_excursion_window(periods,weights,w)['directionServicesUpper']
            starts={a for a in align}|{a+1 for a in align}|{a-w+1 for a in align}|{0}
            assert max(sum(t<=a<t+w for a in align) for t in starts)<=upper-2
            tested+=1
    return tested


def lower_slot_windows(periods,window):
    """Contiguous intersecting slots after dropping both boundary anchors."""
    from bisect import bisect_right
    assert periods and window>0
    times=[0]
    for p in periods[1:]:times.append(times[-1]+p)
    n=len(periods)
    def ranges():
        for left in range(n):
            right=n if left+1>=n else min(n,bisect_right(times,times[left+1]+window-1)+1)
            yield left,right
    return times,ranges()


def weighted_slot_window(periods, weights, window, entering=None):
    """All internal anchors lie in the window; first/last may lie outside."""
    assert len(periods)==len(weights)
    _,ranges=lower_slot_windows(periods,window)
    prefix=[0]
    for w in weights:prefix.append(prefix[-1]+w)
    return max(prefix[right]-prefix[left]+(entering[left] if entering is not None else 0)
               for left,right in ranges)


def fixed_transition_upper(periods,terminal,window):
    """Ready Advance chain: one activation, one vector per terminal slot.

    Each nonfinal terminal slot retires and initializes its ready
    successor in the same vector (positive attained exit root, no brake,
    overtravel or reservation failure). Advance has no nominal E suffix.
    Append an artificial first slot for initial activation, which has no
    nominal anchor. Its artificial anchor is NEVER interior: any range
    containing it starts there. The lower span calculation consequently
    uses only genuine nominal anchors when it drops both boundary slots.
    """
    assert len(periods)==len(terminal) and terminal[-1]==1
    assert all(v in (0,1) for v in terminal)
    return weighted_slot_window([0]+list(periods),[1]+list(terminal),window)


def fixed_transition_self_test():
    import random
    rng=random.Random(3201760);count=0
    for _ in range(1000):
        n=rng.randrange(1,65)
        periods=[rng.randrange(1,1000) for _ in range(n)]
        terminal=[int(rng.randrange(4)==0) for _ in range(n)]
        terminal[-1]=1
        end=anchor=rng.randrange(1,50)
        transitions=[(0,end)]
        for p,last in zip(periods,terminal):
            start=max(end,anchor+p)+rng.randrange(20)
            anchor=start+rng.randrange(1,10)
            end=anchor+rng.randrange(1,10)
            if last:transitions.append((start,end))
        for w in (1,64,640,4096,160000):
            upper=fixed_transition_upper(periods,terminal,w)
            starts={v+d for bounds in transitions for v in bounds for d in (0,1,-w,1-w)}
            for start in starts:
                assert sum(a<start+w and b>start for a,b in transitions)<=upper
                count+=1
    return count


def fixed_profile_phase_counts(periods,plan,recompute,window):
    """Component-wise cover of joint plan/recompute/terminal idle counts.

    Nonnegative weights permit the largest contiguous active range.
    If idle also intersects, the active range must be a suffix: all
    anchors after its first slot are inside the active part (including
    the final slot, which precedes terminal idle). Subtract their lower
    span from W before charging idle, allowing one intersecting carry.
    No assumption about actual execution latency or idle cut location.
    """
    assert len(periods)==len(plan)==len(recompute)
    times,ranges=lower_slot_windows(periods,window)
    p=[0];r=[0];cover={};n=len(times)
    for a,b in zip(plan,recompute):
        assert 0<=b<=a<=1
        p.append(p[-1]+a);r.append(r[-1]+b)
    def add(a,b,idle):
        cover[a,b]=max(cover.get((a,b),0),idle)
    def idle_count(length):return (length+3000)//3001+1 if length>0 else 0
    add(0,0,idle_count(window))
    for left,right in ranges:
        add(p[right]-p[left],r[right]-r[left],0)
        span=times[-1]-times[min(n-1,left+1)]
        if span<window:
            add(p[-1]-p[left],r[-1]-r[left],idle_count(window-span))
    return [[a,b,idle] for (a,b),idle in sorted(cover.items())]


def fixed_phase_self_test():
    import random
    rng=random.Random(3201754);tested=0
    for _ in range(500):
        n=rng.randrange(1,33);periods=[rng.randrange(1,5000) for _ in range(n)]
        plan=[rng.randrange(2) for _ in periods];plan[-1]=0
        recompute=[rng.randrange(2)*p for p in plan]
        anchor=end=0;slots=[];idle=[]
        for period in periods:
            start=max(end,anchor+period)+rng.randrange(20)
            anchor=start+rng.randrange(1,10);end=anchor+rng.randrange(1,10)
            slots.append((start,end))
        start=end+rng.randrange(20)
        for k in range(4):
            idle.append((start,start+rng.randrange(1,20)))
            start+=3001+rng.randrange(100)
        for w in (1,64,640,4096,160000):
            cover=fixed_profile_phase_counts(periods,plan,recompute,w)
            starts={0}|{v+d for bounds in slots+idle for v in bounds for d in (0,1,-w,1-w)}
            observed=set()
            for start in starts:
                end=start+w
                active=[k for k,(a,b) in enumerate(slots) if a<end and b>start]
                observed.add((sum(plan[k] for k in active),sum(recompute[k] for k in active),sum(a<end and b>start for a,b in idle)))
            assert all(any(a>=p and b>=r and c>=i for a,b,c in cover) for p,r,i in observed)
            tested+=len(starts)
    return tested


def fixed_profile_self_test():
    import random
    rng=random.Random(3201735)
    checked=0
    for _ in range(5000):
        # Arbitrary nonoverlapping vectors around anchors. The oracle
        # only receives lower anchor distances, never actual timing.
        n=rng.randrange(1,33);periods=[rng.randrange(1,200) for _ in range(n)]
        # Also exercise arbitrary nonnegative lead-variation weights.
        weights=[rng.randrange(16384) for _ in range(n)]
        vectors=[];anchor=0;end=0
        for p in periods:
            start=max(end,anchor+p)+rng.randrange(20)
            anchor=start+rng.randrange(40)
            end=anchor+1+rng.randrange(40)
            vectors.append((start,end))
        for w in (1,64,640,4096):
            starts={s for s,e in vectors}|{e for s,e in vectors}|{s-w+1 for s,e in vectors}
            assert max(sum(v for (s,e),v in zip(vectors,weights) if s<t+w and e>t) for t in starts)<=weighted_slot_window(periods,weights,w)
            checked+=1
    return checked


def exclusive_plan_idle_charge(window, period, plan_cost, idle_cost):
    """Cover active-plan and terminal-idle work without simultaneous rates.

    A ready, immutable chain retires once. There is no initial idle wait
    under the admitted-ready contract and no subsequent activation.
    Partition the half-open window at the end of the last retirement
    vector. Plan-only intersections live entirely on the active side;
    idle-tail intersections on the other. Long/CMP subevents are NOT
    assigned exclusively to either side and are charged separately.
    For lengths A and I, A+I<=W, counts are <=ceil(A/P)+2 and
    ceil(I/3001)+1, with zero for empty sides. Round up each density,
    allow the respective carry margins, and cover every partition with
    W times the larger density. No replay-derived phase duration.
    """
    assert type(window) is int and window>0
    assert type(period) is int and period>0
    assert type(plan_cost) is int and type(idle_cost) is int
    assert min(plan_cost,idle_cost)>=0
    return max((window*plan_cost+period-1)//period,
               (window*idle_cost+3000)//3001)+3*plan_cost+2*idle_cost


def exclusive_plan_idle_self_test():
    import random
    rng=random.Random(3201734)
    for _ in range(25000):
        w=rng.randint(1,200000);p=rng.randint(512,640000000)
        a=rng.randint(0,12000);b=rng.randint(0,8000);cut=rng.randint(0,w)
        x=0 if not cut else (cut+p-1)//p+2
        y=0 if cut==w else (w-cut+3000)//3001+1
        assert a*x+b*y<=exclusive_plan_idle_charge(w,p,a,b)
    return 25000


def transition_window_upper(segment_slots, period, window):
    """Bound intersecting activation/retirement vectors for a ready chain.

    Boundary 0 contains activation of the first segment; each interior
    boundary contains retirement of its predecessor and activation of
    its successor (possibly combined in one vector); the last contains
    final retirement. Each boundary therefore has weight 1 or 2.

    Between the END of boundary i and START of boundary i+1, the first
    through penultimate nominal anchors of segment i must occur.
    Their span is at least max(0, n-2)*period. The final nominal slot
    may be in the retirement vector itself, so its anchor is deliberately
    not credited. A singleton has no credited separation. The bounds
    require ordinary ready immutable entries traversed once, no
    suspend/abort/refill, and Timer1 self-exclusion. Boundary spans can
    include a deferred physical E suffix; charging the entire span only
    overcounts intersecting vectors. Do not use the duration of a
    replayed transition as an arrival bound.
    """
    assert segment_slots and all(type(n) is int and n>0 for n in segment_slots)
    assert type(period) is int and period>0 and type(window) is int and window>0
    weights=[1]+[2]*(len(segment_slots)-1)+[1]
    gap=[max(0,n-2)*period for n in segment_slots]
    best=0
    for first in range(len(weights)):
        span=0
        count=weights[first]
        best=max(best,count)
        for last in range(first+1,len(weights)):
            span+=gap[last-1]
            if span>=window:break
            count+=weights[last]
            best=max(best,count)
    return best


def transition_window_self_test():
    """Random concrete schedules, half-open arbitrary phase, no trace input."""
    import random
    from printline_layout import QUEUE_CAPACITY
    rng=random.Random(3201716)
    tested=0
    for _ in range(2500):
        ns=[rng.randint(1,32) for _ in range(rng.randint(1,24))]
        period=rng.randint(1,1000)
        t=rng.randint(0,100)
        vectors=[]
        for i in range(len(ns)+1):
            # Two independent vectors or a combined transition.
            k=rng.randint(1,2) if 0<i<len(ns) else 1
            for _ in range(k):
                end=t+rng.randint(1,1000)
                vectors.append((t,end))
                t=end+rng.randint(0,1000)
            if i<len(ns):t+=max(0,ns[i]-2)*period+rng.randint(0,1000)
        for w in (1,period,period*2,period*10,period*100,t+1):
            bound=transition_window_upper(ns,period,w)
            # Intersecting half-open intervals change at either a vector
            # end or when the right edge passes a vector's first cycle.
            starts={0}
            for start,end in vectors:
                starts.update((start,end-1,start-w+1,end))
            actual=max(sum(start<s+w and end>s for start,end in vectors) for s in starts)
            assert actual<=bound<=2*len(ns),(ns,period,w,actual,bound)
            tested+=1
    assert transition_window_upper([192]*3,3200,160000)==2
    assert transition_window_upper([1]*24,3200,1)==48
    assert transition_window_upper([0x7fffffff]*24,512,160000)==2
    # Retain the old 24-segment vectors and test both full-ring extremes.
    assert transition_window_upper([1]*QUEUE_CAPACITY,3200,1)==2*QUEUE_CAPACITY
    assert transition_window_upper([0x7fffffff]*QUEUE_CAPACITY,512,160000)==2
    return tested+5


def zero_correction_other_upper(window, advance, positive_base, negative_base, max_lead):
    """Intersecting non-plan/transition vectors for an uninterrupted ready X/E chain.

    Requires no CMP debt/publications, Z slots, suspend, direct, rearm,
    terminal stop, stale pending Timer1 compare or early TOP wrap.
    Long continuation compares follow a programmed TOP >=32768.
    Queue retries (including a final slot awaiting nominal E) program
    TOP >=512. Empty-tail idle compares program TOP >=3000.
    For each class one intersecting carry-in is allowed; later compares
    are separated by the inclusive TOP+1. No latency credit.

    From reset q=pending-lead, physical E service moves q one step toward
    -lead. Thus -max_lead-negative_base <= q <= positive_base at every
    transaction boundary, even under arbitrary service/cancellation.
    Reserve two base steps in either direction, without assuming
    service progress. The sign-specific totals bound the ENTIRE chain.
    """
    assert type(window) is int and window>0
    assert type(advance) is bool
    assert min(positive_base,negative_base,max_lead)>=0
    assert max_lead<=16383
    no_retry=advance and positive_base<=16382 and negative_base+max_lead<=32765
    def intersect(gap):return (window+gap-1)//gap+1
    counts=dict(longChunk=intersect(32769),idleTail=intersect(3001),
                eWait=0 if no_retry else intersect(513))
    return dict(counts=counts,total=sum(counts.values()),
                advanceReservationNeverRejects=no_retry,
                signedQEnvelope=[-max_lead-negative_base,positive_base],
                releaseProof=False)


def stable_cmp_other_upper(window, advance, positive_base, negative_base, max_lead, target):
    """Same ready X/E contract, but one immutable admitted correction target.

    The pending sign and magnitude do not change between scheduling a
    short continuation and its service. No intervening vector, Z path,
    limit/ready change or sticky compare. The clock credits TOP+1, so a
    short continuation selected by correctionRetryAt must emit a pulse.
    The idle reset can only increase the threshold after 102034 cycles,
    already beyond the largest threshold of 51017. Long chunks need
    not emit a pulse. A final settled target emits no new short request.
    A physical rise inside each short vector has separation >=6002.
    Allow both intersecting edge vectors, even when their rise lies
    outside the half-open window. Also cap by the entire fixed target.
    No general foreground/CMP-mutation or release proof.
    """
    assert type(target) is int and target!=0
    other=zero_correction_other_upper(window,advance,positive_base,negative_base,max_lead)
    # This first extension requires Advance with provably no E retry.
    assert other["advanceReservationNeverRejects"]
    other["counts"]["cmpShort"]=min(abs(target),(window+6001)//6002+2)
    other["total"]=sum(other["counts"].values())
    return dict(other,stableCorrectionTarget=target)


def stable_cmp_other_self_test():
    """Exhaust threshold transition at/around the idle reset and short deadlines."""
    checked=0
    for level in range(16):
        threshold=(level+2)*3001
        for age in (-30000,-1,0,1,threshold-1,threshold,threshold+1,
                    51017,102033,102034,102035):
            for phase in (0,1,128,1000,3000,16000,32767,61000):
                elapsed=max(0,age+phase)
                chosen=51017 if elapsed>=102034 else threshold
                request=chosen-age if chosen-age>phase else phase+1
                for nominal in (3000,16000,32768,65279,65280,640000000):
                    top=min(nominal if nominal<65280 else 32768,request)
                    actual=max(top,phase+128)
                    if actual<32768 and nominal>actual:
                        # Under the short-continuation premises, no
                        # compare was lost and this is a CMP request.
                        assert request<min(nominal if nominal<65280 else 32768,32768)
                        next_age=age+actual+1
                        assert next_age>=(51017 if next_age>=102034 else threshold)
                        checked+=1
    assert checked>0
    for target in (-32,32):
        row=stable_cmp_other_upper(160000,True,1000,0,99,target)
        assert row["counts"]["cmpShort"]==29 and row["counts"]["eWait"]==0
    return checked+2


def zero_correction_other_self_test():
    """Concrete release/entry/exit chronology plus signed debt induction."""
    import random
    rng=random.Random(3201719)
    windows=transactions=0
    for _ in range(1200):
        events=[]
        release=0
        previous="normal"
        # Stress every reason with arbitrary intervening normal vectors,
        # including a single window carry-in and delays before entry.
        gaps={"normal":1,"longChunk":1,"idleTail":3001,"eWait":513}
        end=0
        for i in range(rng.randint(2,70)):
            reason=rng.choice(tuple(gaps))
            if i:
                release+=max(gaps[previous],32769 if reason=="longChunk" else 1,end-release)+rng.randrange(80)
            start=release+rng.randrange(200)
            end=start+rng.randint(1,1000)
            events.append((reason,start,end))
            previous=reason
        for w in (1,513,640,3001,4096,32769,160000):
            bounds=zero_correction_other_upper(w,False,0,0,0)["counts"]
            for reason,upper in bounds.items():
                intervals=[(s,e) for r,s,e in events if r==reason]
                starts={0}|{s for s,e in intervals}|{s-w+1 for s,e in intervals}|{e for s,e in intervals}
                observed=max(sum(s<t+w and e>t for s,e in intervals) for t in starts)
                assert observed<=upper,(reason,w,observed,upper)
            windows+=1
        limit=rng.randint(0,16383)
        lead=q=positive=negative=0
        for _ in range(rng.randint(1,100)):
            event=rng.randrange(4)
            if event==0:
                lead=rng.randint(0,limit)
            elif event==1:
                count=rng.randint(1,2)
                q+=count;positive+=count
            elif event==2:
                count=rng.randint(1,2)
                q-=count;negative+=count
            else:
                pending=q+lead
                q-=int(pending>0)-int(pending<0)
            bounds=zero_correction_other_upper(640,True,positive,negative,limit)
            assert bounds["signedQEnvelope"][0]<=q<=bounds["signedQEnvelope"][1]
            assert bounds["advanceReservationNeverRejects"]
            assert -32765<=q<=16382
            transactions+=1
    assert zero_correction_other_upper(640,True,16382,16382,16383)["advanceReservationNeverRejects"]
    assert not zero_correction_other_upper(640,True,16383,0,0)["advanceReservationNeverRejects"]
    assert not zero_correction_other_upper(640,True,0,16383,16383)["advanceReservationNeverRejects"]
    return dict(windowCases=windows,signedDebtTransactions=transactions)


class PreparedQueueEnvelope:
    """Independent conditional arrival/work-class bounds for a fixed queue.

    Input is the prepared geometry, vMax, acceleration and Q16 gain;
    no observed periods, service times, debt, or work-class counts enter.
    Each segment is (primarySlots, nominalESlots, sign, advanceGainQ16).
    The uniform vMax and acceleration here match the prepared replay;
    they are not new production limits.

    Reviewed ordinary single-slot energy owner: initialized roots are
    <= vMax; boundedReducedEnergy stays within [0,vMax**2] and changes
    energy by at most 2*acceleration per slot. DigitFlow may only reduce
    the target; the zero-root rest triangle cannot shorten the period.
    Exact ceil(32000000/(root0+root1)) therefore gives
    P >= ceil(16000000/vMax), including segment entry and braking.

    Each completed slot's anchor follows its base E stores, and the next
    nominal slot follows its full anchored period. No early compare,
    temporary TOP wrap, prefix repayment, lost ownership, or unsafe
    compare split. On a continuous join the destination period applies;
    a deferred E suffix/activation can only add time. Retries consume
    no nominal slot. All prepared entries are ordinary, ready, immutable
    and traversed once, with no reset/suspend/direct/abort or refill.

    A vector intersecting a half-open window but whose slot anchor lies
    outside can be charged at either edge (Timer1 is self-excluded).
    A plan-only vector must complete a slot; each segment contributes
    at most one initialization and one retirement vector. Other vectors
    are bounded only under the additional zero-correction X/E contract.
    """
    def __init__(self, segments, maximum, acceleration, advance, scale_publications=None, zero_correction_x_chain=False, stable_cmp_target=0, fixed_join_rate=None):
        from math import isqrt
        assert type(maximum) is int and 1<=maximum<=31250
        assert type(acceleration) is int and 0<acceleration<1024000000
        assert type(advance) is bool
        assert segments and all(len(seg)==4 for seg in segments)
        assert all(type(g) is int and 0<=g<=32768 and (advance or not g)
                   for _,_,_,g in segments)
        self.period=(16000000+maximum-1)//maximum
        self.primary=NominalChainEnvelope([(n,n,1,self.period) for n,_,_,_ in segments])
        self.base=NominalChainEnvelope([(n,e,sign,self.period) for n,e,sign,_ in segments])
        self.segment_count=len(segments)
        self.segment_slots=tuple(n for n,_,_,_ in segments)
        self.slots=sum(self.segment_slots)
        self.maximum=maximum
        self.acceleration=acceleration
        self.advance=advance
        assert type(zero_correction_x_chain) is bool
        self.zero_correction_x_chain=zero_correction_x_chain
        assert type(stable_cmp_target) is int and not (zero_correction_x_chain and stable_cmp_target)
        self.stable_cmp_target=stable_cmp_target
        self.positive_base=2*sum(e for _,e,sign,_ in segments if sign>0)
        self.negative_base=2*sum(e for _,e,sign,_ in segments if sign<0)
        assert scale_publications is None or type(scale_publications) is int and scale_publications>=0
        self.scale_publications=scale_publications
        self.fixed_profile=None
        self.fixed_leads=None  # Exact floor targets, independent of pending debt.
        self.fixed_held=None
        self.fixed_signed_weights=None
        if fixed_join_rate is not None:
            assert type(fixed_join_rate) is int and 0<fixed_join_rate<=maximum and scale_publications==0
            # Diagnostic materialization limit only; the general compressed
            # bound remains available for arbitrarily large segments.
            if self.slots<=4096:
                self.fixed_profile=fixed_profile_slots(self.segment_slots,maximum,acceleration,fixed_join_rate)
                if advance:
                    products=fixed_lead_products(segments,self.fixed_profile[3],fixed_join_rate)
                    self.fixed_leads=[q//65536 for q in products]
                    self.fixed_held=possible_held_units(products)
                    self.fixed_signed_weights=tuple(signed_excursion_weights(
                        fixed_signed_slots(segments,self.fixed_leads,ratio),self.fixed_held)
                        for ratio in (False,True))
        self.horizon=(maximum**2+2*acceleration-1)//(2*acceleration)
        self.segment_lead_sum=sum(maximum*g//65536 for _,_,_,g in segments)
        gain=max(g for _,_,_,g in segments)
        # From initial zero L never exceeds the highest floor reached.
        self.maximum_lead=maximum*gain//65536
        # For |x-y|<=drop, |floor(sqrt(x))-floor(sqrt(y))|<=ceil(sqrt(drop)).
        # A Q16 floor product can change by at most ceil(gain*dRoot/65536).
        self.root_change=min(maximum,isqrt(2*acceleration-1)+1)
        self.floor_change=min(self.maximum_lead,(gain*self.root_change+65535)//65536)
        self.lead_change=min(self.maximum_lead,self.floor_change+1)

    def upper(self, window, ratio_units):
        base=self.base.base_upper(window,ratio_units)
        anchors=self.primary.count_upper(window)
        slot_vectors=min(self.slots,anchors+2)
        transitions=transition_window_upper(self.segment_slots,self.period,window)
        # Nonfinal same-segment publications use the same gain; initial
        # and terminal/join publications may change gain/rate and are
        # separately charged. Normal final retirement releases lead;
        # no additional foreground lead/reset owner in this contract.
        lead_updates=slot_vectors+transitions if self.maximum_lead else 0
        # With h=L-F, L' lies between L and F'. Thus (L'-L)+ <=
        # (F'-F)+ and (L-L')+ + h' <= (F-F')+ + h. Charge at most
        # one entering held unit across all slots and transitions,
        # and none for whole-chain bounds (initial h=0).
        variation=(slot_vectors*self.floor_change+transitions*self.maximum_lead+
                   int(self.maximum_lead>0))
        # The fixture starts with zero DigitFlow scale. The caller must
        # bound every external scale publication for the ENTIRE prepared
        # chain, not use a replay maximum. A stable effective target
        # (min(target energy, decreasing stop cap)) yields an energy
        # sequence with at most one rising and one falling part.
        # Extend each such run's lead with zero at either end: the
        # triangle inequality covers gain/target discontinuities and
        # normal initial/final zero lead, without assuming cancellation.
        chain_variation=None
        recompute=scale_divide=rest=None
        if self.scale_publications is not None:
            s=self.scale_publications
            chain_variation=2*(self.segment_lead_sum+s*self.maximum_lead)
            variation=min(variation,chain_variation)
            # If a reduced target can round to zero, the plateau cache
            # is unavailable: do not impose a new lower speed bound.
            positive=self.maximum>=20 or s==0
            # With positive stable target, at most H arms to reach its
            # exact energy outside the stopping horizon, plus cache
            # publication and the prior-root equality; tail <= H arms.
            # A new scale epoch can restart this work, not the tail.
            global_recompute=(self.horizon*self.segment_count+
                (self.horizon+2)*(self.segment_count+s)) if positive else self.slots
            recompute=min(slot_vectors,global_recompute)
            # A divide needs a changed nonzero sampled scale. Zero at
            # every arm excludes it, even at initial cache invalidation.
            scale_divide=min(self.slots,self.segment_count+s) if s else 0
            # With target>=1 and remainingAfter>=1, a valid arm
            # from energy zero reaches at least one; two zero roots
            # can only occur at a segment's final arm.
            rest=min(self.slots,self.segment_count if positive else self.slots)
        plan_only=slot_vectors
        fixed_counts=None
        direction=None
        if self.fixed_profile is not None:
            periods,plan,ramp,_=self.fixed_profile
            fixed_counts=dict(planOnly=weighted_slot_window(periods,plan,window),
                              recompute=weighted_slot_window(periods,ramp,window),
                              planRampIdleCover=fixed_profile_phase_counts(periods,plan,ramp,window))
            plan_only=min(plan_only,fixed_counts['planOnly'])
            recompute=min(recompute,fixed_counts['recompute'])
            if self.fixed_leads is not None:
                delta=[abs(y-x) for x,y in zip([0]+self.fixed_leads,self.fixed_leads)]
                held=self.fixed_held
                fixed_counts['leadVariation']=weighted_slot_window(periods,delta,window,held)
                # A deferred release can change lead on a flat floor.
                # Each actual mutation consumes at least one unit of variation.
                possible=[int(d!=0 or h) for d,h in zip(delta,held)]
                fixed_counts['leadPublications']=min(fixed_counts['leadVariation'],
                    weighted_slot_window(periods,possible,window))
                variation=min(variation,fixed_counts['leadVariation'])
                lead_updates=min(lead_updates,fixed_counts['leadPublications'])
                direction=signed_excursion_window(periods,
                    self.fixed_signed_weights[int(ratio_units!=0)],window,held)
        other=(zero_correction_other_upper(window,self.advance,self.positive_base,
                 self.negative_base,self.maximum_lead) if self.zero_correction_x_chain else None)
        stable=(stable_cmp_other_upper(window,self.advance,self.positive_base,
                self.negative_base,self.maximum_lead,self.stable_cmp_target) if self.stable_cmp_target else None)
        scoped_other=other or stable
        if fixed_counts is not None and self.advance and scoped_other and scoped_other['advanceReservationNeverRejects']:
            periods,plan,_,roots=self.fixed_profile
            # Nonfinal segment exit energy is positive in the admitted
            # fixed profile. Verify the oracle's attained exit roots.
            offset=0
            for n in self.segment_slots[:-1]:
                offset+=n
                assert roots[offset-1]>0
            fixed_counts['transition']=fixed_transition_upper(periods,[1-p for p in plan],window)
            transitions=min(transitions,fixed_counts['transition'])
        return dict(base,minimumArmedSlotPeriodCycles=self.period,
                    maximumPreparedRate=self.maximum,accelerationPrim=self.acceleration,
                    advanceEnabled=self.advance,
                    primaryAnchorCountUpper=anchors,slotIntersectingVectorUpper=slot_vectors,
                    queuePlanOnlyIntersectingUpper=plan_only,
                    fixedProfileWindowCounts=fixed_counts,
                    fixedProfileDirectionEnvelope=direction,
                    queueTransitionIntersectingUpper=transitions,
                    wholeChainTransitionUpper=2*self.segment_count,
                    maximumLeadUpperSteps=self.maximum_lead,
                    sameSegmentRootChangeUpper=self.root_change,
                    sameSegmentLeadChangeUpperSteps=self.lead_change,
                    leadPublicationCountUpper=lead_updates,
                    leadVariationUpperSteps=variation,
                    wholeChainLeadVariationUpperSteps=chain_variation,
                    externalScalePublicationsUpper=self.scale_publications,
                    queueHorizonSlots=self.horizon,
                    queuePlanOnlyRecomputeUpper=recompute,
                    queueScaleDivideUpper=scale_divide,
                    queueRestPeriodUpper=rest,
                    absoluteNetLeadUpperSteps=self.maximum_lead,
                    absoluteAdditionsUpper=base["absoluteBaseAdditionsUpper"]+variation,
                    atomicAdditionsUpper=base["absoluteBaseAdditionsUpper"]+lead_updates,
                    zeroCorrectionXChainOther=other,
                    stableCmpXChainOther=stable,
                    remainingTimer1WorkClassCountUpper=(other or stable or {}).get("total"),
                    conditional=True,releaseProof=False)


def queue_work_class(tags):
    """Disjoint linked cost predicates, not an arrival or path assumption."""
    if set(tags)&{"queueEnergyStart","queueInitialize","queueFinish"}:
        return "transition"
    if "queueEnergyPlan" in tags:
        return "planOnly"
    return "other"


def prepared_queue_rare_work_self_test():
    """Independent model of stable target/cache/horizon and zero bridges.

    Count entire valid single-segment chains. Failed stop envelopes are
    not eligible. No assertion about timing of actual AVR publications.
    """
    from math import isqrt
    import random
    rng=random.Random(3201714)
    valid=zero_targets=0
    for _ in range(25000):
        maximum=rng.randint(1,31250)
        accel=rng.randint(1,1023999999) if rng.randrange(2) else rng.randint(1,10000000)
        drop=2*accel
        horizon=(maximum**2+drop-1)//drop
        n=rng.randint(1,200)
        gain=rng.randint(0,32768)
        entry=rng.randrange(maximum+1)
        exit_rate=rng.randrange(maximum+1)
        energy=entry**2
        peak=previous=entry
        scale=target=changes=recompute=divide=rest=0
        cached_scale=65535
        lead=[entry*gain//65536]
        all_positive=True
        for remaining in range(n,0,-1):
            if rng.randrange(20)==0:
                value=rng.choice((0,rng.randint(1024,20480)))
                changes+=int(value!=scale)
                scale=value
            if cached_scale!=scale:
                cached_scale=scale
                target=maximum*1024//scale if scale else maximum
                divide+=bool(scale)
            elif target and previous==peak==target and energy==peak**2 and (remaining>horizon or energy<=exit_rate**2):
                previous=peak
                lead.append(peak*gain//65536)
                continue
            all_positive &= target>0
            recompute+=1
            cap=exit_rate**2+drop*(remaining-1) if remaining-1<horizon else 0xffffffff
            desired=min(target**2,cap)
            end=energy+max(-drop,min(drop,desired-energy))
            if end>cap:break
            previous,peak=peak,isqrt(end)
            energy=end
            rest+=not(previous+peak)
            lead.append(peak*gain//65536)
        else:
            e=PreparedQueueEnvelope([(n,n,1,gain)],maximum,accel,True,changes)
            row=e.upper(n*e.period,0)
            assert recompute<=row["queuePlanOnlyRecomputeUpper"]
            assert divide<=row["queueScaleDivideUpper"]
            assert rest<=row["queueRestPeriodUpper"]
            variation=sum(abs(x-y) for x,y in zip([0]+lead,lead+[0]))
            assert variation<=row["wholeChainLeadVariationUpperSteps"]
            if all_positive:assert rest<=1
            valid+=1
            zero_targets+=not all_positive
    assert valid>24000 and zero_targets>0
    return dict(validChains=valid,zeroTargetChains=zero_targets)


def held_profile_self_test():
    """Exercise late releases, joins and signed excursions independently."""
    import random
    # Slot two drops from 4 to a fractional target, slot three releases
    # the remaining unit on a flat floor. Counting floor changes misses it.
    segs=[(2,1,1,3000),(5,2,-1,1250)]
    chain=PreparedQueueEnvelope(segs,100,5000,True,0,fixed_join_rate=100)
    assert chain.fixed_leads==[4,1,1,1,1,1,0]
    assert projected_lead(125000,4,0)==2 and projected_lead(125000,2,1)==1
    assert projected_lead(65536,2,-1)==1 and projected_lead(0,1,-1)==0
    assert chain.upper(1,0)['fixedProfileWindowCounts']['leadPublications']==3
    # 5^2 - 3^2 = 2*a. A previously held unit makes a legal
    # same-segment change twice the one-step floor bound.
    c=PreparedQueueEnvelope([(5,5,1,16000)],20,8,True)
    prior=projected_lead(5*16000,4,0)
    assert c.floor_change==1 and prior-projected_lead(3*16000,prior,1)==c.lead_change==2
    rng=random.Random(440432)
    for _ in range(250):
        segments=[]
        for i in range(rng.randint(1,5)):
            n=rng.randint(1,12)
            segments.append((n,rng.randint(0,n),rng.choice((-1,1)),rng.randint(0,32768)))
        # A successor may have just one slot to stop from the join.
        join=rng.randint(1,100)
        accel=rng.randint((join**2+1)//2,5000)
        chain=PreparedQueueEnvelope(segments,100,accel,True,0,fixed_join_rate=join)
        periods,_,_,roots=chain.fixed_profile
        assert chain.fixed_leads==fixed_lead_sequence(segments,roots,join)
        actual=[];last=0
        for j,q in enumerate(fixed_lead_products(segments,roots,join)):
            floor,frac=divmod(q,65536)
            pending=rng.choice((-1,0,1))
            nxt=floor+int(frac!=0 and floor<last and pending<=0)
            assert nxt==projected_lead(q,last,pending)
            assert floor<=nxt<=floor+chain.fixed_held[j+1]
            actual.append(nxt);last=nxt
        assert last==0
        delta=[abs(y-x) for x,y in zip([0]+actual,actual)]
        ratio=rng.randrange(2)
        weights=signed_excursion_weights(fixed_signed_slots(segments,actual,ratio))
        for w in (1,320001,16000000):
            row=chain.upper(w,ratio)
            assert weighted_slot_window(periods,delta,w)<=row['leadVariationUpperSteps']
            assert weighted_slot_window(periods,[int(d!=0) for d in delta],w)<=row['leadPublicationCountUpper']
            exact=signed_excursion_window(periods,weights,w)
            for key,value in exact.items():
                assert value<=row['fixedProfileDirectionEnvelope'][key],(key,actual,chain.fixed_leads)
    return 252


def prepared_queue_envelope_self_test():
    from math import isqrt
    import random
    rng=random.Random(3201710)
    tested=0
    for _ in range(12000):
        maximum=rng.randint(1,31250)
        accel=rng.randint(1,1023999999)
        gain=rng.randint(0,32768)
        c=PreparedQueueEnvelope([(1,1,1,gain)],maximum,accel,True)
        x=rng.randint(0,maximum**2)
        y=rng.randint(max(0,x-2*accel),min(maximum**2,x+2*accel))
        v0,v1=isqrt(x),isqrt(y)
        assert abs(v1-v0)<=c.root_change
        assert abs((v1*gain>>16)-(v0*gain>>16))<=c.floor_change
        prior=projected_lead(v0*gain,c.maximum_lead,0)
        for pending in (-1,0,1):
            actual=projected_lead(v1*gain,prior,pending)
            assert abs(actual-prior)<=c.lead_change
        d=v0+v1
        if d:assert (32000000+d-1)//d>=c.period
        row=c.upper(rng.randint(1,160000),rng.randint(0,1<<23))
        assert row["primaryAnchorCountUpper"]==1
        assert row["slotIntersectingVectorUpper"]==1
        assert row["queueTransitionIntersectingUpper"]==2
        tested+=1
    # Deliberately enormous segments must remain compressed.
    n=0x7fffffff
    c=PreparedQueueEnvelope([(n,n,1,1310),(n,0,1,0),(n,1,-1,301)],5000,228570,True)
    row=c.upper(160000,419430)
    assert row["minimumArmedSlotPeriodCycles"]==3200
    assert row["primaryAnchorCountUpper"]==50
    assert row["nominalFirstStoresUpper"]==50
    assert row["maximumLeadUpperSteps"]==99
    assert c.floor_change==14 and row["sameSegmentLeadChangeUpperSteps"]==15
    assert row["remainingTimer1WorkClassCountUpper"] is None
    return tested+1+held_profile_self_test()


def chain_envelope_self_test():
    from bisect import bisect_left
    import random
    rng=random.Random(3201701)
    cases=0
    for _ in range(500):
        segments=[]
        for _ in range(rng.randint(1,8)):
            n=rng.randint(1,32)
            segments.append((n,rng.randint(0,n),rng.choice((-1,1)),rng.randint(1,64)))
        c=NominalChainEnvelope(segments)
        elapsed=0;nominal=[];publications=[]
        ratio=rng.choice((0,1,419430,(1<<23)-1,1<<23))
        rem=rng.randrange(1<<23)
        for n,e,sign,p in segments:
            error=0
            for _ in range(n):
                elapsed+=p
                error-=e
                if error>=0:continue
                error+=n
                nominal.append(elapsed)
                publications.append((elapsed,sign))
                extra,rem=divmod(rem+sign*rng.randint(0,ratio),1<<23)
                if extra:publications.append((elapsed+int(p>1),extra))
        assert len(nominal)==c.nominal
        lower=[c.prefix(i) for i in range(c.nominal)]
        for k in range(1,c.nominal+1):
            expected=min(lower[i+k-1]-lower[i] for i in range(c.nominal-k+1))
            actual=min(nominal[i+k-1]-nominal[i] for i in range(c.nominal-k+1))
            assert c.minimum_span(k)==expected<=actual
            cases+=1
        starts={t for t,_ in publications}
        for w in (1,64,640,4096,16383,160000,rng.randint(1,elapsed)):
            got=c.base_upper(w,ratio)
            # Counts can change at both ends of a half-open window.
            for start in starts|{t-w+1 for t in starts}:
                n=bisect_left(nominal,start+w)-bisect_left(nominal,start)
                values=[v for t,v in publications if start<=t<start+w]
                assert n<=got["nominalFirstStoresUpper"]
                assert sum(map(abs,values))<=got["absoluteBaseAdditionsUpper"]
                assert abs(sum(values))<=got["absoluteNetBaseUpper"]
                cases+=1
    # Near signed32 segment limit: no materialized E or primary sequence.
    n=0x7fffffff
    dense=NominalChainEnvelope([(n,n,1,3200)])
    assert dense.count_upper(160000)==50
    assert dense.count_upper(n*3200)==n
    sparse=NominalChainEnvelope([(n,1,-1,3200),(n,0,1,3200),(n,1,1,3200)])
    assert sparse.count_upper(160000)==1
    assert sparse.minimum_span(2)==2*n*3200
    return cases+4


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
