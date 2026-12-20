"""RF2000 #2952 XEF attribution. Run with the existing V1 workflow imports.
Usage: task0032-xef-cost.py EVIDENCE ZIP 75|100. No firmware or trace writes.
75 uses the server payload. 100 is a synthetic 0.2 mm fixture with F6000.
"""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import os
import runpy
import sys
import tempfile
from unittest.mock import patch

import g1_helper_profile as helpers
import g1_stream_linked as stream
import printline_layout as pl

TESTED = '67dfd05ec956c7ec7939debe17346897646fde0e'
ZIP = '7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52'
SHORT = '5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'
LONG = '88f309aae86b675f5e515700a775c501ad679052cb2c8ebeb010c62d8a8632ab'
HERE = Path(__file__).resolve().parent
LOOK = 'MotionPlanner::updateLookahead('
DEST = 'Printer::prepareDestinationSteps('
WAIT = 'PrintLine::waitForFreeLine('
SITES = {0xceea: '__floatsisf', 0xcef6: '__mulsf3', 0xcf66: '__addsf3'}


def fixture(work, speed):
    series = HERE/'task0032-v1-series.py'
    bridge = HERE/'task0032-v1-bridge.py'
    assert sha256(series.read_bytes()).hexdigest() == 'f859b21686ab000fc6f6067cdb07c397044be69eedf968a5ea376521e5b1847a'
    old_sha = sha256(bridge.read_bytes()).hexdigest()
    assert old_sha == '0ff0627e1ba547f84800003109d419c321aac9bd9691c5c4f83cb310ff36a7cc'
    if speed == 75:
        return series, 'all75'
    assert speed == 100
    specialize = runpy.run_path(str(HERE/'task0032-xef-real.py'))['specialize']
    return specialize(work, 'v1-100'), 'all60'


def prefix(slices):
    starts, totals = [], [0]
    for i, (start, end) in enumerate(slices):
        assert start <= end and (not i or start >= slices[i-1][1])
        starts.append(start)
        totals.append(totals[-1]+end-start)
    def at(t):
        k = bisect_right(starts, t)-1
        return 0 if k < 0 else totals[k]+min(t, slices[k][1])-starts[k]
    return at


def key(snapshot):
    # immutableHex starts at PrintLine + 2. invFullSpeed precedes vStart.
    offset = pl.PRINT_LINE[1][None]+pl.LOOKAHEAD[1]['invFullSpeed']
    assert 2 <= offset < offset+4 <= pl.V_START
    inverse = bytes.fromhex(snapshot['immutableHex'])[offset-2:offset+2]
    assert len(inverse) == 4
    return (inverse, snapshot['maximumRate'], snapshot['acceleration'], snapshot['remaining'])


