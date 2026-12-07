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
print("G1 logical workload coverage: independent frozen cases and paired TX tie controls PASS")
