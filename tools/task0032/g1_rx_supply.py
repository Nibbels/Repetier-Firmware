"""Read the foreground short-move estimator at real G1 admission boundaries.

Run with a bound meter, its build archive, extracted evidence and a previously
verified 96- or 128-line Advance-on capture at offset zero. Require byte-identical replay. This
observes SRAM without intercepting AVR instructions or changing the timer.
"""
from pathlib import Path
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory
from collections import Counter
import hashlib, io, json, struct, sys, zlib
import g1_rx_credit as producer

if not __debug__:
    raise RuntimeError('Assertions required')


def summarize(row, points):
    """Partition measured periods, without replaying a hypothetical faster plan."""
    n = len(points)
    assert n in (96, 128)
    assert [p['line'] for p in points] == list(range(1,n+1))
    gaps = []
    for prev,p in zip(points,points[1:]):
        assert p['axis'] == 0 and 1 <= p['count'] <= 8
        assert p['steps'] == (3072//n)*(p['count']-1)
        if prev['count']:
            delta = (p['last']-prev['last']) & 0xffffffff
            if delta > 8:
                assert (p['rate'], p['count'], p['elapsed']) == (0,1,0)
                gaps.append([p['line']-1,delta])
            elif prev['count'] < 8:
                assert p['count'] == prev['count']+1
                assert p['rate'] == prev['rate'] and p['elapsed'] == prev['elapsed']+delta
            else:
                assert p['count'] == 1 and p['elapsed'] == 0
                elapsed = prev['elapsed']+delta
                sample = min(31250, (8*(3072//n))*1000//elapsed) if elapsed>=4 else 0
                diff = sample - prev['rate']
                # AVR signed division rounds towards zero even on a decrease.
                expected = (prev['rate'] + (1 if diff>=0 else -1)*(abs(diff)//4)
                            if sample and prev['rate'] else sample)
                assert p['rate'] == expected
    records = [s for s in row['newGenerationEnergyBoundaries']['records'] if s['consumedSlots']]
    assert len(records)==3072 and all(s['consumedSlots']==1 for s in records)
    def minimum(rate):
        return (16000000+rate-1)//rate
    caps, extra = Counter(), Counter()
    fastest = minimum(max(p['ceiling'] for p in points))
    periods = residual = 0
    # Period ending at the next X rise. The last interval crosses
    # the segment seam and belongs to the next generation.
    for s in records[769:2305]:
        p = points[s['consumedGeneration']-1]
        rate = p['ceiling']
        assert p['line'] == s['consumedGeneration']
        assert rate == s['before']['profile']['maximumRate']
        ticks = s['consumedPeriod']
        assert ticks >= minimum(rate) >= fastest
        periods += ticks
        residual += ticks-minimum(rate)
        caps[rate] += 1
        extra[rate] += minimum(rate)-fastest
    assert sum(caps.values()) == 1536
    assert periods == fastest*1536 + sum(extra.values()) + residual
    return dict(gapsAfterAdmissionMs=gaps, middle=dict(periodTicks=periods, fastestPeriod=fastest,
        stepsByCeiling=dict(caps), extraTicksByCeiling=dict(extra), aboveCeilingsTicks=residual))


def observe(meter, archive, evidence, reference, digest):
    raw = reference.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    doc = json.loads(zlib.decompress(raw))
    source = Path(producer.__file__)
    assert doc['sources'][source.name] == hashlib.sha256(source.read_bytes()).hexdigest()
    board = doc['board']
    checked, = doc['rows']
    assert doc['advance'] == 'on' and doc['credit'] == 127
    n, feed = doc['work']['count'], doc['work']['feed']
    assert n in (96, 128) and feed in (60, 75)
    assert doc['work']['moves']==[[3072//n,0,384//n]]*n
    assert doc['work']['start']==65536 and doc['work']['finishMs']==940
    assert checked['status'] == 'completed' and not doc['releaseProof']
    base = (meter/'tools/task0032').resolve()
    sys.path.insert(0,str(base))
    import g1_combined
    import g1_queue_witness
    cls = g1_queue_witness.ManifestPlannerForeground
    assert Path(g1_queue_witness.__file__).resolve().parent == base
    orig = cls.enter
    points = {}
    def capture(self,row):
        orig(self,row)
        call = row.get('planner')
        if not call or call['kind'] != 'MotionPlanner::prepareCheckedMove(':
            return
        img = self.c.img
        sym = '(anonymous namespace)::supply'
        loc = img.addr(sym)
        assert img.sizes[sym] == 11 and 0x200 <= loc <= 0x2200-11
        line = call['line']
        assert line not in points
        last,rate,steps,axis,count,elapsed = struct.unpack_from('<IHHBBB',bytes(self.c.mem[loc:loc+11]))
        points[line] = dict(line=line, tick=row['start'], queued=call['countAtEntry'],
                            last=last, rate=rate, steps=steps, axis=axis, count=count, elapsed=elapsed)
    saved = sys.argv
    try:
        cls.enter = capture
        with TemporaryDirectory() as work:
            out = Path(work)/'replay.z'
            sys.argv = [str(source),'--meter',str(meter),'--archive',str(archive),
                        '--evidence',str(evidence),'--out',str(out),'--board',board,
                        '--count',str(n),'--feed',str(feed),'--advance','on','--guard','160']
            with redirect_stdout(io.StringIO()):
                producer.main()
            assert out.read_bytes() == raw
    finally:
        cls.enter = orig
        sys.argv = saved
    assert list(points) == list(range(1,n+1))
    planner = checked['actualPlanner']
    prepared = {v['line']:v for v in planner['completedCalls']
                if v['kind']=='MotionPlanner::prepareCheckedMove('}
    for line, act in enumerate(planner['activations'][3:],1):
        p = points[line]
        assert p['tick'] == prepared[line]['start'] and p['queued'] == prepared[line]['countAtEntry']
        assert act['generation'] == line
        p['ceiling'] = act['maximumRate']
    observations = list(points.values())
    return dict(board=board, capture=digest, observations=observations,
                summary=summarize(checked,observations), releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(observe(*map(Path,sys.argv[1:5]),sys.argv[5])))
