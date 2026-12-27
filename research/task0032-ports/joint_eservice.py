"""Conditional E service for the RF2000-X44 three-opening 98 mm/s request.

Run after joint_motion.py bounds and joint_three.py, from outside both trees:
    python3 "$R/joint_eservice.py" "$THREE" "$AUTO" bounds.json logs [CASE ...]
Default: all 16 cases. Prints JSON. Arbitrary concatenation of the specified
integer segment families under the stated assumptions, not a speed guarantee.
"""
import argparse
from ast import literal_eval
import contextlib
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch

from joint_motion import BOARD, CANDIDATE, Capture, joint_auto
from joint_ledger import ALL_TRACES, read
from joint_packet_log import IMAGE

# Only use the neutral slot recurrence and an independent window check
# from the older diagnostic. Do not reuse its RESPONSE table.
debt = runpy.run_path(str(Path(joint_auto.__file__).resolve().parents[2] /
                          'tools/task0032-single-debt.py'))


def linked(c, b):
    import advance_service as service
    sys.path.insert(0, str(c.source / 'tools/avr-motion-diagnostics'))
    import solo_drain as s
    import cold_boot
    img = cold_boot.linked.Image(c.archive, BOARD)
    assert hashlib.sha256(img.flash).hexdigest() == IMAGE
    joint_auto.check_gates(img, c.irq['17']['pendingAdvanceGate'])
    source = service.review_elapsed_arrival_source(c, BOARD + '/build/sketch/')
    assert b['source'] == json.loads(json.dumps(source))
    paths, lower = service.linked_compare_paths(c.read(BOARD+'/disassembly.txt').decode(), b['switchRanges'])
    assert json.loads(json.dumps(paths)) == b['linkedComparePaths'] and lower == b['minimumOwnBodyCycles'] == 97
    assert max(r['readThroughClearUpperCycles'] for r in paths) == 47 < service.PRESCALE == 64
    kept, = [r['retainedTarget'] for r in paths if 'retainedTarget' in r]
    assert kept['oldDistanceTicks'] == [0, 1]
    enable = kept['readThroughEnableUpperCycles']
    assert enable == 9
    fore = b['foregroundMask']
    irq = {**c.irq, '22': b['pwm']}
    own = irq['21']['ownCpuBodyCycles'] + service.ENTRY
    assert own == b['ownInvocationUpperCycles'] == 262 and irq['22']['ownCpuBodyCycles'] == 1557
    response = {}
    for key, extra, upper in [('primary', {}, 3960), ('pricedEeprom', fore['eepromAdmission'], 3963)]:
        admission = service.pending_admission_upper(irq, {**fore, **extra})
        assert json.loads(json.dumps(admission)) == b['response'][key]['admission']
        assert admission['pendingToSelectionUpperCycles'] == upper
        assert upper + own + enable == b['response'][key]['flagToRearmOrDisarmUpperCycles']
        response[key] = dict(selection=upper, enabledToComplete=upper+own,
                             withRetainedEnable=upper+own+enable)
    # From a pending update to the masked arm use the WHOLE Timer1
    # blackout, including the call. A drain starts at callee entry.
    arm = irq['17']['acyclicAdmissionMaskedBodyCycles']
    assert arm == 1378 and not irq['17']['unresolvedAdmissionMaskedCycles']
    costs = []
    for name in ('startTimer', 'setLeadSteps', 'drain'):
        cost, = [row['fullyMaskedAcyclicCalleeCycles'] for row in fore['rows']
                 if row['function'].startswith('ExtrusionOutput::' + name + '(')]
        costs.append(cost)
    assert costs == [120, 151, 323]

    # Reuse the Z wait and COMPA probes, observing the relocated startTimer.
    # No other legacy drain caller addresses are used by these probes.
    class Local(s.Cpu):
        def boundary(self, pc):
            assert pc != 0x38e14
            if pc == 0x181d6:
                self.starts.append(self.cy)
            return super().boundary(pc)

    assert '000181d6 000000cc T ExtrusionOutput::startTimer(' in c.read(BOARD+'/symbols.txt').decode()
    with patch.object(s, 'Cpu', Local), patch.dict(s.SITES, {s.WAIT: 0x24b0c}, clear=True), \
            contextlib.redirect_stdout(sys.stderr):
        wait, _ = s.waiting(img)
        s.crossings(img)
        vector = s.vector(img)
    assert vector == {'step': (236, 189), 'chunk': (161, 115), 'direction': (188, 141),
                      'held': (170, 0), 'off': (147, 0)}
    # Already held, wrong direction, no lead, masked, no cooldown. From
    # the CLI in the tested WAIT fragment. Charge its preceding IN too
    # but make no claim about time to reach that CLI from the queue.
    # In its startTimer path a fresh target is two ticks away or the
    # retained one is closer. DIR to counter sample <=141 after selection.
    select = response['pricedEeprom']['selection']
    singleton = {}
    for state in ('settled', 'limited'):
        first = wait[state, 0, False] + 3*64 + select + vector['direction'][1] + 42*64 + select
        singleton[state] = dict(toRise=first+117, throughVector=first+233)
    return dict(response=response, own=own, retainedEnable=enable, arm=arm, drain=costs[-1],
                heldFromWait=singleton, conditionalOn=admission['premises'])


