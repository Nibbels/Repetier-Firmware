#!/usr/bin/env python3
"""Controls for delayed-refill transfer of the existing nominal/base envelope.

This checks a numerical/source argument; it does not execute the AVR or supply
the still-required timer/foreground/host-admission premises. The complete finite
geometry manifest is input, independent of observed demand or service. Reuse the
existing compressed envelope; do not make a second arrival implementation.
"""
import argparse
from bisect import bisect_left
import hashlib
import json
from pathlib import Path
import random
import sys

sys.dont_write_bytecode = True
CLOCK = 16000000
UNIT = 1 << 23

# Source proof at 46db48fa, reviewed for the scan-owned homing revision in
# docs/z-offset/beta-motion-policy.md. Recheck the proof after any pin changes.
# At 9c2a842d only Printer::setup's fixed XYZ pin guards changed in Printer.cpp.
# All four profiles preprocess identically to 943a7625, including move publication.
# At d259b080 the extra E preview carries pre-rounding pressure intent. The
# manifest still describes committed integer primary/E counts, direction and
# vMax. Acceleration and join changes select rates in [0,vMax]. Driver wake
# can delay activation. Neither path adds nominal Bresenham or ECMP stores.
# Lead publications and compare response are outside this base-arrival lemma.
# Reusing the same quantized junction rates preserves both endpoints and the
# nominal period floor. Queue execution uses the energy recurrence. Computing
# direct/ETA ramp lengths on demand leaves published base demand unchanged.
# Foreground snapshots observe XY coordinates, while the executor checks motor
# limits under its existing lock. The queue retains its publication and retirement
# transitions. The cooler owner initializes GPIO during setup. Idle T1 edits
# recompute the existing travel limits outside the queued publication path.
# The Z-correction drain also services thermal ticks and DMS acquisition. These
# waits can cancel motion on a fault but do not admit queued geometry or publish
# nominal E slots. Standby-current restoration likewise writes driver torque only.
# Guarded ramp lengths now occupy direct planner scratch only after all input
# reads. Queue endpoint energy, slot count, nominal base publications
# and readiness ordering do not read or write this direct-only alternative.
# Removing the four speed scratch fields preserves the two energy-limited integer
# endpoints, their publication order, segment geometry, vMax and slot capacity.
# The direct endpoint uses the same two binary32 operations as the predecessor.
# Queue admission rejects a blocked tool origin before staging any ordinary
# geometry. Homing-specific modes control only that guard and the endstop flag.
# Accepted ordinary moves preserve the same nominal and queued E stores.
# A referenced host queue admission checks homing after its last foreground
# wait. The panel prepares and brakes its independent direct slot. Its rise
# term changes only armDirectStep; it cannot change the queued period,
# nominal base stores, or E geometry of an already admitted manifest. The
# jog reference changes the conversion of a later coordinate request before
# admission. An already committed manifest still fixes all integer endpoints.
# The jerk/guarded energy integration removes the derived jerk increase
# and direct-only safe-speed floor. These can change future admitted
# profiles, not the fixed geometry/vMax envelope of an admitted manifest.
# Direct and scan use prepared limits; the removed GuardedRamp union
# alternative never owned queued data. Queued X/Y/Z/E paths use Normal
# guard, no guarded-axis branch, and retain nominal phase publication.
# Z stepPath's new retry has guardedPeriod=0 for queued moves. The shared
# exact reciprocal (see energy-period-exact.py, all 65536 denominators)
# preserves ceil(32000000/d), including the queued rest-period helper.
# No assumption about ISR execution time or the new physical clock gates.
# Rest-only junction specialization keeps bit-identical endpoint rates:
# the zero-anchor energy cap and quantization plateau are unchanged.
# No change to vMax, admitted geometry, E publication or queue ownership.
# Pin the exact new helper as well as the reviewed caller.
# These source digests do not certify final-image timing.
# Direct-wait cancellation adds only a direct-owner admission predicate,
# outside ordinary queued planner/refill work. No queue publication,
# parser, lookahead or stationary queued arm rule is altered.
# M360 only reports three existing capabilities/limits; its three
# changed lines do not admit or modify geometry, rates, or E publications.
# Prime-only float admission now checks the accepted foreground Skip
# after its free-slot wait; the ordinary G-code queue admission and
# nominal physical E publications are unchanged. Raw Play polling is gone.
# Task0041: Motion.h flags/owners keep identical int values and aliases.
# Motion.cpp uses the same fixed 5000 step/s scan-only request from Constants.h;
# queued geometry, publication, vMax and E stores do not use that constant.
# Printer.cpp deletes only the commented Diameter report. StepExecutor.cpp
# corrects a stale diagnostic-only comment, not an instruction or owner.
# Printer status cleanup: Printer::setup changes only the spelling of the
# private stepper-disabled int mask (still 1); the flag0 store is unchanged.
# M3912's local axis mask replaces only the prime producer's historical
# sentinel staging; admitted integer manifests and their arrival bounds
# are unchanged. Explicit Y99999 is no longer silently omitted (the
# geometry admission and planner limits still apply). No ordinary G1,
# queued executor or E publication change. Recompute linked costs.
# These changes preserve only the arrival lemma.
# Header-guard-only migration: unchanged source bodies; use fresh linked costs.
# Motion.cpp now asserts the same required pin assignments at compile time.
# The rest of the file is byte-identical to the reviewed arrival source.
# Numeric helper migration preserves the defined arithmetic and adds the actual helper dependency.
# Printer::setup uses identical fixed heater/fan GPIO values with canonical names.
# Driver boot entry rename changes only setup; no arrival/queue semantics.
# flag8_t is exactly uint8_t; no queue-field or arrival semantics change.
# CU-023 removes only the unused clock read at PrintJob stop admission.
# Retain the reviewed beginStop() change and exact typed GPIO setup substitutions.
# Typed GPIO: identical board mapping and unchanged queue/arrival rules;
# recompute linked costs for the actual template-generated code.
# Retire the unused Q18 field with identical admitted integer domain;
# recompute linked timing for the changed slot layout.
# CU-015: Printer::setOrigin only removes redundant void* casts at its
# existing error-dialog call; no geometry, rate, queue or E-store change.
# Retain the Q18 source pins and recompute linked costs for the candidate.
# CU-006 removes only the unused stored menu-pause byte in Printer.cpp.
# Pause menu visibility is derived from the entered phase; no geometry,
# queued publication, nominal E stores or arrival envelope change.
# Retiring the display-only mode removes one static byte definition in Printer.cpp;
# no queued geometry, publication, period or stop behavior changes in this delta.
# Format-10 admission adds a rejection before prepareQueueMove and a profile
# gate at CMP enable. Accepted queue manifests, vMax, Bresenham, E publication
# and executor periods are unchanged. Recheck linked costs.
# Full Printer.cpp source delta reviewed against 189523e1, fb1a911a and
# 1e5faddf: exact independent stop/boot and format-10 admission hunks retained.
# Original candidate source-pin evidence: #2197 artifact 16023838185;
# reconstruct Git source by stripping Arduino's first #line. No predicate relaxed.
# FastIO setup hunks and format-10 admission hunks combined exactly; fresh linked costs required.
# Combined exact source pin: preserve both reviewed deltas; rerun linked costs.
# CU-051 A preserves the admitted stop-tail geometry and E stores while
# revoking grants/targets immediately after the Stop admission lock.
# CU-051 B removes only the exclusive typed modal output adapter in Printer.cpp,
# renames the identical async direct E mode, and adds a guarded foreground
# Y/Z presentation admission/return in Motion.cpp/.h. No queued planner,
# nominal slot period, vMax, Bresenham, ordinary G1 publication or E geometry
# change in these reviewed deltas. Mesh format-10 rejection is retained.
# All 13 source blobs compared; exactly these three pins changed. This transfers
# only the arrival lemma on accepted manifests; fresh linked proof mandatory.
# CU011: decoded host origin was always false; host publication now uses
# ordinaryHost=true and job admission on Published. The coordinate/rate
# transaction and queue inputs are retained; typed internal moves remain separate.
# These source pins bind the combined CU011/053/052 preview, not linked CPU costs.
# CU053: only two of 13 checked source pins change on the B+053 preview.
# Printer.cpp changes timeout initialization and admitted relative-motion activity.
# Motion.cpp moves activity to actual displacement/direct publication outside the
# publish lock; admission/phase assignments and nominal queued profile/geometry
# unchanged. No added nominal E store or changed physical period in these hunks.
# This transfers only the conservative accepted-manifest arrival lemma;
# actual source replay and fresh linked IRQ/service costs remain mandatory.
# CU052: the unused planSteps method is removed; only the header pin changes.
# Retain the CU053 exact motion/publication pins and independent refill oracles.
# CU062: reviewed the only changed input (Printer.cpp). The transport stop
# delegates to the common outer foreground terminal owner, with a second
# diagnostic-storage admission reason; both cut/discard the same old epoch.
# All 12 other pinned sources are byte-identical. No accepted-manifest arrival
# or E publication/period change; actual linked costs must be requalified.
# CU056: only the M360 MaxTemp expression changes from absolute cutoff to
# allowed target. Reversing that exact expression restores the prior Printer
# byte hash; it does not change admitted geometry or E publication.
# CU069: StepExecutor.cpp/.h remove only the display-only
# stepsPerInterrupt(){return 1;} getter and its declaration, preserving actual
# queued geometry/publication and nominal periods.
# Combined CU056/CU069: retain these three current file pins; the other ten
# pins are unchanged. This transfers only the arrival lemma, not timing;
# fresh qualification of the actual integrated linked images is mandatory.

