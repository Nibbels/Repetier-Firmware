"""Audit host pacing sweeps and compare case counts across policies.

Pass ROOT POLICY ... . Under ROOT/floors/POLICY put GROUP.jsonl for
basic, extended, wide, jump, switch, startup and burst from pace-floor.
Put the output with no group in rise.jsonl. Put pace-feed outputs in
ROOT/feeds/POLICY.out. Include the same files for policy reference.
The standard mixed replay must be run separately with its original caps.
"""
from pathlib import Path
from unittest.mock import patch
import json
import runpy
import sys


def cases():
    tools = Path(__file__).parent
    low = runpy.run_path(str(tools/'task0032-low-fill.py'))
    # The rise driver imports the replay fixture from its checkout argument.
    with patch.object(sys, 'argv', [sys.argv[0],str(tools.parent)]):
        rise = runpy.run_path(str(tools/'task0032-rise-stops.py'))
    feed = runpy.run_path(str(tools/'task0032-pace-feed.py'))
    schedules = {}
    for group, size in (low['SIZES'] | low['UNPRIMED']).items():
        schedules[group] = list(low['cases'](group))
        assert len(schedules[group]) == size
    schedules['rise'] = list(rise['schedules']())
    schedules['feeds'] = list(feed['cases']('burst'))
    assert len(schedules['rise']) == 2240 and len(schedules['feeds']) == 2880
    return schedules


def audit(root, policy, group, expected):
    path = (root/'feeds'/(policy+'.out') if group == 'feeds'
            else root/'floors'/policy/(group+'.jsonl'))
    with path.open() as stream:
        for case, line in zip(expected, stream, strict=True):
            if group == 'rise':
                fields = line.split()
                assert len(fields) == 24 and fields[:6] == list(map(str,case))
                values = [int(fields[i]) for i in (13,14,16,23,15,17)]
            else:
                label, row = json.loads(line)
                assert label == list(case)
                assert len(row) == (26 if group == 'jump' else 20)
                assert row[15] == row[16]-row[17] and row[18] <= row[19]
                values = [row[i] for i in (14,15,11,10,17,18)]
            assert min(values)>=0 and values[-1]>0
            yield values


def summary(pairs):
    # The zero-rate counters use different path sections in different
    # groups. Count affected cases, never add those pulses across groups.
    result = dict(cases=len(pairs))
    for j,key in enumerate(('empty','zeros','reverse'),2):
        result[key] = sum(b[j]>a[j] for a,b in pairs)
    result['maxTimeRatio'] = max(b[-1]/a[-1] for a,b in pairs)
    return result


def compare(root, policies):
    schedules = cases()
    before = {k:list(audit(root,'reference',k,v)) for k,v in schedules.items()}
    for policy in policies:
        all_pairs = []
        for group, expected in schedules.items():
            others = audit(root,policy,group,expected)
            pairs = list(zip(before[group],others,strict=True))
            assert all(a[:2]==b[:2] for a,b in pairs)
            if group != 'feeds':
                all_pairs.extend(pairs)
            print(policy,group,json.dumps(summary(pairs)))
        assert len(all_pairs) == 18143
        print(policy,'combined',json.dumps(summary(all_pairs)))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit(__doc__)
    compare(Path(sys.argv[1]),sys.argv[2:])
