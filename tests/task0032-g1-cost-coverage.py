#!/usr/bin/env python3
"""Independent logical G1 case inventory and TX order completeness controls."""
import copy
from pathlib import Path
import runpy

verify = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            "tools/task0032/g1_cost_partition.py"))["verify_case_coverage"]
X = "-checked-g1-queue-refill-physical-steps"
E = "-checked-g1-e-admission-refill-physical-steps-"
def row(mode, suffix, order=None):
    value = dict(commandCase=mode+suffix, actualCommands=dict(mode=mode), actualTx={})
    if order:
        value['oldOcrEqualitySensitivity'] = dict(mode=order)
    return value

base = {
    'jointPlannerCases': [row('ascii', X), row('binary-v2', X)],
    'jointPlannerExtrusionCases': [
        row('ascii', E+'cancel-old-match', 'cancel-old-match'),
        row('binary-v2', E+'cancel-old-match', 'cancel-old-match'),
        row('ascii', E+'retain-old-match', 'retain-old-match'),
        row('binary-v2', E+'retain-old-match', 'retain-old-match')],
    'jointSustainedRxCases': [
        row('binary-v2', E+'cancel-old-match-sustained-rx-20k', 'cancel-old-match'),
        row('binary-v2', E+'retain-old-match-sustained-rx-20k', 'retain-old-match')],
}
def rejects(name, rows):
    try:
        verify(name, rows)
    except AssertionError:
        return
    raise AssertionError(("incomplete or inconsistent coverage accepted", name, rows))

for name, original in base.items():
    assert verify(name, original)
    for i in range(len(original)):
        pair = []
        for order in ('complete-before-store', 'store-before-complete'):
            item = copy.deepcopy(original[i])
            item['actualTx']['emptyCompletionStore'] = dict(
                cycle=20480, value=13, order=order, completedFrameId=5, priorTxc=False)
            pair.append(item)
        combined = original[:i]+pair+original[i+1:]
        assert verify(name, combined)
        rejects(name, original[:i]+original[i+1:])
        rejects(name, original[:i]+pair[:1]+original[i+1:])
        rejects(name, original+[original[i]])
        rejects(name, original[:i]+[pair[0],pair[0]]+original[i+1:])
        invalid = copy.deepcopy(combined)
        invalid[i+1]['actualTx']['emptyCompletionStore']['cycle'] += 1
        rejects(name, invalid)
        invalid = copy.deepcopy(combined)
        invalid[i]['actualCommands']['mode'] = 'wrong'
        rejects(name, invalid)
        if 'oldOcrEqualitySensitivity' in combined[i]:
            invalid = copy.deepcopy(combined)
            invalid[i]['oldOcrEqualitySensitivity']['mode'] = 'wrong'
            rejects(name, invalid)
def status_case(original, order, start=2079957):
    r = copy.deepcopy(original)
    busy = order == 'busy'
    byte = dict(index=2, byteStart=start, byteComplete=start+1440,
                statusBitOrder=order, conversionReadyCycle=2080000,
                value=0x9c if busy else 0x1c, resultId=0 if busy else 1,
                busyConversionId=1 if busy else None)
    r['actualPeripherals'] = dict(actualTwi=dict(
        sensor=dict(initialState=dict(readyCycle=2080000)),
        transactions=[dict(id=1, addressByte=0x93, received=[byte])]))
    return r


name = 'jointSustainedRxCases'
first, second = base[name]
busy, ready = [status_case(first, o) for o in ('busy','ready')]
assert verify(name, [busy,ready,second])
for altered in ([busy], [ready], [busy,busy], [busy,ready,first],
                [busy,status_case(first,'ready',2079958)], [busy,status_case(first,'wrong')]):
    rejects(name, altered+[second])
for key, value in (('resultId',0),('value',0x9c),('conversionReadyCycle',2080001)):
    changed = copy.deepcopy(ready)
    changed['actualPeripherals']['actualTwi']['transactions'][0]['received'][0][key] = value
    rejects(name,[busy,changed,second])
product = []
for status in (busy, ready):
    for tx in ('complete-before-store', 'store-before-complete'):
        changed = copy.deepcopy(status)
        changed['actualTx']['emptyCompletionStore'] = dict(cycle=20480,order=tx,value=13)
        product.append(changed)
assert verify(name,product+[second])
for i in range(4):
    rejects(name,product[:i]+product[i+1:]+[second])
# A regular E refill can reach the same status transition as the
# sustained stream. Both status orders are required for that protocol
# and old-match order only. Keep the two TX orders independent.
name = 'jointPlannerExtrusionCases'
for i, case in enumerate(base[name]):
    rest = base[name][:i]+base[name][i+1:]
    busy, ready = [status_case(case, o, 2079881) for o in ('busy','ready')]
    assert verify(name, rest+[busy,ready])
    for altered in ([busy], [ready], [busy,busy], [busy,ready,case],
                    [busy,status_case(case,'ready',2079880)]):
        rejects(name, rest+altered)
    tied = []
    for order in ('complete-before-store','store-before-complete'):
        changed = copy.deepcopy(ready)
        changed['actualTx']['emptyCompletionStore'] = dict(cycle=2081440, order=order, value=13)
        tied.append(changed)
    assert verify(name, rest+[busy]+tied)
    for partial in tied:
        rejects(name, rest+[busy,partial])

# RF2000 X-only, conversion ready 149 cycles into the first status bit.
# Reject a missing order, an invented E policy, and a branch outside the bit.
name = 'jointPlannerCases'
for i, case in enumerate(base[name]):
    other = base[name][1-i]
    busy, ready = [status_case(case, o, 2079851) for o in ('busy','ready')]
    assert verify(name, [other, busy, ready])
    for altered in ([busy], [ready], [busy,busy], [busy,ready,case],
                    [busy,status_case(case,'ready',2079852)],
                    [status_case(case,o,2079839) for o in ('busy','ready')]):
        rejects(name, [other]+altered)
    ready['oldOcrEqualitySensitivity'] = dict(mode='cancel-old-match')
    rejects(name, [other, busy, ready])
print("G1 logical workload coverage: frozen cases, paired status bits and TX tie controls PASS")
