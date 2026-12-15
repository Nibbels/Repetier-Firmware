"""Profile Timer1 body PCs on an already verified #289 48 or 96 G1 credit replay.

Supply meter, archive, evidence, capture (same as g1_rx_junction_cost.py),
and a fresh output JSON. Include hardware entry and exclude nested handlers.
"""
from argparse import ArgumentParser, Namespace
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import sys
import zlib

from g1_rx_credit import make_work
from g1_rx_repeat_cost import measure, CAPTURES, ELF, MERGE


def middle(n, bins):
    # Byte ranges from the bound RF2000 ELF symbol table. Own PC time
    # excludes callees and includes the call instructions at their callers.
    ranges = {'performMove': (0x30be2,0xbb2), 'vector17': (0x19320,0x75c),
              'stepSlowedZCompensation': (0x393a0,0x20a),
              'updateAdvanceSteps': (0x395aa,0x7c), 'stopBraking': (0x3266c,0x1a)}
    totals = {}
    body = bins['middle-inner']
    for name,(start,size) in ranges.items():
        totals[name] = sum(ticks for pc,ticks in body.items()
                           if pc != 'entry' and start <= int(pc,16) < start+size)
    totals['other'] = sum(body.values()) - sum(totals.values())
    assert totals['other'] > 0
    assert sum(body.values()) == {48:1879007,96:2078454}[n]
    assert totals['performMove'] == {48:840840,96:801240}[n]
    assert totals['vector17'] == {48:458192,96:459826}[n]
    assert totals['stepSlowedZCompensation'] == (1536-n//2)*79
    assert totals['stopBraking'] == (1536-n//2)*51
    return totals


def experiment(a):
    sys.path.insert(0,str((a.meter/'tools/task0032').resolve()))
    import g1_combined as run
    data = a.capture.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    n, = [k for k,v in CAPTURES.items() if v == digest]
    doc = json.loads(zlib.decompress(data))
    assert doc['testedMerge'] == run.SHA == MERGE
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest() == run.DIGEST == doc['archiveSha256']
    assert doc['board'] == 'RF2000' and doc['advance'] == 'on' and doc['credit'] == 127
    mod, image, summary, irq, link, _ = run.load_inputs(a.evidence,a.archive,'RF2000')
    assert summary['sha'] == MERGE and summary['targets']['RF2000']['elf_sha256'] == doc['elf'] == ELF
    w = make_work(run,Namespace(count=n,offset=0,finish=940,feed=60,advance='on'))
    assert w.name == doc['kind'] and json.loads(json.dumps(w.case)) == doc['work']
    ref, = doc['rows']
    control = measure(ref,n)
    nested = sorted((s['start'],s['end']) for s in ref['irqSpans'] if s['nested'])
    steps = [e for e in ref['newGenerationEnergyBoundaries']['records'] if e['consumedSlots']]
    target = {e['start']:(i,e) for i,e in enumerate(steps)}
    assert len(target) == 3072
    bins = defaultdict(Counter)
    invocations = Counter()
    seen = set()
    original = w.setup
    def setup(fg,*args):
        original(fg,*args)
        clock = fg.clock
        execute = clock.run
        boundary = clock.original_boundary
        def profile(vector,entry,*other,**kw):
            if vector != 17 or entry not in target:
                return execute(vector,entry,*other,**kw)
            i, event = target[entry]
            assert entry not in seen
            seen.add(entry)
            timeline = []
            def record(pc):
                boundary(pc)
                timeline.append((clock.now(),pc))
            clock.original_boundary = record
            try:
                end = execute(vector,entry,*other,**kw)
            finally:
                clock.original_boundary = boundary
            assert end == event['end'] and timeline[0][0] == entry+5
            if timeline[-1][0] < end:
                timeline.append((end,None))
            assert timeline[-1][0] == end
            intervals = nested[bisect_left(nested,(entry,)):bisect_left(nested,(end,))]
            counter = Counter({'entry':5})
            for (start,pc),(stop,_) in zip(timeline,timeline[1:]):
                assert entry < start <= stop <= end
                if any(x <= start < y for x,y in intervals):
                    continue
                ticks = min([stop]+[x for x,y in intervals if start < x < stop])-start
                if ticks:
                    counter[hex(pc)] += ticks
            expected = end-entry-sum(y-x for x,y in intervals)
            assert sum(counter.values()) == expected, (i,expected,sum(counter.values()),intervals)
            g = event['consumedGeneration']
            kind = 'inner'
            if (i+1) % (3072//n) == 0:
                kind = 'terminal' if g == n else ('repeat' if event['before']['activePointer'] == event['after']['activePointer'] else 'newSlot')
            bins[kind].update(counter)
            invocations[kind] += 1
            if 768 <= i < 2304:
                bins['middle-'+kind].update(counter)
                invocations['middle-'+kind] += 1
            return end
        clock.run = profile
    w.setup = setup
    def capture(tx):
        return dict(run.trial(mod,image,irq,link,w.name,tx,credit=127,workload=w),status='completed')
    rows = run.replay_store_orders(capture)
    assert json.loads(json.dumps(rows)) == doc['rows'] and len(seen)==3072
    for kind,old in control['timer1Cycles'].items():
        assert sum(bins[kind].values()) == old['own'] and invocations[kind] == old['count']
    print(middle(n,bins))
    with a.out.open('x') as out:
        json.dump(dict(elf=ELF,capture=digest,n=n,counts=invocations,cycles=bins),out)
    print(n, invocations, {k:sum(v.values()) for k,v in bins.items()})


if __name__ == '__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    for key in ('meter','archive','evidence','capture','out'):
        arg.add_argument(key, type=Path)
    experiment(arg.parse_args())
