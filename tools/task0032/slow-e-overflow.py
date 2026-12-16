#!/usr/bin/env python3
"""Conditional Timer0 wrap-to-ack certificates for isolated pure-E groups.

Reuses exact-image IRQ, E and cumulative foreground reports. The source
premises are the reviewed S3.140 slow plateau epoch, not general printing.
A shorter ready-clock wake and up to two intersecting groups extend the
conditional coverage. Neither this calculation nor an empty result selects
a firmware rate, waives a safety gate or establishes release readiness.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import re
from zipfile import ZipFile
from irq_response_cover import joint_open_charge, whole_group_work, self_test as joint_open_self_test

CLOCK = 16_000_000
WRAP = 16384
FIRST_PWM_EQUALITY = (159 % 64)*64
PREVIOUS_PWM_FLAG_AGE = 4096 - FIRST_PWM_EQUALITY - 64
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
TAGS = {"queueExecutor", "queueEnergyPlan", "correctionDeadline", "advanceLead"}
# Exact reviewed source identity. Changes to these paths require reviewing
# the operating-epoch induction, not merely regenerating linked costs.
# GPIO template replacement preserves pin values, IRQ ownership and
# fixed E pulse assembly; recompute exact linked costs.
# CU062: terminal veto also at the final publish and STEP gates.
# A fault ends this healthy epoch. No period, reservation size, pending E
# arithmetic, timer configuration or service order is carried across it.
# The slow pure-E epoch still uses the long arm (128 clocks). The
# extra 32 clocks apply only below TOP 3000 with no remainder. Settled
# correction still requests no deadline. The executor reuses the same
# squared target and skips only caps >= exit when target <= exit and
# before <= target. Re-evaluate the whole linked graph on each image.
PINS = {
    # The Timer1 dispatch and idle CMP path are the reviewed S3.145 implementation.
    # Combined panel-jog and X24: bounded pre/post-CMP gates exist only
    # on the nonzero remainder path excluded from this settled epoch.
    # X24 changes fan-only state, publications and COMPB work; OCR0B+=64,
    # E release and clock ownership are unchanged. Recompute linked costs.
    # Unified jerk candidate c6c16a33 / #2007: reviewed the full HAL,
    # StepExecutor, Motion and ZMotion changes against 90efd73b. HAL's
    # only change is the foreground scan reciprocal; OCR0B, Timer1
    # dispatch, and COMPA ownership are unchanged. Pure E / X / XY
    # settled queue paths cannot enter direct/scan/guarded branches.
    # Their plateau cache test, slot/E publication, CMP service with
    # zero pending correction, and sampled primary anchor are unchanged.
    # The new exact low-domain reciprocal only replaces equal-valued
    # division outside steady-cache reuse. GuardedRamp union removal
    # does not change the queued fields. New physical-edge deadline and
    # retry gates are guarded-direct-only; no nominal Z in this epoch.
    # Keep every original operating premise and recompute actual linked
    # vector and cumulative admission costs, never reuse old timings.
    # First-direct-wait fix: the additional predicate requires Direct
    # direction ownership, stopping phase, non-scan and zero completed
    # slots. It cannot discard an arm in the settled queued epoch. The
    # new conditional check is charged on the actual linked IRQ paths.
    # Task0041 keeps every flag/owner value and type, changes only the
    # spelling of constant declarations and a stale StepExecutor comment.
    # Preserve the identical fixed-sign queue premise and rerun linked costs.
    # Header guards and TemperatureReading namespace only: retain all
    # original operating premises and recompute linked costs on the new image.
    # 2026-12-06 time cleanup widens only the 100/150 ms typed age
    # constants; comparisons still use unsigned 32-bit elapsed time and
    # exactly the same inclusive limits. No service grant is changed.
    # Canonical pin identity: same GPIO operations and thermal grants.
    # The fresh linked analysis remains mandatory.
    # CU-025 removes only the unused RAM-gap diagnostic and its local weak
    # declarations; no clock, IRQ, timer or service grant changes.
    # CU-013: identical ADC batch/scale/rails and grant semantics; shared raw.
    # No clock, IRQ owner or operating-epoch change. Remeasure linked costs.
    # PR 283 keeps Timer0 initialization, both vectors, OCR0B ownership
    # and PWM phase intact. The diagnostic age check moves past the
    # foreground reservation lock. Remeasure masks and response on the ELF.
    # Timer1 rechecks E after four shared IRQ opportunities. OCR0B
    # owner, phase, increment and overflow code are unchanged. Recompute
    # IRQ work, masks and nested return bounds on this exact image.
    # Consume now retires a post-snapshot reservation in one store.
    # The four entry instructions now reduce the local wait in registers.
    # Unchanged Timer0 ownership. Refresh all linked bounds.
    "HAL.cpp": "40120ed5f45ee19da30b82a9939651b5a8b03dcd",
    "TemperatureAdcDomain.h": "e6c1498c1249c751817b5c994aba365e408165a1",
    # Retire uncalled typed EEPROM wrappers only; byte transport unchanged.
    # Remove the fixed-zero ADC reduction macro; no timer or lease owner change.
    # Q18 removal changes no queued field semantics or ISR owner.
    # The linked address layout changes; remeasure all vector costs.
    # Retire numeric macros without changing timer or owner semantics;
    # actual linked costs are recomputed for the new image.
    # HAL legacy retirement removes unused declarations/macros and replaces
    # the four flag8_t fields with the identical uint8_t type. No motion,
    # IRQ or timer semantics change; recompute all exact linked costs.
    # CU-025 removes only the uncalled micros/flush/free-RAM wrappers.
    # Both Q18 and CU-025 source changes retained; recompute linked costs.
    # CU070: all call sites saved SREG and masked immediately. Only the
    # unused deferred constructor mode is gone. Restore/relock and interrupt
    # owners are unchanged. Force the former in-place SREG save/CLI after
    # the parameter removal. Recompute linked costs for the actual image.
    "HAL.h": "3e5d486ee9f6418d07576287a867d9bcb5ce296b",
    "RMathBounds.h": "5442331a651267ba8019ea8b8bdcc96f5b2f6885",
    "PartFanControl.h": "66582befe2303d8ef883cd3cadfc503f568d8b21",
    "TemperatureReading.h": "648ad1d4c2a5cd3308079fea49b7a892a535bc40",
    # CU069: all 22 predecessor pins match 58707cd7; only the two executor
    # files change at 744fb362. Restoring the constant display-only getter
    # definition/declaration reconstructs both old blobs byte-for-byte.
    # No queued state, store, period, IRQ or epoch owner changes in this delta.
    # Keep every settled-epoch premise and recompute all linked image costs.
    # Task0044: the fixed plateau epoch excludes segment transitions.
    # The remaining-step load now follows the immutable repeat calculation.
    # No store, call or interrupt boundary was moved across the load.
    # Grid/repeat ownership acts at activation and retirement. The
    # foreground-only supply estimate cannot enter Timer0/Timer1.
    # The steady cache path, E writer, OCR0B and grant tests are intact.
    # Re-measure vector costs, no transfer of timing or admission claims.
    # Task0043 versus 5ce2dcd4: activation/finish, direct, blocked and limit
    # hooks remain outside this healthy settled epoch. The positive-base
    # hook only saturates an observation byte; it does not write E debt,
    # lead, cooldown or timers. Charge its actual linked queue-path cost.
    # A new foreground Z correction ends the existing zero-pending-CMP
    # premise; neither source review nor a smaller cost extends that scope.
    # Bind both new callees, not only their executor call sites.
    # Exact cruise reuse changes no boundary or E debt. Keep the
    # full linked bound for slots which require a fresh computation.
    # The attained braking limit falls by drop on every later slot.
    # This cannot be an interior settled plateau. Its latch is reset on
    # every activation and re-arm. The warm reuse test still runs first
    # and does not change any E, compare or pulse publication.
    # Interior reuse moved to the caller after Advance publication.
    # Pure E still uses zero scale and the full two-root/exit test.
    # The cache load must count as queueEnergyPlan in the linked costs.
    # For unbounded caps, the same nondecreasing target is reachable
    # without computing the boundary. All E stores and plateau gates
    # remain unchanged. No linked cycle costs carry over.
    "StepExecutor.cpp": "3ac15ed06ac9407a6cf30bfe0e8ae7365ba08036",
    # The pure E epoch has zero gain. Even with Advance enabled the
    # zero target is exact. Keep charging the full linked lead path.
    "ExtrusionOutput.h": "d2329eff88805d6b25e5b290e6ccd7aa1f2509b9",
    "SenseOffsetControl.h": "c18f8cc445ba51b623c46ef73dc3a420155a5824",
    "SenseOffsetMinimum.h": "31a5fd3b2b6836281340c49b6d6a278ad691a625",
    "CompareDeadline.h": "c4274bac4c853f3ac08bdb6ed691e1388e1f6ec5",
    # OCR0B starts at 159. The warm +64 sequence, clock owner and
    # visible-flag rearm deadline are unchanged. Review wrap carry below.
    "FirmwareMain.cpp": "a6f938b85744a11987896b53dd06797b921bae9e",
    # The settled pure-E epoch starts with an admitted ordinary move. Queue
    # admission identifies homing explicitly. The new direct-slot rise term
    # is exclusive to armDirectStep. Maintenance transfers the stopped Z
    # offset before releasing its owner; neither path executes in this
    # queued-only epoch. The queue geometry and profile are unchanged.
    # CU-051: exact header review, only new guarded Presentation owner
    # parameter and identical-valued DeferredExtrusion enum rename. The
    # settled ordinary queue epoch excludes completion, direct and Stop;
    # the actual PrintJob phase/terminal predicates are also bound below.
    # Recompute every linked cost on the current images.
    # CU070: single-slot foreground wait, private warmup publisher and
    # shared four-entry constant. No slot layout or settled E path change.
    # Task0043 adds minimum-owner friendship and direct-reservation revocation;
    # neither changes the admitted steady queue geometry or its E ownership.
    "Motion.h": "bacfd2ae77f07218fefaf8ff3daadc20752689d6",
    "ManualMotion.h": "abe33a5e66e12e167eb8214beab1da6df9d7b2c7",
    # CU062: appended DiagnosticStorage terminal and common foreground admission.
    # Healthy phase/terminal checks, motion admission and Timer0/Timer1 owners
    # are unchanged. The settled pure-E epoch excludes terminal admission;
    # all exact linked response costs must still be recomputed.
    # CU070: only the private completion parameter (always true) is gone.
    # No member or phase change. The silent Stop route still calls
    # presentObject(false) directly, outside the settled queue epoch.
    # Task0043's new selectionBoundary argument is not the retired constant
    # display argument. Completion remains outside this nonterminal epoch.
    # CU057 at 08ff517a: this is the only changed one of 24 inputs versus
    # accepted Main 2f4d74d1. HeatWait appends one existing-byte terminal
    # reason and accessors; healthy phases, admission and generic terminal
    # guards are unchanged. Any such full abort ends the settled epoch, never
    # resumes its queue. No terminal-cut or post-restart response is covered;
    # preserve all epoch premises and recompute actual linked costs.
    "PrintJob.h": "a932ce540a9db67ccdafffea6ed4e7e32bcbf013",
    "MoveQueue.h": "f6306ccb991e2c7993a47d3c04846b837f060f07",
    "ZMotion.cpp": "9a5fe0680cfb89758306eb27948c9bc99e29a767",
    # Task0043 adds only the read-only applied/target equality query.
    "ZMotion.h": "6d5f0cd98c18780f5736e4b10227b33378f66c3b",
    "PreparedQueuedProfile.h": "b558bce9d7d61f604720df7640426a052fcbbf1b",
    "ExtrusionCompensation.h": "ab03a4ae41cd60c7d7bf64b823209356bd22c484",
    # Pin the shared period dispatcher dependencies and physical clock.
    "ComparePhaseClock.h": "a8f6269d428eebe3012a20e744eabcf1a5d28152",
    "ExactQueuedPeriod.h": "60198c5c5dfe0792520af6942f5db4a1cbb8b4bc",
    "PreparedDirectProfile.h": "ca990a7e9e62358ca9b0cf2b6b0ec3c369f1c3d2",
    "StepExecutor.h": "1f136cb3fe3891f690e42bcd888b54eee56bbca7",
}


def source_identity(images, board):
    prefix = board + "/build/sketch/"
    actual = {}
    for name in PINS:
        # Arduino builder prepends one provenance #line directive.
        # Strip only the verified generated prefix, retaining all source bytes.
        first, data = images.read(prefix + name).split(b"\n", 1)
        assert first.startswith(b'#line 1 "') and first.endswith(('/Repetier/' + name + '"').encode())
        actual[name] = hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest()
    assert actual == PINS, (board, "re-review source epoch", actual)
    # Pin all current symbolic OCR0B references, not just the two
    # writers. As with the existing source pins, a new owner or alias
    # needs review of the timer register access invariant.
    refs = []
    for path in images.namelist():
        if path.startswith(prefix) and path.endswith((".cpp", ".h", ".ino", ".c", ".S")):
            refs.extend((path[len(prefix):], line.strip())
                        for line in images.read(path).decode().splitlines()
                        if re.search(r"\b(OCR0B|PWM_OCR)\b", line))
    assert sorted(refs) == [
        ("FirmwareMain.cpp", "OCR0B = 159; // Keep the first PWM target stable from before the clock starts."),
        ("HAL.cpp", "PWM_OCR += 64;"),
        ("HAL.h", "#define PWM_OCR OCR0B"),
    ], (board, "re-review PWM register ownership", refs)
    return actual


def compatible_horizon(window):
    # COMPB compares have fixed 4096-clock equality phase. Visibility can
    # add one timer tick (64 clocks). Keep the existing count conservative.
    return window // 4096 == (window + 64) // 4096


def checked_pwm_carry(pwm, entry):
    """Prove at most one active OR pending COMPB at physical wrap.

    In the awake, free-running /64 epoch every OCR0B is 31 mod 64.
    Last possible equality is at -2112, last flag visible at -2048.
    A nonnested service selected at or before -2048 must have returned
    strictly before wrap. A later selection consumes the single sticky
    flag. Even an older request selected this late cannot leave a second
    request: if its OCR update was still outstanding, it missed that
    equality. No further flag can appear before wrap. With no active
    service only the one pending bit can carry. This bounds demand even
    without rearm by wrap; it does not authorize a missed rearm.
    """
    assert not pwm["interruptOpenSites"] and not pwm["unresolvedOwnCpuCycles"]
    assert entry == 10 and pwm["ownCpuBodyCycles"] > 0
    upper = entry + pwm["ownCpuBodyCycles"]
    assert upper < PREVIOUS_PWM_FLAG_AGE, ("COMPB selection through return", upper,
                                           PREVIOUS_PWM_FLAG_AGE)
    return upper


def wrap_phase_pwm_count(window):
    """One full carry plus inclusive equalities, ignoring flag delay."""
    assert 0 < window < WRAP
    return 1 + max(0, 1 + (window-FIRST_PWM_EQUALITY)//4096)


def pwm_horizon_bands(wrap_phase):
    """Half-open horizons with constant invocation count, before visibility checks."""
    first = FIRST_PWM_EQUALITY if wrap_phase else 4096
    edges = [1, *range(first, WRAP, 4096), WRAP]
    return enumerate(zip(edges, edges[1:]), 1 if wrap_phase else 3)


def period_range(normal_horizon, tail, response, groups):
    assert groups in (1, 2)
    # Strictly no old TOP repetition, no temporary 61000 wrap, no split
    # at 65280, and no leftover E callback at the next normal group.
    end = max(normal_horizon, tail)
    if groups == 1:
        lower = max(normal_horizon + 129, end + response + 1)
    else:
        # A window shorter than P can intersect at most two separated
        # clusters: the next two releases are at least P apart, and
        # the previous cluster ends strictly before the first release.
        lower = max(normal_horizon + 129, end + 1, response + 1)
    upper = 65279 - normal_horizon
    return [lower, upper] if lower <= upper else None


def intersecting_release_clusters(window, cluster_span, period_min):
    """Inclusive intersection bound, including the group at the left edge."""
    assert window >= 0 and 0 <= cluster_span < period_min
    return 1+(window+cluster_span)//period_min


def pwm_busy_chain_case(q, fg, demand, completed, n1, ne, blocked, full, *, timer1_paths=None):
    """Sufficient rearm cover for one of three exhaustive carry histories.

    Starting with a correctly phased, settled PWM flag, induct on prior
    rearm before the next equality. If the preceding PWM is still running
    at current visibility, look back to that flag; if its predecessor
    also overlapped, look back two flags. Each intervening PWM runs
    nonnested and returns with the next flag already pending. Therefore
    the union is continuously pending or executing PWM, with no free
    foreground interval between. Count all T1/E invocations intersecting
    that entire window; charge previous PWM returns as other returns.
    At most one initial lower/equal carry: older PWM excluded in cases
    zero and one, allowed in case two. If older PWM carries, use the
    consecutive-event cost of all three, not unrelated peaks.
    """
    assert completed in (0, 1, 2)
    assert min(n1, ne, blocked, full) >= 0 and blocked <= full
    phase = q["22"]["eventCostDiagnostic"]["phaseAndRearmDiagnostic"]
    assert phase["compareSpacingCycles"] == 4096
    assert phase["visibleFlagToNextEqualityCycles"] == 4032
    assert phase["rearmMustPrecedeNextEquality"]
    entry = demand["ENTRY"]
    lower = max(q[str(v)]["ownCpuBodyCycles"]+entry for v in (23,25,26,32))
    pwm = demand["pwm_own_upper"]
    carry_and_pwm = lower+pwm(q["22"], completed)
    if completed == 2:
        carry_and_pwm = max(carry_and_pwm, pwm(q["22"], completed+1))
    d = q["17"]["cumulativeAdmission"] if timer1_paths is None else timer1_paths
    shared = joint_open_charge(
        fg["cumulativeForeground"]["maxForegroundClocksByOpenInstructionCount"],
        d["maxOwnClocksByOpenInstructionCount"], n1, ne+completed,
        blocked, full, entry, endpoints=d["endpointPathClocks"])
    window = 4096*completed+4031
    assert shared["available"]
    charges = dict(initialCarryAndPriorPwm=carry_and_pwm,
                   advance=ne*(q["21"]["ownCpuBodyCycles"]+entry),
                   timer1AndForeground=shared["combinedOwnUpperCycles"],
                   resumedInstructions=5*shared["openInstructionsUpper"],
                   targetEntryThroughOcr0bWrite=phase["bodyThroughOcr0bWriteUpperCycles"]+entry)
    upper = sum(charges.values())
    return dict(completedPwm=completed, olderPwmCarryAllowed=completed==2,
                windowCycles=window, timer1Count=n1, timer0aCount=ne,
                charges=charges, upper=upper, jointOpenAllocation=shared,
                conditionalEndpointWithinWindow=upper<=window,
                visibleToWriteUpperCycles=max(0, upper-4096*completed) if upper<=window else None,
                releaseProof=False)


def self_test():
    from itertools import product
    # Inclusive release clusters at every integer phase; boundary equality
    # may overcharge a completed invocation but must never undercount.
    for period in range(1, 9):
        for span in range(period):
            for w in range(17):
                expected = max(sum(t<=phase+w and t+span>=phase
                                   for t in range(-period, 32, period))
                               for phase in range(period))
                assert expected == intersecting_release_clusters(w, span, period)
    # Independent toy release/return timelines. Prior invocations rearm
    # by the next equality, but their tails may extend into subsequent
    # flags. For the selected history the union of pending/running PWM
    # intervals has no gap before the current endpoint. Covers all
    # overlap lengths, including a saturated two-period lookback.
    seen = set()
    for tails in product(range(7), repeat=4):
        releases = [4*i for i in range(4)]
        ends = []
        for i, r in enumerate(releases):
            start = max(r, ends[-1] if ends else r)
            if start >= r+4:
                break  # not a previously rearmed flag
            ends.append(start+1+tails[i])
        if len(ends) != 4:
            continue
        k = 0
        while k<2 and ends[2-k]>releases[3-k]:
            k += 1
        j = 3-k
        seen.add(k)
        assert k==2 or j==0 or ends[j-1]<=releases[j]
        assert all(ends[i]>releases[i+1] for i in range(j,3))
        assert all(any(releases[i]<=tick<ends[i] for i in range(j,4))
                   for tick in range(releases[j], ends[-1]))
    assert seen == {0,1,2}
    assert period_range(20000, 31054, 10000, 1) == [41055, 45279]
    assert period_range(20000, 14800, 10000, 1) == [30001, 45279]
    assert period_range(20000, 14800, 15000, 2) == [20129, 45279]
    assert period_range(25000, 35000, 15000, 1) is None
    assert compatible_horizon(10000) and not compatible_horizon(16383)
    # Reconstruct a complete period directly from the pinned OCR sequence.
    targets = [(159+64*i) % 256 for i in range(4)]
    assert targets == [159, 223, 31, 95]
    equalities = sorted(t*64 for t in targets)
    assert equalities == [1984, 6080, 10176, 14272]
    flags = [t+64 for t in equalities]
    assert WRAP-flags[-1] == PREVIOUS_PWM_FLAG_AGE == 2048
    # Rearming at +1 is late for wrap but still before the next equality.
    assert flags[-1]-WRAP < 0 < 1 < equalities[0]
    assert 1-(flags[-1]-WRAP) < 4032
    pwm = dict(ownCpuBodyCycles=2037, interruptOpenSites=0, unresolvedOwnCpuCycles=0)
    assert checked_pwm_carry(pwm, 10) == 2047
    for change in (dict(ownCpuBodyCycles=2038), dict(ownCpuBodyCycles=2039),
                   dict(interruptOpenSites=1), dict(unresolvedOwnCpuCycles=1)):
        try:
            checked_pwm_carry({**pwm, **change}, 10)
        except AssertionError:
            continue
        raise AssertionError(("unsafe COMPB carry accepted", change))
    for wrap_phase in (False, True):
        previous_end = 1
        for n, (lo, end) in pwm_horizon_bands(wrap_phase):
            assert lo == previous_end < end
            for h in range(lo, end):
                if wrap_phase:
                    assert n == wrap_phase_pwm_count(h) == 1+sum(t <= h for t in equalities)
                    assert 1+sum(t <= h for t in flags) <= n <= 2+h//4096
                else:
                    assert n == 3+h//4096
            previous_end = end
        assert previous_end == WRAP
    # A normalized Q23 accumulator with the regular positive fade
    # bound has at most one extra in two consecutive nominal groups.
    unit, ratio = 1 << 23, 419430
    assert 20*ratio < unit
    for a in (0, 1, ratio-1, ratio):
        for b in (0, 1, ratio-1, ratio):
            for r in (0, 1, unit-a-1, unit-a, unit-a-b-1, unit-a-b, unit-1):
                if 0 <= r < unit:
                    extra1, rem = divmod(r+a, unit)
                    extra2, rem = divmod(rem+b, unit)
                    assert 0 <= rem < unit and extra1+extra2 <= 1
    # Exact prescaler-grid visibility for both retained targets (distance
    # 0 or 1) and the fresh offset 2 with zero remaining cooldown.
    for phase in range(64):
        for distance in (0, 1, 2):
            assert 0 < (distance + 1)*64 - phase <= 192


def board_result(q, e, fg, board, demand):
    assert sorted(q, key=int) == ["17", "21", "22", "23", "25", "26", "32"]
    path = q["17"]["conditionalOwnCpuBudget"]["pathBudget"]
    assert path["closedConditionalPaths"] and q["17"]["selfMask"]["statePairs"] > 0
    assert TAGS <= set(path["landmarks"])
    rows = path["byAssumedMaxGroup"]["1"]["classes"]
    body = max(r["bodyUpperCycles"] for r in rows if set(r["visitedLinkedWork"]) <= TAGS)
    motion = demand["ENTRY"] + body

    def own(vector):
        r = q[str(vector)]
        assert not r["unresolvedOwnCpuCycles"] and not r["interruptOpenSites"]
        return r["ownCpuBodyCycles"] + demand["ENTRY"]

    def known(window):
        assert compatible_horizon(window)
        row = demand["ledger"](q, window, **demand["uart_wire_envelope"](window),
                               lease_expiries=0)
        assert set(row["unknownDemand"]) == {"advance", "motionTimer1", "foreground"}
        return row["knownConditionalUpperCycles"]

    pwm_phase = q["22"]["eventCostDiagnostic"]["phaseAndRearmDiagnostic"]
    assert pwm_phase["compareSpacingCycles"] == 4096
    assert pwm_phase["compareFlagDelayCycles"] == 64
    assert pwm_phase["visibleFlagToNextEqualityCycles"] == 4032
    assert pwm_phase["rearmMustPrecedeNextEquality"]
    pwm_upper = checked_pwm_carry(q["22"], demand["ENTRY"])
    assert fg["unresolvedContexts"] == fg["changedReturnIContexts"] == 0
    assert fg["maskedCalleesAllClosed"] and fg["maxInFlightInstructionCycles"] <= 5
    cumulative = fg["cumulativeForeground"]["maxForegroundClocksByOpenInstructionCount"]
    assert cumulative[0] == fg["largestClosedLocalCycles"] and len(cumulative) >= 15
    d1 = q["17"]["cumulativeAdmission"]["maxOwnClocksByOpenInstructionCount"]
    assert d1[0] == q["17"]["acyclicAdmissionMaskedBodyCycles"]
    assert e["ownInvocationUpperCycles"] == own(21)
    assert e["elapsedArrivalSourceReview"]["reviewed"]
    assert e["flagToRearmOrDisarmUpperCycles"] < e["flagToNextUnchangedEqualityCycles"]
    keep, = (r["retainedTarget"] for r in e["linkedComparePaths"] if "retainedTarget" in r)
    assert keep["oldDistanceTicks"] == [0, 1]
    assert keep["preclearThroughSampleUpperCycles"] <= 2 and keep["readThroughEnableUpperCycles"] <= 9
    assert all(r["readThroughClearUpperCycles"] < 65 for r in e["linkedComparePaths"])
    lower = max(own(v) for v in (23, 25, 26, 32))
    interval = 40 if board == "RF2000v2" else 36
    latency = e["pendingAdmission"]["pendingToSelectionUpperCycles"]
    tail_common = 2*(latency + own(21)) + (interval + 2)*64
    # Original independent proof allowed a whole timer revolution.
    # The sharper alternative starts only in the same settled, aligned,
    # zero-cooldown state. startTimer retains distance 0/1 or installs
    # offset 2; the checked W1C path finishes before a fresh equality.
    tails = {"fullRevolution": 257*64 + tail_common,
             "settledReadyClock": 192 + tail_common}

    normal = None
    for h in range(20000, 30001):
        if not compatible_horizon(h):
            continue
        charges = {**known(h), "foregroundInitialBlackout": fg["continuousForegroundHeaterResponseCycles"],
                   "timer1IncludingLead": motion, "bothAdvanceInvocations": 2*own(21),
                   "additionalInitialReserve": max(120, lower)}
        if sum(charges.values()) < h:
            normal = dict(horizon=h, charges=charges, upper=sum(charges.values()))
            break

    response = {}
    # Once TOV0 is visible, only 17,21,22 can newly win. Count one
    # lower/equal carry and the mandatory foreground instruction after
    # each possible return. Including the lead tag is conservative even
    # when zero gain and an enabled Advance mode coexist.
    for groups in (1, 2):
        for n in range(3, 7):
            lo = max(1, (n-3)*4096)
            hi = min(WRAP-1, (n-2)*4096-65)
            k = 2 + 3*groups + n
            assert k < len(cumulative)
            charges = dict(visibility=64, targetEntry=10, lowerCarry=lower,
                           timer1=groups*motion, advance=2*groups*own(21),
                           pwm=known(lo)["pwm"], foreground=cumulative[k],
                           resumedInstructions=5*k)
            h = max(lo, sum(charges.values()))
            if h <= hi:
                assert compatible_horizon(h) and h//4096+3 == n
                response[groups] = dict(horizon=h, upper=sum(charges.values()),
                                        pwmInvocations=n, foregroundOpenInstructions=k,
                                        charges=charges)
                break
    certificates = []
    if normal:
        for clock, tail in tails.items():
            for groups, row in response.items():
                period = period_range(normal["horizon"], tail, row["horizon"], groups)
                if period:
                    certificates.append(dict(clock=clock, maximumIntersectingGroups=groups,
                                             periodCycles=period,
                                             conditionalMaximumNominalRate=CLOCK/period[0],
                                             wrapToAckUpperCycles=row["upper"]))
    # Reuse the cumulative path budgets also for general conditional
    # count envelopes, WITHOUT assuming that arbitrary G1 profiles satisfy
    # these counts. Search the same visibility-compatible PWM horizons.
    def cumulative_response(n1, ne, blocked, own_upper, *, wrap_phase=False, timer1_paths=None):
        # The default remains arbitrary phase. Only physical wrap may
        # use the separately checked carry and shifted equality grid.
        d = q["17"]["cumulativeAdmission"] if timer1_paths is None else timer1_paths
        for n, (lo, end) in pwm_horizon_bands(wrap_phase):
            shared = joint_open_charge(cumulative,d["maxOwnClocksByOpenInstructionCount"],n1,ne+n,
                                       blocked, own_upper, demand["ENTRY"],
                                       endpoints=d["endpointPathClocks"])
            if not shared["available"]:
                continue
            pwm_cost = demand["pwm_own_upper"](q["22"], n)
            assert pwm_cost is not None
            if not wrap_phase:
                assert pwm_cost == known(lo)["pwm"]
            charges = dict(visibility=64, targetEntry=10, lowerCarry=lower,
                           advance=ne*own(21), pwm=pwm_cost,
                           timer1AndForeground=shared["combinedOwnUpperCycles"],
                           resumedInstructions=5*shared["openInstructionsUpper"])
            h = max(lo, sum(charges.values()))
            # Shifted bands can straddle a visibility exclusion.
            if not compatible_horizon(h):
                h = (h//4096+1)*4096
            if h < end:
                assert compatible_horizon(h)
                assert (wrap_phase_pwm_count(h) if wrap_phase else h//4096+3) == n
                result = dict(horizon=h, upper=sum(charges.values()),
                              pwmInvocations=n, jointOpenAllocation=shared, charges=charges)
                if wrap_phase:
                    result["requiresPrecedingPwmRearmAtWrap"] = False
                return result
        return None

    # Find the smallest strict full-wire normal-vector cover in the
    # original operating epoch. Each term is nondecreasing with h, so
    # no skipped h <= the failed charge can satisfy the strict inequality.
    def minimum_normal_cover(motion_cost, callbacks, cap=30000):
        fixed_normal = (fg["continuousForegroundHeaterResponseCycles"] +
                        motion_cost + callbacks*own(21) + max(120, lower))
        h = 1
        while h <= cap:
            if not compatible_horizon(h):
                h = (h//4096+1)*4096
                continue
            upper = sum(known(h).values()) + fixed_normal
            if upper < h:
                return dict(horizon=h, upper=upper, fixed=fixed_normal)
            h = upper+1
        return None

    minimum_normal = minimum_normal_cover(motion, 2, normal["horizon"]) if normal else None
    if normal:
        assert minimum_normal is not None

    refined_response = {}
    refined_certificates = []
    for groups in (1, 2):
        new = cumulative_response(groups, 2*groups, groups*motion, groups*motion)
        old = response.get(groups)
        candidates = [r for r in (old, new) if r is not None]
        if not candidates or minimum_normal is None:
            continue
        selected = min(candidates, key=lambda r: (r["horizon"],r["upper"]))
        refined_response[groups] = dict(cumulative=new, selected=selected)
        for clock, tail in tails.items():
            period = period_range(minimum_normal["horizon"], tail,
                                  selected["horizon"], groups)
            if period:
                refined_certificates.append(dict(clock=clock,
                    maximumIntersectingGroups=groups, periodCycles=period,
                    conditionalMaximumNominalRate=CLOCK/period[0],
                    wrapToAckUpperCycles=selected["upper"]))

    # Whole linked Timer1 graph, no pure-E path exclusion. Only the
    # one-slot executor contract and independent count bounds remain.
    full, masked = whole_group_work(path, 1, demand["ENTRY"])
    assert full == demand["motion_charge"](q["17"], [dict(count=1,maxGroup=1)])[0]["chargedCycles"]
    assert d1[0]+demand["ENTRY"] <= masked <= full
    # The contiguous maximum D1(0) is deliberately kept distinct from
    # the complete invocation's total masked work. Do not cap the
    # convolution by the former times the invocation count.
    frontier_inputs = dict(fullOwnUpperIncludingEntry=full,
        totalAdmissionBlockedOwnUpperIncludingEntry=masked,
        maximumContiguousAdmissionBlackoutBodyCycles=d1[0],
        maxGroup=1, countsAreIndependentPremises=True, releaseProof=False)
    frontier, phase_frontier = [], []
    for n1 in range(7):
        for ne in range(11):
            candidate = cumulative_response(n1, ne, n1*masked, n1*full)
            phase_candidate = cumulative_response(n1, ne, n1*masked, n1*full,
                                                  wrap_phase=True)
            assert candidate is None or (phase_candidate is not None and
                phase_candidate["upper"] <= candidate["upper"] and
                phase_candidate["horizon"] <= candidate["horizon"])
            frontier.append(dict(timer1Count=n1, timer0aCount=ne,
                conditionalCover=candidate, releaseProof=False))
            phase_frontier.append(dict(timer1Count=n1, timer0aCount=ne,
                conditionalCover=phase_candidate, releaseProof=False))
    # Same induction extended to one steady positive-material XY segment.
    # No nominal Z; no pending correction throughout; ready motors,
    # no geometry/lead/scale change, no transition. A constant nonzero
    # pressure lead is permitted if already attained at epoch entry.
    # Each slot has zero or one positive base step, and at most one
    # normalized ECMP extra. Across two consecutive slots there is at
    # most one extra in total (regular Q23 fade premise).
    mixed = {}
    no_extrusion = {}
    material = {}
    for axis, allowed in (("X", TAGS | {"correctionService"}),
                          ("XY", TAGS | {"correctionService", "queueNominalY"})):
        assert allowed <= set(path["landmarks"])
        selected_rows = [r for r in rows if set(r["visitedLinkedWork"]) <= allowed]
        assert selected_rows
        body_cost = demand["ENTRY"]+max(r["bodyUpperCycles"] for r in selected_rows)
        blocked_cost = demand["ENTRY"]+max(r["admissionBlockedBodyUpperCycles"] for r in selected_rows)
        # No-base-E subset of the same stable queue epoch. Zero lead gain
        # (or disabled Advance), settled zero lead/debt and disabled COMPA
        # make both addSteps and lead-change arming unreachable. ECMP is
        # only added after base E; no separate correction/independent E
        # writer or transition is permitted. Preserve the old TOP proof.
        travel_cover = minimum_normal_cover(body_cost, 0)
        if travel_cover is not None:
            H = travel_cover["horizon"]
            pmin, pmax = max(4096, H+4032), 65279-H
            if pmin<=pmax:
                cases = []
                for k in range(3):
                    count = intersecting_release_clusters(4096*k+4031, H, pmin)
                    cases.append(pwm_busy_chain_case(q,fg,demand,k,count,0,
                                                     count*blocked_cost,count*body_cost))
                if all(c["conditionalEndpointWithinWindow"] for c in cases):
                    count = intersecting_release_clusters(WRAP-1,H,pmin)
                    rr = cumulative_response(count,0,count*blocked_cost,
                                             count*body_cost,wrap_phase=True)
                    no_extrusion[axis] = dict(
                        normalVector=travel_cover, periodCycles=[pmin,pmax],
                        conditionalMaximumNominalRate=CLOCK/pmin,
                        pwmBusyChainCases=cases,
                        pwmVisibleToWriteUpperCycles=max(c["visibleToWriteUpperCycles"] for c in cases),
                        wrapTimer1CountUpper=count, wrapToAckResponse=rr,
                        releaseProof=False)
        axis_rows = {}
        material_rows = {}
        restricted = q["17"]["settledQueueCumulativeAdmission"][axis]
        assert set(restricted["allowedLinkedTags"])==allowed
        assert restricted["requiresCompleteInvocationsWithOnlyAllowedTags"]
        for extra in (0, 1):
            # One normal base pulse plus optional extra, followed by one
            # final cooldown callback. Zero-base slots may have no E work.
            pulses, callbacks = 1+extra, 2+extra
            cover = minimum_normal_cover(body_cost, callbacks)
            tail = 192+callbacks*(latency+own(21))+pulses*(interval+2)*64
            # From the first base store charge the full mask through
            # effective arming; then one ready-clock wait, one response
            # and body per pulse, and each intervening full cooldown.
            store_to_last_pulse = (q["17"]["acyclicAdmissionMaskedBodyCycles"]+demand["ENTRY"]+
                                  192+pulses*(latency+own(21))+extra*(interval+2)*64)
            mixed_certificates = []
            for groups in (1, 2):
                # Intersecting groups are consecutive in this epoch.
                # The single extra is shared; it is not one per group.
                ne = 2*groups+extra
                rr = cumulative_response(groups, ne, groups*blocked_cost, groups*body_cost)
                if rr is None or cover is None:
                    continue
                period = period_range(cover["horizon"], tail, rr["horizon"], groups)
                if period:
                    mixed_certificates.append(dict(maximumIntersectingGroups=groups,
                        timer0aCountUpper=ne, periodCycles=period,
                        conditionalMaximumNominalRate=CLOCK/period[0],
                        wrapToAckUpperCycles=rr["upper"], response=rr,
                        conditionalSignedPressureDebtSteps=[0,pulses],
                        finalDebtBeforeNextNormalRelease=0))
            mode = "regularFade" if extra else "noEcmp"
            # For the same settled epoch as the existing mixed certificate:
            # let A be the sampled primary anchor in each normal vector.
            # All work from this group ends by A+max(H,tail); next normal
            # release >= A+P. Therefore P>=max(H,tail)+4032 excludes two
            # groups from a 4031-clock window. P>=WRAP and settlement
            # before the next release exclude three from any longer
            # response window here, even if the anchors have jitter.
            # Prior TOP and compare split constraints remain unchanged.
            if cover is not None:
                H = cover["horizon"]
                end = max(H,tail)
                pmin,pmax = max(WRAP,H+129,end+4032),65279-H
                if pmin<=pmax:
                    cases = []
                    for k,count in enumerate((1,2,2)):
                        ne = 2*count+extra
                        cases.append(pwm_busy_chain_case(q,fg,demand,k,count,ne,
                            count*blocked_cost,count*body_cost,timer1_paths=restricted))
                    if all(c["conditionalEndpointWithinWindow"] for c in cases):
                        rr = cumulative_response(2,4+extra,2*blocked_cost,2*body_cost,
                            wrap_phase=True,timer1_paths=restricted)
                        material_rows[mode] = dict(
                            periodCycles=[pmin,pmax], normalVector=cover,
                            settledReadyAfterAnchorCycles=tail,
                            conditionalMaximumNominalRate=CLOCK/pmin,
                            pwmBusyChainCases=cases,
                            pwmVisibleToWriteUpperCycles=max(c["visibleToWriteUpperCycles"] for c in cases),
                            wrapTimer1CountUpper=2, wrapTimer0aCountUpper=4+extra,
                            wrapToAckResponse=rr, releaseProof=False)
            axis_rows[mode] = dict(
                maxPulseBatch=pulses, normalVector=cover,
                settledReadyAfterAnchorCycles=tail,
                firstBaseStoreToLastPhysicalPulseUpperCycles=store_to_last_pulse,
                certificates=mixed_certificates, releaseProof=False)
        material[axis] = material_rows
        mixed[axis] = dict(allowedLinkedTags=sorted(allowed),
                           timer1OwnUpperIncludingEntry=body_cost,
                           timer1BlockedUpperIncludingEntry=blocked_cost,
                           modes=axis_rows)
    busy_frontier = [
        pwm_busy_chain_case(q,fg,demand,k,n1,ne,n1*masked,n1*full)
        for k in range(3) for n1 in range(5) for ne in range(11)]
    return dict(physicalEIntervalTicks=interval, normalVector=normal,
                settledMixedPlateau=mixed,
                settledMaterialPwmEpoch=material,
                settledMaterialPwmScope=(
                    "Same stable mixed X/XY source epoch as settledMixedPlateau, including "
                    "constant attained lead, zero pending correction, ready drive and no "
                    "transition; every intersecting T1 invocation is a complete allowed work "
                    "class in that maintained epoch. Regular fade extra shared across two "
                    "consecutive groups; full normal-vector/settled tail and TOP premises "
                    "unchanged. Start with correctly phased first visible PWM flag without "
                    "older PWM carry. Subsequent wrap cover requires prior rearm within "
                    "this epoch and TOV0 initially clear/enabled. No foreground completion, "
                    "general print or UART acceptance proof."),
                conditionalPwmBusyChainCases=busy_frontier,
                pwmBusyChainScope=(
                    "Initially correctly phased visible PWM flag, no older live/pending PWM; "
                    "all three intersecting T1/E count and work envelopes independently valid "
                    "for every corresponding 4031/8127/12223-cycle window, including carry. "
                    "Then induct on successful rearm of preceding comparisons, not current one."),
                settledNoExtrusionEpoch=no_extrusion,
                settledNoExtrusionScope=(
                    "Same stable ready nonterminal X/XY plateau, zero base E geometry "
                    "throughout, zero gain or disabled Advance, settled zero lead, debt "
                    "and cooldown, disabled COMPA, no independent E owner or setting change; "
                    "no pending Z correction, transitions or retries. Existing normal TOP "
                    "and full-wire response premises retained. Begin with normal release "
                    "and correctly phased first PWM flag without older PWM carry. "
                    "Wrap proof starts after a preceding PWM rearm within this epoch "
                    "and with TOV0 clear and enabled. No foreground completion, general "
                    "print admission or hardware acceptance proof."),
                minimumNormalVector=minimum_normal, cumulativeResponse=refined_response,
                refinedSameEpochCertificates=refined_certificates,
                generalConditionalCountFrontierInputs=frontier_inputs,
                generalConditionalCountFrontier=frontier,
                wrapPhaseConditionalCountFrontier=phase_frontier,
                wrapPhasePwmCarry=dict(selectionThroughReturnUpperCycles=pwm_upper,
                    lastPossibleFlagAgeCycles=PREVIOUS_PWM_FLAG_AGE,
                    firstPossibleEqualityCycles=FIRST_PWM_EQUALITY),
                wrapPhasePwmPremises=(
                    "Physical Timer0 wrap in an awake free-running /64 epoch. OCR0B "
                    "starts at 159, sole increment +64, COMPB only from the sticky "
                    "compare flag. Nonnested selection through return strictly below "
                    "2048 clocks. One active or pending carry charged in full, then "
                    "inclusive equalities at 1984 + 4096*k clocks for k >= 0. "
                    "No proof of prior or future PWM rearm; independent 4032-clock "
                    "strict rearm and T1/COMPA arrival checks still required."),
                eInvocationUpper=own(21), pendingSelectionUpper=latency,
                afterAnchorCycles=tails, response=response, certificates=certificates,
                releaseProof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    self_test()
    joint_open_self_test()
    digest = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    def read(name):
        return json.loads((args.evidence/name).read_text())
    a73, irq, advance = (read(p) for p in ("a73-linked.json", "task0032/irq-cpu.json",
                                           "task0032/advance-service.json"))
    demand = runpy.run_path(str(Path(__file__).with_name("finite-window-demand.py")))
    assert a73["archiveSha256"] == irq["sha256"] == advance["sha256"] == digest
    assert not a73["archiveFailures"]
    result = dict(archiveSha256=digest, boards={}, releaseProof=False,
                  mixedScope="Steady positive-material X or XY segment, settled aligned E at each normal release, "
                             "zero pending/cooldown and disabled COMPA, stable attained pressure lead (possibly nonzero), "
                             "unchanged gain/scale/calibration, valid normalized nonnegative ECMP ratio <=419430 Q23, "
                             "at most one base E per slot, no nominal Z and pending correction always zero, "
                             "ready drivers, no clipping/overtravel, no transitions or independent E writer; "
                             "all prior TOP, visibility, nonterminal and timer-owner premises retained. "
                             "No foreground completion or general print admission proof.",
                  scope="Warm ordinary one-slot positive pure-E plateau: settled aligned direction, "
                        "zero pending/lead/cooldown and disabled COMPA at every normal release; "
                        "zero lead gain and no ECMP additions; unchanged calibration, active owner, "
                        "steady cache outside stopping horizon, no terminal/pause/direct transition, "
                        "At entry: normal Timer1 compare, prior TOP at least the certified normal horizon, "
                        "no earlier Timer1/E service active, stepperWait zero, TOV0 clear and TOIE0 enabled. "
                        "Free-running Timer0 /64 and Timer1 CTC /1, no independent timing writer. "
                        "Keep warm eligible extrusion and live nonterminal lease, no extra E or CMP work. "
                        "Valid source/ABI/timer ownership; full RX/TX wire-count envelopes. "
                        "No claim beyond an epoch maintained through each response horizon.")
    with ZipFile(args.archive) as images:
        meta = json.loads(images.read("summary.json"))
        rev = meta["sha"]
        assert rev == a73["merge"] == irq["testedMerge"] == advance["testedMerge"]
        result["testedMerge"] = rev
        for board in BOARDS:
            pins = source_identity(images, board)
            elf = hashlib.sha256(images.read(board + "/build/Repetier.ino.elf")).hexdigest()
            assert elf == meta["targets"][board]["elf_sha256"] == advance["boards"][board]["elfSha256"]
            assert elf == a73["boards"][board]["hashes"]["build/Repetier.ino.elf"]
            row = board_result(irq["boards"][board], advance["boards"][board],
                               a73["boards"][board]["foregroundMask"], board, demand)
            result["boards"][board] = dict(elfSha256=elf, sourceGitBlobs=pins, **row)
            # Keep full evidence in the artifact, print only compact witnesses.
            print(board, json.dumps(row["certificates"], separators=(",", ":")))
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