def envelope(lines, block, multiplicity):
    """10*block*arrivals <= burst + 9*elapsed for every contiguous window.

    A booking may occur anywhere after the previous X rise through the
    current one. Charge no boundary gap. In one line, i through j consume
    at least max(0,j-i-1) inner gaps. Across lines charge a suffix and a
    prefix. Any number of entire middle lines can only reduce the excess.
    Charge a whole pair even if the window cuts a base/ECMP pair.
    """
    cost = 10*block*multiplicity
    inside = suffix = prefix = 0
    for n, e, minimum in lines:
        assert 0 < e <= n and minimum > 0
        if cost*e > 9*(n-1)*minimum:
            return None
        # First slot i=0. Prefix of length k books ceil(k*e/n).
        slots = [j*n//e for j in range(e)]
        assert slots == [i for i, (booked, _) in enumerate(debt['slots'](n, e, minimum)) if booked]
        for a, i in enumerate(slots):
            suffix = max(suffix, cost*(e-a)-9*(n-1-i)*minimum)
            prefix = max(prefix, cost*(a+1)-9*max(0, i-1)*minimum)
            for b in range(a, e):
                inside = max(inside, cost*(b-a+1)-9*max(0, slots[b]-i-1)*minimum)
    bound = max(inside, suffix+prefix)
    # Independent linear scan of every line with the maximal incoming
    # suffix. Its outgoing suffix must stay within the same bound.
    peak = 0
    for line in lines:
        total, outgoing, value = debt['excess']((line,), cost, 9, suffix)
        assert total <= 0 and outgoing <= suffix
        peak = max(peak, value)
    assert peak == bound
    return bound


def price(timing, period, multiplicity, cap):
    # Fixed Advance, I=36, initially settled, no inhibits/faults/resets,
    # no external rearming. Every q booking is positive. Lead in [0,cap].
    # Charge the larger full response on every invocation, even after
    # direction alignment or a pulse when the extra 9 cannot be needed.
    r = timing['response']['pricedEeprom']['withRetainedEnable']
    block = 38*64 + r
    direction = 42*64 + r
    # While sign is fixed and abs(p)>=2, a masked start cannot refuse.
    # Retained target may cost a service without consuming old cooldown.
    # Charge a full old wait (at most 40 ticks), at most one new DIR,
    # then the step. The extra clock conservatively separates endpoints.
    initial = 2*64 + r + 2*direction + 1
    latency = timing['arm'] + initial
    lines = [(1402, 4, 1072)] + [(n,e,period) for n in (30,31) for e in (3,4)]
    burst = envelope(lines, block, multiplicity)
    assert burst is not None
    # The densest (30,4) repeat must fail this particular envelope one
    # clock below its integer threshold. No assertion of physical failure.
    threshold = (10*block*multiplicity*4+9*29-1)//(9*29)
    assert envelope([(30,4,threshold-1)], block, multiplicity) is None
    assert envelope([(30,4,threshold)], block, multiplicity) is not None
    # q = p-lead, and a pulse moves q one step toward -lead. Thus q>=-cap
    # under nonnegative bookings. At entry to a positive p>=2 epoch the
    # previous p<=1, hence previous q<=1. For t clocks in that epoch,
    #   10B(q-1) <= burst + 9t - 10 max(0,t-latency).
    # The RHS peaks at latency. While p>=2 we also have q>=2-cap.
    # For p<=-2 a reverse pulse only increases q, with at most cap-2
    # possible before exit. No singleton age bound follows from this.
    qmax = 1 + (burst+9*latency)//(10*block)
    epoch = 10*block*(cap-1)+burst+10*latency+1
    assert 2 <= cap <= 16383 and epoch > latency+(cap-2)*block
    assert qmax <= 16382 and qmax+cap <= 32767
    # In a window without forward pulses q increases by at least the
    # number of base bookings. After cap+2 such bookings it must be >=2
    # until a forward pulse. On the short lines each spacing including
    # the last booking through the next line's first is <=11 X rises.
    # Skip a potentially already booked first rise. Within latency from
    # the forcing booking, count one immediate X plus one free boundary.
    # Less than a full line fits, hence a second boundary cannot occur.
    spacing = 0
    for n,e,t in lines[1:]:
        booked = [i for i, (v, _) in enumerate(debt['slots'](n,e,t)) if v]
        assert booked[0] == 0
        spacing = max(spacing, max(b-a for a,b in zip(booked, booked[1:]+[n])))
    extra = 2 + latency//period
    assert spacing == 11 and extra+1 <= min(n for n,_,_ in lines[1:])
    without_forward = 1 + (cap+2)*spacing + extra
    # Only from entry to a final drain. Replaces p with q and permits
    # even the last reverse step. No new bookings, no drain cancellation.
    drain = timing['drain'] + initial + (max(cap, qmax)-1)*block
    return dict(minimum=period, multiplicity=multiplicity, leadCap=cap, threshold=threshold,
                block=block, burst=burst, firstIfEligible=latency, q=[-cap,qmax],
                pending=[-cap,qmax+cap], denseEpochExclusive=epoch,
                bookingsUntilForced=cap+2, maxShortXRisesWithoutForward=without_forward,
                drainThroughLastPulse=drain)


def check(name, path, bound, **ledger_args):
    row = read(name, path, **ledger_args)
    lines = path.read_text().splitlines()

    def section(tag, decode=json.loads):
        value, = (decode(l[len(tag)+1:]) for l in lines if l.startswith(tag+' '))
        return value

    seg = section('JUNCTION')['segments']
    assert len(seg) == 256 and seg[0][:2] == [1402,4] and seg[0][3] >= 1072
    assert all(n in (30,31) and e in (3,4) and t >= bound['minimum'] and 0 <= gain <= 152
               for n,e,carry,t,gain in seg[1:])
    assert sum(r[1] for r in seg) == 896
    # Both summaries are computed from each run's own event list.
    # Ignore the earlier diagnostic's historical RESPONSE table.
    e = section('SUSTAINED RF2000-X44 v2-100 5880', literal_eval)
    actual = section('ACKPHASE')['e']
    assert e['cap'] <= bound['leadCap'] and e['observedLead'] <= e['cap']
    assert actual['peak'] == e['peak'] <= min(-bound['pending'][0], bound['pending'][1])
    assert actual['multiple'] == e['longest'] < bound['denseEpochExclusive']
    low, high = actual['physicalMinusBase']
    assert bound['q'][0] <= -high <= -low <= bound['q'][1]
    return dict(case=name, z=row['z'], pulses=e['pulses'], minima=e['minima'], **actual)


def analyze(c, b, logs, cases):
    assert cases and len(cases) == len(set(cases))
    timing = linked(c,b)
    # The replay uses the no-ECMP family. The 2x row is a conditional
    # extension requiring the same slot geometry and independent lead cap.
    actual = price(timing, 2103, 1, 17)
    paired = price(timing, 2103, 2, 17)
    fast = price(timing, 1072, 1, 34)
    assert envelope([(30,4,1072)], paired['block'], 2) is None
    rows = [check(name, logs/(name+'.log'), actual) for name in cases]
    return dict(board=BOARD, candidate=CANDIDATE, elfSha256=c.digest, timing=timing,
                noEcmp=actual, conditionalDouble=paired, conditionalFaster=fast,
                observations=rows, releaseProof=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','auto','bounds','logs'):
        parser.add_argument(name, type=Path)
    parser.add_argument('cases', nargs='*')
    args = parser.parse_args()
    source = args.source.resolve()
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip() == CANDIDATE
    assert not subprocess.check_output(['git','status','--porcelain','--','Repetier','tools',
                                        'research/task0032-step-output'], cwd=source)
    c = Capture(source, args.auto.resolve())
    report = json.loads(args.bounds.read_text())
    assert (report['board'], report['candidate'], report['elfSha256'], report['mode'],
            report['releaseProof']) == (BOARD,CANDIDATE,c.digest,'bounds',False)
    print(json.dumps(analyze(c, report['results'], args.logs, args.cases or list(ALL_TRACES)), indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    main()