# CU067: relative to integrated Main e7430ae7, Printer.cpp adds only two
# boot-eye service calls in setup. All 12 other pins and queued runtime
# paths are unchanged. Preserve CU056's M360 target and CU069's executor
# pins; transfer only the accepted-manifest arrival lemma, never linked costs.
# Zero-step distance: the sole Motion.cpp expression selects +0 only after
# the unchanged positive finite scale guard. For a fixed preflight state,
# quantization, distances, E carry/commits and publication are unchanged.
# The other twelve pins remain exact. This retains only the accepted-manifest
# arrival lemma: shorter foreground work may change the later queue-count
# snapshot and pacing phase. Requalify all actual linked costs and profiles.
# Task0043: minimum provenance writes only the disjoint join bit32; activation
# and base-slot hooks write learning state only. No admitted geometry/vMax,
# Bresenham/ECMP base store or queue publication/retirement ordering changes.
# Bind both new callees as well as the four changed callers. This transfers
# the same fixed-manifest numerical lemma, not ISR, mask or foreground costs.
# CU070: reservation, planner occupancy and publication still use four
# warmup entries. Only the foreground can enqueue or postpone relaxation,
# with no pump between reservation and commit. All waiters required one
# slot. No linked timing, queue phase or profile transfers with this lemma.
# Composition ace21d8 + 5ce2dcd4: the Task0043 provenance hook cannot
# pump foreground, publish queue occupancy or postpone relaxation, so the
# reserved four-entry warmup remains due. Preserve both callee pins and the
# exact combined callers; requalify linked costs on the merged image.
# Task0044 pair slice: the immutable prepared geometry/ceiling, Bresenham and
# nominal E stores are unchanged. Snapshot/second admission can discard a
# join and let Timer1 retire earlier, but cannot skip an accepted nominal
# slot or raise an endpoint above vMax. Only this conservative manifest
# arrival envelope transfers; endpoint profiles, queue phase, both actual
# admission reads and all linked timing require fresh qualification.
# Task0044 counts both logical segments of every repeat. storeRepeat
# requires equal integer geometry and vMax; finishQueuedSegment starts
# a fresh phase via initializeQueuedPath only after the last primary step.
# Each grid exit is capped by both vMax values. The physical queue count
# therefore cannot substitute for the complete logical manifest below.
# Include the storage and suffix producer. Recheck actual owner, anchor,
# elapsed time, E service and lead separately on each linked candidate.
# Rounded E0/E1 now permits some extra grid exits within the same
# ceilings. Earlier motor wake can defer admission but cannot emit E.
# Base steps still use each segment's original mask and integer delta.
# Clipping shallow falling grid/repeat peaks within the old horizon
# preserves each step count and vMax. This transfers only the arrival
# ceiling, not the distribution of periods or the executor cost.
# Host Advance uses the unrounded axis increment only for positive
# fractional E on straight XY. Only the Q16 gain changes, never the
# nominal E request/steps, physical segments or vMax. Recheck lead,
# activated joins, physical E service and all linked costs separately.
# Shared nonnegative jump tests and successor credits preserve accepted
# steps and per-slot ceilings. Re-measure every linked cost separately.
# The unchanged binary32 scale now precedes the interval branch.
# primarySteps is positive and unchanged. Recheck all linked timing.
# Mixed XY supply changes realized vMax and the subsequent queue history.
# The same arrival inequality applies per newly admitted immutable vMax.
# The command/axis ceilings, signed base ledger and slot ownership remain.
# Recompute the manifest and measure service and lead on the joint image.
# CU057 at 08ff517a: against accepted Main 2f4d74d1, only Printer.cpp
# changes among these 15 inputs. The typed foreground selector adds HeatWait
# to the existing terminal cut; normal Stop, admitted geometry/vMax, nominal
# E stores and queue publication are unchanged. The new reason discards the
# entire remaining epoch and cannot resume it, so the existing terminal-prefix
# control applies. No cut latency, masked cost or post-restart manifest transfers;
# qualify the actual linked image separately.
# Task0044 XY calibration, 70077580 vs 77348b4e. Only Printer.cpp
# changes among the 16 inputs. Expanding the equal X and Y factory
# macros and their common replacement gives identical initializers.
# XY calibration is published as a pair outside active motion. Use the
# actual integer geometry and vMax admitted at the new scale. Queue
# ownership, nominal E stores and terminal-prefix semantics are unchanged.
# No arrival schedule, lead, E service or linked timing transfers.
# CU062: terminal veto before publication, no new arrival or change to
# admitted geometry, E accounting or repeat credit. Recheck linked cost.
# Squaring the target once and returning min(before + drop, target)
# when before <= target <= exit preserves the nominal energy bound.
# Settled CMP still has no retry. A later short TOP cannot advance a
# nominal slot. No change to ownership, E stores or terminal credit.
# Linked timing, actual starts and service margins require a fresh run.
# The division guard, projected rate and E slope tests prove the same
# interval and endpoints for identical inputs. The producer still owns
# the draft and only commits after validation. The nominal E manifest
# and terminal-prefix rule transfer, actual queue depth and timing do not.
# Task0032: only retries of an exhausted queued slot change. No change
# to manifest, vMax, slot or E demand. This envelope does not bound the
# physical service or retirement time.
PINS = {
    # The analytic queue estimate moved into the host replay. Slot data,
    # repeat admission and lookahead are unchanged.
    'Repetier/MoveQueue.cpp': '326e0e693f30a2067e45eb2c3ea0b6d23fb4a4e4e095a0b2ff8ad3190241c3f2',
    'Repetier/RMathBounds.h': '39e78022052af5f59409efe1482ab0a6f1e881b775c134cfdc38a08444cceb2e',
    # M360 reports the unchanged 127-byte host credit independently of RX capacity.
    # G1, 0349348b vs e85202a6. Reuse an unclipped, checked translation
    # only at +0 offset. Positive F on the active command is independent of
    # modal feed and reused only for an unchanged multiplier after waiting.
    # Neither edit publishes a slot or changes base stores or retirement.
    # Use the actual newly committed geometry and vMax for the whole epoch.
    # No refill schedule, lead, E service or linked timing transfers.
    # 8eff05ff sets inactive XYZ levels in setup before serial and motion.
    # No queue entries exist there. Runtime disable, admitted endpoints,
    # nominal E publication and retirement are unchanged. Recheck timing.
    'Repetier/Printer.cpp': '29cca09589e753645434278ea0eec22e30ab2ab3528742bc5fc566c415fae480',
    'Repetier/ZMotion.cpp': 'dcd051e0d0adc9ae56f9e9690652aedac08eb6117b86252f2c0c1c5b80e4b3b4',
    'Repetier/Motion.h': 'd487ec07e984306e8fead30486e4a54c1702e4ba82cef26d715af7b2f18b3c00',
    'Repetier/ExtrusionPlanner.h': '4cb9b88a8aa3c04b7fae08094dd271902fdb40ab468fbd7ed17a01d631c534cd',
    # The confirmed layer saves two Z heights for the last overlap.
    # This can change which positive XY steps receive ECMP, within the
    # existing per-step bound. Geometry, vMax and base stores are unchanged.
    'Repetier/Motion.cpp': 'e2f9eee89b2fb0f4fc0badfe2cdfe9d74a680f5d53d034229c64c2779ac4cb96',
    # The exact one-step projection can change lead, not the rounded
    # base E or publication order. No timing or lead transfer here.
    # A short XY window can span a drain. Its local ceiling accounts
    # for the current number of steps before applying the queue reserve.
    # The reordered low-fill expression can change the rounded interval.
    # The deep rise limit changes future supply estimates only. Both
    # low-fill and supply ceilings still precede publication. Use the
    # actual manifest vMax and geometry. No supply, service or timing reuse.
    'Repetier/MotionPlanner.cpp': 'f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf',
    # Shared rest-cap search, same adjacent endpoints and projections.
    # No assumption of identical foreground timing.
    'Repetier/MotionNumericDomain.h': '340eaeb706825da4275c78063973696fdb613cce0c5bb9d477d716f210ede14f',
    'Repetier/MoveQueue.h': '702a04fb329996669a4a19ca6632f64d2801f6771e5edde75d9485a2ba3eff70',
    # c9d31851 reads stepsRemaining after computing the immutable repeat
    # credit. No step, store or admission intervenes. The same 32-bit
    # length, vMax and E ledger bound this manifest. Remeasure linked costs.
    # Fractional pressure release changes only the lead and its signed
    # debt together. Bresenham, nominal E and the immutable ceilings are
    # unchanged. Its variation and linked service need their own bounds.
    # 68fde8cc: for unchanged scale, equal positive roots and no brake,
    # before == target <= exit makes queuedNextBoundary return target
    # even on the last slot. The previous ceil period is exact and still
    # >= ceil(CLOCK/vMax). Activation/re-arm invalidate the scale. This
    # preserves the nominal E bound only, not the cost or arrival phase.
    # The nondecreasing shortcut moved unchanged. On the ordinary braking
    # cap the next reachable energy is uniquely before - drop, including
    # on a new brake request. Neither flattened horizon takes the shortcut.
    # See task0032-ramp.inc. Rate, root, period and nominal E rules remain.
    # Reuse of the same armed period now precedes the call into the
    # energy calculation. Nominal base counts and E admission are unchanged.
    # A positive horizon <= remaining AFTER the slot leaves the cap unbounded.
    # 28e18589 preserves Bresenham, the base store and the period anchor.
    # An excluded slot (reverse or no XY) is exactly a zero ratio in the
    # signed model below. On positive XY the Q23 sum is in [0,2*UNIT),
    # and its single subtraction precedes the optional extra store under
    # the same lock. Both stores still precede the anchor. Keep the wider
    # signed input domain and both split-store allowances in base_upper.
    # No linked duration, pulse time or pressure debt transfers.
    'Repetier/StepExecutor.cpp': '14afefda89d8d8bebd5d199831a4582f22d73e20045d8e344451435f210408de',
    'Repetier/SenseOffsetMinimum.h': 'f35808b81e05e6c7a18a4b6bded992440102169fc020fc140c6c362f12da1047',
    'Repetier/SenseOffsetControl.h': 'b5632538f18744825d4bef1b8ce4438afe0274e664a790932c1aaaec06fba3a4',
    'Repetier/StepExecutor.h': '9371beb996302375ece1d0eb7057d823d459ebe98e56b5f62c097c36b4830c49',
    'Repetier/PreparedQueuedProfile.h': '58799f60a4c5dda12936f6c420aee788101e555b8853db916576435730730b62',
    'Repetier/ExtrusionCompensation.h': 'e4532dffbd2ffce74b481ca51168d4bbf7992992ed5caac1c9c7e1b07cef3ecd',
}


