#!/usr/bin/env python3
"""Check joins in previously verified RF2000 six-G1 .z captures, without emulation.

Use after g1_rx_ring, g1_hot_dor or g1_rx_full_period. Keep the 2312-slot
travel prefix's isolated first G1 separate from a real queue underrun.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import zlib

from g1_rx_credit import continuity
from g1_rx_ring import orders


def audit(row, long_prefix):
    assert row['status'] == 'completed' and row['case'] == 'sweep' and row['board'] == 'RF2000'
    planner = row['actualPlanner']
    records = row['newGenerationEnergyBoundaries']['records']
    entries = [r['after'] for r in records for a in r['activations'] if a['generation'] > 0]
    exits = [r['before']['clock'] for r in records if r['consumedSlots']
             and r['consumedGeneration'] > 0 and r['before']['profile']['remaining'] == 1]
    assert len(entries) == len(exits) == 6

    def check():
        result = continuity(row, 6)
        assert not result['emptyCyclesAfterLine'], 'empty'
        assert result['zeroRateAfterLine'] == ([1] if long_prefix else []), 'zero'
        for i in range(5):
            out, start = exits[i]['peak'], entries[i+1]['queuedRate']
            assert (out == start == 0 if long_prefix and i == 0 else min(out, start) > 0), 'join'
        return result

    actual = check()
    rejected = 0

    def reject(expected, *changes):
        nonlocal rejected
        saved = [(obj, key, obj[key]) for obj, key, _ in changes]
        try:
            for obj, key, value in changes:
                obj[key] = value
            check()
        except AssertionError as error:
            assert error.args == (expected,), error
            rejected += 1
        else:
            raise AssertionError(('accepted bad join', expected))
        finally:
            for obj, key, value in saved:
                obj[key] = value

    retired = [r for r in planner['retirements'] if r['generation'] > 0]
    for i, ret in enumerate(retired[:-1]):
        isolated = long_prefix and i == 0
        # A single bad side of the known zero seam must fail as well.
        for obj, key in ((exits[i], 'peak'), (entries[i+1], 'queuedRate')):
            reject('join' if isolated else 'zero', (obj, key, int(isolated)))
        reject('zero', (exits[i], 'peak', int(isolated)), (entries[i+1], 'queuedRate', int(isolated)))
        # Retire one cycle before the next publication, with the matching count.
        reject('empty', (ret, 'countAfter', 0), (ret, 'cycle', planner['publications'][i+1]['cycle']-1))
    assert rejected == 20 and check() == actual
    return dict(actual, rejected=rejected, rates=[[a['queuedRate'], b['peak']] for a, b in zip(entries, exits)])


def verify(path):
    data = path.read_bytes()
    doc = json.loads(zlib.decompress(data))
    w = doc['work']
    assert doc['kind'] == 'sweep' and doc['board'] == 'RF2000' and doc['credit'] == 127
    assert w['count'] == 6 and w['moves'] == [[512, 0, 64]]*6 and not doc['releaseProof']
    assert (w['prefixSlots'], w['finishMs'], w['transportStart']) in (
        (48, 940, 122*16000), (2312, 4340, 3520*16000))
    rows = doc['rows']
    orders(rows)
    assert all(r['inputs'] == {k:v for k,v in w.items() if k != 'transportStart'} for r in rows)
    return dict(path=str(path), captureSha256=sha256(data).hexdigest(), testedMerge=doc['testedMerge'],
                elf=doc['elf'], prefixSlots=w['prefixSlots'], releaseProof=False,
                rows=[audit(r, w['prefixSlots'] == 2312) for r in rows])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures', nargs='+', type=Path)
    for capture in parser.parse_args().captures:
        print(json.dumps(verify(capture)), flush=True)
