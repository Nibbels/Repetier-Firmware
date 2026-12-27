"""Reconcile the 640 M105 trials with an independent heated endpoint trace."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import solo_route_check


def verify(rows, anchor):
    assert len(rows) == 640
    digest = sha256()
    for i, row in enumerate(rows):
        wire, rise, report, *ages = row
        assert wire == anchor + i - 320 and len(ages) == 5
        assert wire - 640 < rise < report
        reads = [wire + j * 640 + age for j, age in enumerate(ages)]
        assert all(33 <= age < 1280 for age in ages)
        assert all(a < b for a, b in zip(reads, reads[1:] + [report]))
        digest.update(struct.pack('<8I', *row))
    assert digest.hexdigest() == '395cf00893ae8dd3ba1df55ff3c401e6196d9a0292b52446d43b222a68d01337'
    return dict(trials=len(rows), reads=5*len(rows),
                latest=max(max(r[3:]) for r in rows),
                before=sum(r[0] < r[1] for r in rows),
                minMargin=min(r[2]-r[1] for r in rows), releaseProof=False)


def audit(control, sweep):
    rows = sweep.pop('querySweep')
    assert control == sweep and control['mode'] == 'heated'
    result = solo_route_check.check(control)
    anchor = control['commands'][5] - result['lastZToM114'][0]
    accepted = verify(rows, anchor)
    for trial in (rows[:-1], [rows[1], *rows[1:]], rows[::-1],
                  [[*rows[0][:-1], 1280], *rows[1:]],
                  [[rows[0][0], rows[0][2], *rows[0][2:]], *rows[1:]],
                  [rows[0][:-1]+[rows[0][-1]+1], *rows[1:]]):
        try:
            verify(trial, anchor)
        except AssertionError:
            continue
        raise AssertionError('Changed query sweep accepted')
    print(accepted, 'negativeControls=6')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Supply heated.json sweep.json')
    audit(*(json.loads(Path(p).read_bytes()) for p in sys.argv[1:]))