def measure(row, parents, speed):
    detail = runpy.run_path(str(HERE/'task0032-v1-detail.py'))
    detail['check_g1_split']()
    detail['check_irq_split']()
    detail['controls']()
    at = prefix(row['actualForeground']['foregroundSlices'])
    commands = row['commandExecutionCosts'][64:192]
    assert [r['line'] for r in commands] == list(range(79,207))
    planner = row['actualPlanner']
    calls = planner['completedCalls']
    middle = {(r['kind'],r['start']):r for r in calls if 79 <= r['line'] <= 206}
    own, counts = detail['g1_split'](commands,calls)
    assert sum(own.values()) == sum(r['ownCycles'] for r in commands)
    waits = [r for r in calls if r['kind'] == WAIT]
    subset = [r for r in waits if 79 <= r['line'] <= 206]
    assert len(waits) == 256 and len(subset) == 128
    assert all(r['countAtEntry'] < 40 and r['ownBodyCycles'] == 38 for r in subset)
    assert all(r['ownBodyCycles'] == at(r['end'])-at(r['start']) for r in calls)
    def wait(rows):
        return dict(fullEntries=sum(r['countAtEntry'] == 40 for r in rows),
                    own=sum(r['ownBodyCycles'] for r in rows),
                    elapsed=sum(r['end']-r['start'] for r in rows))
    sites, axes = Counter(), Counter()
    matched = matched_cost = paired = rest = 0
    for p in parents:
        call = middle.get((p['kind'],p['start']))
        if not call or p['kind'] not in (DEST,LOOK):
            continue
        assert p['callerRestored'] and at(p['end']) == at(call['end'])
        def charge(c):
            assert c['callerRestored'] and p['start'] <= c['start'] < c['entry'] < c['end'] <= p['end']
            assert at(c['entry'])-at(c['start']) == (5 if c['opcode'] == 'call' else 4)
            return at(c['end'])-at(c['start'])
        if p['kind'] == DEST:
            axes[p['r24']] += 1
            zero = [c for c in p['helpers'] if c['callSite'] in SITES]
            assert [c['callSite'] for c in zero] == list(SITES)
            for c in zero:
                assert SITES[c['callSite']] == c['function']
                assert bytes.fromhex(c['argumentR18To25Hex'])[4:] == bytes(4)
                sites[c['function']] += charge(c)
        else:
            data = call['lookahead']
            before, after = key(data['candidate']['snapshot']), key(data['newestBefore'])
            pair = [c for c in p['helpers'] if c['function'].startswith('MotionNumericDomain::limitRestProfileSpeed(')]
            assert len(pair) == 2 and pair[0]['end'] <= pair[1]['start']
            for side, c in zip((before,after),pair):
                assert bytes.fromhex(c['argumentR18To25Hex'])[:4] == side[0]
                rest += charge(c)
            paired += 1
            if before == after:
                matched += 1
                matched_cost += charge(pair[1])
    assert paired == counts['lookahead'] == 128 and axes == {0:128,1:128,2:128}
    assert sites == {'__floatsisf':9600, '__mulsf3':28800, '__addsf3':37632}
    # Physical pulse window is deliberately separate from G1 dispatch.
    rises = [e for e in planner['physicalXYZEdges'] if e['axis']=='X' and e['value'] and 79<=e['generation']<=206]
    assert all(e['sign'] == 1 for e in rises)
    assert sorted(set(e['generation'] for e in rises)) == list(range(79,207))
    timer = []
    start,end = commands[0]['start'], commands[-1]['end']
    detail['irq_split'](row,start,end,end-start-at(end)+at(start),timer)
    motion = detail['charge'](timer,rises)
    span = rises[-1]['cycle']-rises[0]['cycle']
    repeats = [p['generation'] for p in planner['publications'] if 'repeatOf' in p]
    assert len(rises) == (1219 if speed == 75 else 3901)
    return dict(speed=speed, wire=row['inputFrameSha256'], xSteps=len(rises), xSpan=span,
                xSpeed=round((len(rises)-1)*16_000_000/152.38/span,3),
                timer1=sum(motion['motionOwn'].values()), timer1Calls=motion['motionCalls'],
                budget=round(128*16_000_000/(16 if speed==75 else 5)/speed),
                g1=sum(own.values()), g1LessWait=sum(own.values())-wait(subset)['own'],
                lookahead=own['lookahead'], prepare=own['prepare'], dest=own[DEST[:-1]],
                grid=own['MoveQueue::extendLookahead'], wait=wait(subset), fullWait=wait(waits),
                pairOwn=rest, equal=matched, equalSecond=matched_cost, directZero=dict(sites),
                repeat=sum(79<=n<=206 for n in repeats), fullRepeat=len(repeats), releaseProof=False)


def main(evidence, archive, speed):
    trial, visit = stream.trial, helpers.DirectHelpers.boundary
    def observe(self,pc):
        start = not self.active and pc in self.specs
        visit(self,pc)
        if start:
            self.parents[-1]['r24'] = self.c.r[24]
    results = []
    def checked(*args,**kwargs):
        row = trial(*args,**kwargs)
        assert row['board'] == 'RF2000' and row['inputFrameSha256'] == (SHORT if speed==75 else LONG)
        obs = observers[-1]
        assert obs.fg.finished and not obs.active and obs.pending is obs.child is None
        results.append(measure(row,obs.parents,speed))
        return row
    with tempfile.TemporaryDirectory() as tmp:
        script,mode = fixture(Path(tmp),speed)
        with patch.dict(os.environ,TARGET_SHA=TESTED,ZIP_SHA=ZIP), \
             patch.object(sys,'argv',[str(script),evidence,archive,'RF2000',mode]), \
             patch.object(helpers,'PARENTS',helpers.PARENTS+(LOOK,)), \
             patch.object(helpers.DirectHelpers,'boundary',observe), helpers.observe_helpers() as observers, \
             patch.object(stream,'trial',checked):
            runpy.run_path(str(script),run_name='__main__')
    assert results
    for result in results:
        print('XEF',json.dumps(result,sort_keys=True),flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4 or sys.argv[3] not in ('75','100'):
        raise SystemExit(__doc__)
    main(sys.argv[1],sys.argv[2],int(sys.argv[3]))
