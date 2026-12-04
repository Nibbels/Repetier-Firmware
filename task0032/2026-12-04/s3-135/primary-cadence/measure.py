"""Compare consecutive X edges to the armed destination interval in the paced M400 trace."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

raw = Path(sys.argv[1]).read_bytes()
trace = json.loads(raw)
assert trace['timer1ProfileFields'] == ['entry','reti','own','nextDue','xRise','entryRemaining',
                                        'armedTicks','entryEnergy','exitEnergy','sameActive']
rows = trace['timer1Profile']
assert len(trace['primaryByMove']) == 60
edge_rows = [(i, r) for i, r in enumerate(rows) if r[4] is not None]
assert len(edge_rows) == trace['primaryRises'] == 18285
period_counts = Counter(r[6] for i, r in edge_rows)
plateau = period_counts.most_common(1)[0][0]
groups = {'all': [], 'plateau': [], 'other': []}
offset = 0
for n, entry, final in trace['primaryByMove']:
    move = edge_rows[offset:offset+n]
    assert [r[5] for i, r in move] == list(range(n, 0, -1)) and move[-1][1][4] == final
    for (j, prev), (i, row) in zip(move, move[1:]):
        # Split elapsed excess exactly. Compare may include service-only vectors.
        first_due = prev[3]
        final_due = rows[i-1][3]
        same_span = final_due - first_due
        origin = first_due - prev[4] - row[6]
        response = row[0] - final_due
        prefix = row[4] - row[0]
        gap = row[4] - prev[4]
        assert same_span >= 0 and response >= 0 and prefix >= 0
        assert gap == row[6] + origin + same_span + response + prefix and gap >= row[6]
        data = (gap, row[6], origin + same_span, response, prefix)
        groups['all'].append(data)
        groups['plateau' if row[6] == plateau else 'other'].append(data)
    offset += n
assert offset == len(edge_rows)

def summarize(group):
    actual, armed, origin, response, prefix = map(sum, zip(*group))
    n = len(group)
    assert actual == armed + origin + response + prefix
    return dict(pairs=n, actualCycles=actual, armedCycles=armed, aboveArmedCycles=actual-armed,
                precedingEdgeToCompareMinusArmed=origin, compareToEntry=response, entryToRise=prefix,
                meanArmedRate=n*16e6/armed, observedMeanRate=n*16e6/actual,
                observedRateChangePercent=(armed/actual-1)*100,
                minExcess=min(a-b for a,b,*_ in group), maxExcess=max(a-b for a,b,*_ in group))

print(json.dumps(dict(sha=trace['testedSha'], elf=trace['elfSha256'], rawSha256=hashlib.sha256(raw).hexdigest(),
                      mostFrequentArmedTicks=plateau, groups={k:summarize(v) for k,v in groups.items()}),
                 indent=2))