def ceildiv(n, d):
    return (n + d - 1) // d


def controls(root):
    sys.path.insert(0, str(root / 'tools/task0032'))
    from advance_arrival import NominalChainEnvelope
    from printline_layout import QUEUE_CAPACITY

    digests = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
               for name in PINS}
    assert digests == PINS, 'review changed source before transferring the lemma'
    rng = random.Random(3213004)
    chain_count = window_count = terminal_windows = 0
    # One full finite manifest is generated before any publication delay,
    # profile pair, nominal store or physical-service schedule is generated.
    # It may exceed queue capacity: future records are not simultaneously
    # resident. The test claims no firmware enqueue/retire execution.
    # Keep every existing seeded control, then test one more than one or
    # two complete rings for all four correction ratios.
    counts = (1, 2, 4, 25, 49)*32 + (QUEUE_CAPACITY+1,)*4 + (2*QUEUE_CAPACITY+1,)*4
    for case, count in enumerate(counts):
        manifest = []
        for _ in range(count):
            n = rng.randint(1, 24)
            e = rng.choice((0, 1, n, rng.randint(0, n)))
            sign = rng.choice((-1, 1))
            vmax = rng.choice((1, 19, 20, 384, 5000, 31250))
            manifest.append((n, e, sign, vmax))
        lower = [(n, e, sign, ceildiv(CLOCK, vmax))
                 for n, e, sign, vmax in manifest]
        envelope = NominalChainEnvelope(lower)
        ratio = (0, 1, 419430, UNIT)[case % 4]
        remainder = rng.randrange(UNIT)
        first_stores, additions, completed_anchors = [], [], []
        now = 0
        for n, e, sign, vmax in manifest:
            # Arbitrary nonnegative publication/starvation/activation delay.
            now += rng.choice((0, 1, 3000, 100000, 16000000))
            error = 0
            for _ in range(n):
                # A conservative superset of every admissible energy profile:
                # roots need only stay inside immutable [0,vMax]. Neither
                # actual profile reachability nor joint service is asserted.
                left, right = rng.randrange(vmax+1), rng.randrange(vmax+1)
                period = (ceildiv(2*CLOCK, left+right) if left+right
                          else 2*ceildiv(CLOCK, vmax))
                assert period >= ceildiv(CLOCK, vmax)
                now += period + rng.randrange(10001)
                error -= e
                if error < 0:
                    error += n
                    first_stores.append(now)
                    additions.append((now, sign))
                    remainder += sign*rng.randrange(ratio+1)
                    if not 0 <= remainder < UNIT:
                        additions.append((now+1, sign))
                        remainder -= sign*UNIT
                    assert 0 <= remainder < UNIT
                # Base/extra stores precede the anchor. Arbitrary suffix/IRQ
                # delays only postpone the following anchored slot.
                now += 4 + rng.randrange(1001)
                completed_anchors.append(now)
            assert 0 <= error < n or e == 0

        assert len(first_stores) == sum(row[1] for row in manifest)
        add_times = [t for t, _ in additions]
        prefix = [0]
        for _, sign in additions:
            prefix.append(prefix[-1]+sign)
        choices = first_stores + add_times + [0, now]
        # A terminal abort ends the whole manifest epoch. Keeping only an
        # executed prefix cannot create a faster pair of surviving arrivals.
        # Restarting after discarded rows needs a NEW manifest; it is not
        # represented by this prefix control.
        terminal_end = rng.choice(completed_anchors)
        terminal_nominal_end = bisect_left(first_stores, terminal_end)
        terminal_addition_end = bisect_left(add_times, terminal_end)
        for _ in range(128):
            start = max(0, rng.choice(choices) + rng.choice((-1, 0, 1)))
            window = rng.choice((1, 2, 64, 640, 4096, 16384, 160000,
                                 max(1, now-start), rng.randint(1, max(1, now))))
            end = start+window
            bound = envelope.base_upper(window, ratio)
            nominal = bisect_left(first_stores, end)-bisect_left(first_stores, start)
            a, b = bisect_left(add_times, start), bisect_left(add_times, end)
            assert nominal <= bound['nominalFirstStoresUpper']
            assert b-a <= bound['absoluteBaseAdditionsUpper']
            assert abs(prefix[b]-prefix[a]) <= bound['absoluteNetBaseUpper']
            window_count += 1
            terminal_nominal = max(0, min(bisect_left(first_stores,end), terminal_nominal_end)
                                      - min(bisect_left(first_stores,start), terminal_nominal_end))
            ta,tb = min(a,terminal_addition_end),min(b,terminal_addition_end)
            assert terminal_nominal <= bound['nominalFirstStoresUpper']
            assert tb-ta <= bound['absoluteBaseAdditionsUpper']
            assert abs(prefix[tb]-prefix[ta]) <= bound['absoluteNetBaseUpper']
            terminal_windows += 1
        chain_count += 1

    # Changed immutable ingress is not covered by the original manifest.
    # Two events at t=0,512 violate the 1000-step/s input in [0,513).
    original = NominalChainEnvelope([(2, 2, 1, CLOCK//1000)])
    assert original.count_upper(513) == 1
    assert 2 > original.count_upper(513)
    # Removing a declared E-free segment also invalidates the lower time.
    original = NominalChainEnvelope([(1, 1, 1, 512), (20, 0, 1, 512),
                                    (1, 1, 1, 512)])
    assert original.count_upper(513) == 1
    # Likewise, prematurely retiring the trailing nine non-E slots of a
    # (10,1) segment and proceeding to the next segment violates the old
    # manifest. A whole-epoch terminal prefix remains valid; skip-and-resume
    # is intentionally rejected rather than called a harmless delay.
    original = NominalChainEnvelope([(10,1,1,512),(1,1,1,512)])
    assert original.count_upper(513) == 1
    assert 2 > original.count_upper(513)
    return dict(manifestControls=chain_count, subwindowControls=window_count,
                terminalPrefixWindowControls=terminal_windows,
                counterexampleControls=3, sourceSha256=digests,
                completeSegmentExecutionRequired=True,
                terminalPrefixEndsManifestEpoch=True,
                skipAndResumeOrReusedEntryCovered=False,
                numericalDelayedRefillTransfer=True,
                actualAvrExecution=False, hostEAdmissionProven=False,
                foregroundServiceLowerBoundProven=False,
                timerEarlyCompareAndTemporaryTopWrapProven=False,
                leadAndWorkClassTransfer=False, releaseProof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(json.dumps(controls(args.root.resolve()), indent=2))


if __name__ == '__main__':
    main()
