"""Pair two verified credit captures, with no simulation of alternate costs.

Pass each g1_rx_credit_check.py JSON receipt next to its same-stem .z.
Use the 12, 48, 96 or 128 lines at matched offset, feed and board.
The first period counted runs from the 769th X rise to the 770th.
All values are in CPU cycles except for speed, byte and pulse fields.
"""
import argparse
from bisect import bisect_left
import json
from pathlib import Path
import zlib

from g1_rx_advance_cost import trace


def read(path, index):
    check = json.loads(path.read_bytes())
    row = check['observations'][index]
    board, kind, mode, feed, end, offset = check['job']
    n = int(kind.split('-')[-1])
    assert kind == 'credit-'+str(n) and n in (12,48,96,128)
    assert mode == 'on' and end == 940 and offset in (0,320,2048,8000,12000,16000)
    assert row['adc'] == 'fixed' and row['armGuard'] == 160 and not check['releaseProof']
    base = row['base']
    assert base['status'] == 'completed' and base['board'] == board
    assert (base['rejected'],row['rejectedArmControls'],row['rejectedTraceControls']) == (7,6,5)
    assert row['continuity']['noInternalStop'] and not row['continuity']['emptyCyclesAfterLine']
    capture = path.with_suffix('.z')
    cpu, spec = trace(capture, mode, n, True, offset, index)
    assert cpu['captureSha256'] == check['captureSha256']
    assert spec['inputSha256'] == base['transport']['inputSha256']
    assert spec['work']['feed'] == feed and spec['board'] == board
    assert (spec['sha'],spec['archive'],spec['elf']) == (check['testedMerge'],check['archive'],check['elf'])
    rows = json.loads(zlib.decompress(capture.read_bytes()))['rows']
    assert len(rows)==len(check['observations'])
    raw = rows[index]
    motion = base['motion']
    e = motion['e']
    assert e['finalLead'] == e['finalPending'] == 0 and e['net'] == cpu['forward']-cpu['reverse'] == 384
    x = [v['cycle'] for v in raw['actualPlanner']['physicalXYZEdges']
         if v['generation']>0 and v['axis']=='X' and v['value']]
    assert motion['x'] == len(x) == len(set(x)) == cpu['timer1Slots'] == 3072 and x == sorted(x)
    reverse = [bisect_left(x,v['cycle']) for v in raw['extrusion']['pulses'] if v['sign']<0]
    assert len(reverse) == e['negative'] == cpu['reverse']
    points = [motion['first'],x[768],x[1536],x[2304],motion['last']]
    quarters = [b-a for a,b in zip(points,points[1:])]
    assert min(quarters)>0 and sum(quarters)==motion['last']-motion['first']
    mid = row['windows']['middle']
    steps = [s for s in raw['newGenerationEnergyBoundaries']['records'] if s['consumedSlots']]
    floor = periods = 0
    for step in steps[769:2305]:
        maximum = step['before']['profile']['maximumRate']
        minimum = (16000000+maximum-1)//maximum
        assert 0 < minimum <= step['consumedPeriod']
        floor += minimum
        periods += step['consumedPeriod']
    assert periods == mid['intervals']['period']
    elapsed = mid['observedTicks']
    assert elapsed == sum(quarters[1:3]) == sum(mid['exclusiveCycles'].values())
    costs = dict(g1=cpu['g1Own'], timer1=cpu['timer1Own'], timer0E=cpu['timer0EOwn'],
                 whole=sum(quarters), middle=elapsed, byCeiling=floor,
                 aboveCeilingPeriods=periods-floor, edgeRemainder=elapsed-periods,
                 throughLastAckG1perS=row['throughLastAckG1perS'],
                 wholeMmPerS=row['wholeMmPerS'], middleMmPerS=mid['observedMmPerS'])
    return spec, dict(sha=spec['sha'], elf=spec['elf'], capture=cpu['captureSha256'],
                      reverseAtX=reverse, sections=quarters, costs=costs,
                      txOrder=raw['actualTx'].get('emptyCompletionStore'))


def pair(before, after):
    a,x = before
    b,y = after
    for key in ('inputSha256','work','board'):
        assert a[key] == b[key], key
    delta = {k:y['costs'][k]-v for k,v in x['costs'].items()}
    assert delta['middle'] == sum(delta[k] for k in ('byCeiling','aboveCeilingPeriods','edgeRemainder'))
    return dict(board=a['board'], inputSha256=a['inputSha256'], count=a['work']['count'],
                start=a['work']['start'], feed=a['work']['feed'], reference=x, candidate=y,
                delta=delta, sameReversePositions=x['reverseAtX']==y['reverseAtX'],releaseProof=False)


def compare(left, right):
    # Each simultaneous TX byte completion and store has two possible
    # orderings. Compare every result, never count them as extra offsets.
    def all_orders(path):
        count = len(json.loads(path.read_bytes())['observations'])
        assert count in (1,2)
        return [read(path,i) for i in range(count)]
    old,new = all_orders(left),all_orders(right)
    return [pair(a,b) for a in old for b in new]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.reference,args.candidate)))
