"""Measure E demand minus actual rising edges, including Advance.
The dates of the SRAM debit and the physical edge differ. This is
a pin-level observation, not an instruction-level pending-age bound.
"""
from collections import defaultdict
import json


def balance(e):
    events = [(v['cycle'], v['kind'], v['delta']) for v in e['publications']]
    events.extend((p['cycle'], 'rise', p['sign']) for p in e['pulses'])
    base = lead = edges = upper = lower = high = single = peak_lead = 0
    start = previous = 0
    for now, kind, delta in sorted(events):
        assert now > previous and delta
        previous = now
        before = base + lead - edges
        if kind == 'rise':
            assert delta in (-1, 1) and before*delta > 0
            edges += delta
        elif kind == 'base':
            assert delta == 1
            base += delta
        else:
            assert kind == 'lead'
            lead += delta
            assert lead >= 0
            peak_lead = max(lead, peak_lead)
        after = base + lead - edges
        upper, lower = max(upper, after), min(lower, after)
        # Keep the clock running through all changes of magnitude
        # on the same side of the threshold. Split direct sign flips.
        if before*after <= 0 or (abs(before) == 1) != (abs(after) == 1):
            if abs(before) >= 2:
                high = max(high, now-start)
            elif before:
                single = max(single, now-start)
            start = now
    assert lead == e['finalLead'] == e['finalPending'] == 0
    assert base == edges == e['nominalSteps'] == e['signedPhysicalSteps'] > 0
    assert max(upper, -lower) == e['maximumObservedPending']
    return dict(low=lower, high=upper, peakLead=peak_lead, net=edges,
                sameSignAtLeastTwoCycles=high, sameSignExactlyOneCycles=single)


def report(row, mode):
    p = row['actualPlanner']
    marks = p['publications']
    assert [v['generation'] for v in marks] == list(range(15, 271))
    periods = defaultdict(list)
    for slot in row['armedPrimaryPeriods']:
        if slot['generation'] > 15:
            periods[slot['generation']].append(slot['period'])
    # StepExecutor::stepIntervalTicks on entry. Exclude the first
    # incoming interval and the initial reversal from the X travel.
    n = (9, 10) if mode == 'all75' else (38, 39)
    assert list(periods) == list(range(16, 271))
    assert all(len(v) in n for v in periods.values())
    interior = [x for v in periods.values() for x in v[1:]]
    record = dict(board=row['board'], mode=mode, **balance(row['extrusion']),
                  maxGain=max(v['leadGain'] for v in marks[1:]),
                  maxRate=max(v['maximumRate'] for v in marks[1:]),
                  minArmed=min(interior), interior=len(interior),
                  below1334=sum(x < 1334 for x in interior),
                  below1067=sum(x < 1067 for x in interior), releaseProof=False)
    print('BALANCE', json.dumps(record, sort_keys=True), flush=True)
