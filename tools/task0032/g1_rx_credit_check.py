#!/usr/bin/env python3
"""Replay or audit a finite 127-credit, 255-slot, straight X/E experiment.

--out runs the unchanged g1_rx_credit.py once and checks the new capture.
--capture reads an existing capture without emulation. The same producer,
bound meter, build ZIP and enabled assertions are required for both modes.
Timing decomposition applies to 16 MHz, unbroken single-slot Timer1 arms.
No arbitrary-phase, hardware or release claim.
"""
import argparse
from collections import Counter
from bisect import bisect_left
from statistics import median
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile
import zlib

PRODUCER = Path(__file__).with_name('g1_rx_credit.py')
ORIGINAL = '0c2a7a314a4fe7f75dd23fd8856748cd866f525d529837221abe1039f4366aac'
CLOCK = 16_000_000
COUNTS = (12, 24, 32, 48, 64, 96, 128)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources(base):
    assert digest(PRODUCER) == ORIGINAL, 'unexpected producer'
    return {p.name: digest(p) for p in (PRODUCER, *sorted(base.glob('*.py')))}


def verify_input(row, job, n):
    """Derive absolute binary32 X/E destinations independently of Work.manifest."""
    from g1_manifest import G1Manifest
    from g1_stream_linked import f32
    board, _, _, _, _, _ = job
    scale = f32(152.38)
    es = 256 if board == 'RF2000v2' else 280
    initial = row['initialPlanner']
    assert initial['prefixEndpointXYZ'] == [1144, 1000, 1000]
    assert initial['stepsPerMm'] == [scale, scale, 1280., es]
    frames = G1Manifest([dict(line=i, fields=dict(x=f32((1144+3072*i//n)/scale),
                        e=f32((384*i//n)/es))) for i in range(1, n+1)]).frames
    assert len(frames) == n and all(len(f) == 18 for f in frames)
    wire = b''.join(frames)
    assert wire == bytes(v['value'] for v in row['actualRx']['byteReads'])
    assert hashlib.sha256(wire).hexdigest() == row['inputFrameSha256']
    h = row['hostCredit']
    assert h['limit'] == 127 and h['peakReservedBytes'] == 126
    assert len(h['commands']) == len(h['acknowledgements']) == n
    for i, cmd in enumerate(h['commands']):
        assert cmd['queued'] == 0 if i < 7 else cmd['queued'] >= h['acknowledgements'][i-7]['receivedAt']
    adc = row['actualPeripherals']['adc']['completions']
    assert adc
    if all(v['value'] == 512 for v in adc):
        return 'fixed'
    assert all(v['value'] == 512-(v['cycle']+800000)//1600000 for v in adc)
    return 'ramp'


def period_pair(a, b, x, y, guard):
    """Account for two consecutive X rises including the logical segment seam."""
    t = a['timerCommit']
    epoch, nxt = t['compareEpoch'], b['timerCommit']['compareEpoch']
    assert t['nextCompareEpoch'] == nxt == epoch+t['finalTop']+1 > a['end']
    assert not t['stepperWaitBefore'] and not t['stepperWaitAfter']
    assert epoch <= a['start'] <= x['cycle'] < a['end']
    assert nxt <= b['start'] <= y['cycle'] < b['end']
    assert x['generation'] == a['consumedGeneration']
    assert y['generation'] == b['consumedGeneration'] == a['after']['generation']
    assert a['consumedSlots'] == b['consumedSlots'] == 1
    v = b['before']
    denom = v['queuedRate'] + v['clock']['peak']
    assert denom > 0
    period = (2*CLOCK+denom-1)//denom
    assert period == b['consumedPeriod'] == v['stepIntervalTicks'] == a['after']['stepIntervalTicks']
    reads = t['reads']
    assert [r['address'] for r in reads] == [54,132,133,132,133,54,54]
    assert all(not r['value'] & 2 for r in reads if r['address'] == 54)
    for i in (1, 3):
        lo, hi = reads[i:i+2]
        assert hi['cycle'] == lo['cycle']+2
        assert lo['cycle']-epoch == lo['value']+256*hi['value']
    anchor = reads[1]['cycle']-epoch
    nominal = period+anchor
    owner = t['calls'][0]
    assert owner['symbol'] == 'StepExecutor::performQueueMove()'
    assert int.from_bytes(bytes.fromhex(owner['returnAbiHex']), 'little') == owner['returnValue'] == nominal
    assert nominal < 65280
    limit = reads[3]['cycle']-epoch+(guard if nominal < 3000 else 128)
    assert limit < 65536 and t['finalTop'] == max(nominal, limit)
    stores = t['writes']
    assert [s['address'] for s in stores] == [111,137,136,137,136,111]
    assert [s['value'] for s in stores[3:5]] == list(divmod(t['finalTop'], 256))
    clamp = t['finalTop']-nominal
    seam = x['generation'] != y['generation']
    offset = (y['cycle']-nxt)-(x['cycle']-epoch)
    assert y['cycle']-x['cycle'] == period+anchor+clamp+1+offset
    assert a['start'] < x['cycle'] <= reads[1]['cycle']
    return dict(period=period, anchor=anchor, clamp=clamp, ctc=1, edgeOffset=offset,
                anchorEntry=a['start']-epoch, anchorToRise=x['cycle']-a['start'],
                anchorAfterRise=reads[1]['cycle']-x['cycle'], seams=int(seam),
                seamClamps=int(seam and clamp > 0), seamClampTicks=clamp if seam else 0,
                internalClamps=int(not seam and clamp > 0))


def windows(row, guard, feed):
    p = row['actualPlanner']
    scale = row['initialPlanner']['stepsPerMm'][0]
    edges = [e for e in p['physicalXYZEdges'] if e['generation'] > 0 and
             e['axis'] == 'X' and e['value']]
    steps = [v for v in row['newGenerationEnergyBoundaries']['records'] if v['consumedSlots']]
    assert len(steps) == len(edges) == 3072
    pairs = [period_pair(a,b,x,y,guard) for a,b,x,y in zip(steps,steps[1:],edges,edges[1:])]
    # Split the pre-sample wall time from ISR admission into own and nested
    # instruction cycles. Empirical minima apply only to this capture.
    nested = sorted((s['start'],s['end'],s['vector']) for s in row['irqSpans'] if s['nested'])
    assert all(a[1] <= b[0] for a,b in zip(nested,nested[1:]))
    own, stolen = [], []
    for step,pair in zip(steps,pairs):
        start = step['start']
        probe = step['timerCommit']['reads'][1]['cycle']
        blocked = Counter()
        for a,b,v in nested[bisect_left(nested,(start,)):bisect_left(nested,(probe,))]:
            assert start <= a < b <= probe
            blocked[v] += b-a
        own.append(probe-start-sum(blocked.values()))
        assert own[-1] > 0
        stolen.append(blocked)

    def window(i,j):
        start, end = edges[i]['cycle'], edges[j]['cycle']
        def overlap(seq,key):
            return sum(start <= s[key] < end for s in seq)
        totals = Counter()
        for v in pairs[i:j]:
            totals.update(v)
        assert sum(totals[k] for k in ('period','anchor','clamp','ctc','edgeOffset')) == end-start
        assert sum(totals[k] for k in ('anchorEntry','anchorToRise','anchorAfterRise')) == totals['anchor']
        by_vector = Counter()
        for spans in stolen[i:j]:
            by_vector.update(spans)
        own_time = own[i:j]
        assert sum(own_time)+sum(by_vector.values())+totals['anchorEntry'] == totals['anchor']
        anchor = dict(own=sum(own_time), nested=dict(by_vector), entry=totals['anchorEntry'],
                      observedOwnMinMedianMax=[min(own_time),median(own_time),max(own_time)])
        # A shorter prefix would change the guard and correction path at
        # 3000. Count exposed returns on this trace, never a speed credit.
        internal = [v['anchor'] + v['period'] for v in pairs[i:j] if not v['seams']]
        assert len(internal) == j-i-totals['seams']
        changes = {delta: sum(3000 <= v < 3000+delta for v in internal)
                   for delta in (0, 1, 8, 18, 40, 51)}
        assert not changes[0] and list(changes.values()) == sorted(changes.values())
        anchor['sameGenerationReturns'] = len(internal)
        anchor['wouldCross3000IfEarlierBy'] = changes
        numerator = CLOCK*(j-i)/scale
        ceilings = [s['before']['profile']['maximumRate'] for s in steps[i+1:j+1]]
        counts = [s['before']['count'] for s in steps[i+1:j+1]]
        return dict(firstCycle=start, lastCycle=end, observedTicks=end-start,
                    constantFeedTicks=numerator/feed, constantSegmentCeilingTicks=sum(CLOCK/v for v in ceilings),
                    ceilingRange=[min(ceilings),max(ceilings)], queueRange=[min(counts),max(counts)],
                    periodOnlyMmPerS=numerator/totals['period'], observedMmPerS=numerator/(end-start),
                    rx=overlap(row['actualRx']['byteReads'],'complete'),
                    ack=overlap(row['hostCredit']['acknowledgements'],'receivedAt'),
                    publications=overlap(p['publications'],'cycle'),
                    executed=overlap(row['commandExecutionCosts'],'end'), intervals=dict(totals), anchor=anchor)
    return dict(firstToLastRise=window(0,3071), quarter2=window(768,1536),
                quarter3=window(1536,2304), middle=window(768,2304))


def controls_for_trace(row, job, n, guard):
    from g1_combined_check import reject
    # Corrupt the two sources together to defeat simple hash-only comparisons.
    wire = row['actualRx']['byteReads']
    old = row['inputFrameSha256']
    count = 0
    try:
        wire[11]['value'] ^= 1
        row['inputFrameSha256'] = hashlib.sha256(bytes(b['value'] for b in wire)).hexdigest()
        try:
            verify_input(row, job, n)
        except AssertionError:
            count += 1
        else:
            raise AssertionError('unexpected G1 bytes with matching hash accepted')
    finally:
        wire[11]['value'] ^= 1
        row['inputFrameSha256'] = old
    verify_input(row, job, n)
    steps = [s for s in row['newGenerationEnergyBoundaries']['records'] if s['consumedSlots']]
    edges = [e for e in row['actualPlanner']['physicalXYZEdges']
             if e['generation']>0 and e['axis']=='X' and e['value']]
    i = 3072//n-1
    assert edges[i]['generation'] != edges[i+1]['generation']
    def check_seam():
        return period_pair(steps[i],steps[i+1],edges[i],edges[i+1],guard)
    check_seam()
    tm = steps[i]['timerCommit']
    for obj,key in ((tm['reads'][1],'value'),(tm['writes'][4],'value'),
                    (tm,'nextCompareEpoch'), (steps[i+1],'consumedPeriod')):
        count += reject(check_seam,obj,key,obj[key]^1)
    check_seam()
    assert count == 5
    return count


def audit(row, job, work, trace_hash, guard):
    from g1_combined_check import check_row
    from g1_queue_service import account, controls
    from g1_rx_credit import continuity
    from g1_stream_linked import attribute_window
    n = len(work.moves)
    assert row['status'] == 'completed'
    adc = verify_input(row, job, n)
    result = check_row(row, job, json.loads(json.dumps(work.case)), work.moves, trace_hash)
    net, m = result['transport'], result['motion']
    assert result['rejected'] == 7 and (m['x'],m['y'],m['e']['net']) == (3072,0,384)
    assert net['binary'] == 18*n and net['comments'] == 0 and 0 < net['udrToCommitBacklog'] <= 126
    service = account(row, guard)
    rejected = controls(row, guard)
    assert service['internal'] == 3072-n and rejected == 6
    rejected_trace = controls_for_trace(row, job, n, guard)
    measured = windows(row, guard, job[3])
    mid = measured['middle']
    all_arms = measured['firstToLastRise']['anchor']
    assert all_arms['sameGenerationReturns'] == service['internal']
    for delta, count in mid['anchor']['wouldCross3000IfEarlierBy'].items():
        assert count == sum(measured[q]['anchor']['wouldCross3000IfEarlierBy'][delta]
                            for q in ('quarter2','quarter3'))
        assert count <= all_arms['wouldCross3000IfEarlierBy'][delta]
    # Cross-check the service ledger against disjoint observed costs
    # between the same two physical X edges (not the ACK-rate window).
    middle = service['middleWindow']
    assert middle['ticks'] == mid['observedTicks']
    costs = attribute_window(row['actualForeground'], row['actualCommands'], row['irqSpans'],
                             mid['firstCycle'], mid['lastCycle'])['exclusiveObservedCycles']
    assert all(v>=0 for v in costs.values()) and sum(costs.values())==mid['observedTicks']
    assert costs['irq']==middle['timer1Own']+middle['otherIrq']
    assert sum(costs.values())-costs['irq']==middle['foreground']
    mid['exclusiveCycles'] = costs
    assert abs(mid['observedMmPerS']-m['middle']/row['initialPlanner']['stepsPerMm'][0]) < 1e-10
    calls = Counter()
    q = {}
    for c in row['actualPlanner']['completedCalls']:
        calls[c['kind']] += c['ownBodyCycles']
        if c['kind'] == 'MotionPlanner::prepareCheckedMove(':
            assert c['line'] not in q
            q[c['line']] = c['countAtEntry']
    limits = []
    for line, act in enumerate(row['actualPlanner']['activations'][3:],1):
        assert act['generation'] == line
        if not limits or act['maximumRate'] != limits[-1]['maximumRate']:
            limits.append(dict(line=line, atPrepare=q[line], maximumRate=act['maximumRate']))
    return dict(adc=adc, base=result, armGuard=guard, arms=service, rejectedArmControls=rejected,
                rejectedTraceControls=rejected_trace, continuity=continuity(row,n), windows=measured, limits=limits,
                actualOverlap=all(mid[k] for k in ('rx','ack','publications','executed')),
                demandG1perS=job[3]*row['initialPlanner']['stepsPerMm'][0]/(3072//n),
                throughLastAckG1perS=net['accepted']/18, throughLastDispatchG1perS=net['dispatch']/18,
                wholeMmPerS=m['whole']/row['initialPlanner']['stepsPerMm'][0],
                meanExecutionCycles=sum(v['ownCycles'] for v in row['commandExecutionCosts'])/n,
                inclusiveBodyWithoutIrqsPerG1={k:v/n for k,v in sorted(calls.items())})


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.dont_write_bytecode = True
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--meter',type=Path,required=True)
    ap.add_argument('--archive',type=Path,required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--capture',type=Path)
    mode.add_argument('--out',type=Path)
    ap.add_argument('--evidence',type=Path)
    ap.add_argument('--sha256',help='expected capture hash')
    ap.add_argument('--guard',type=int,choices=(128,160),default=160)
    ap.add_argument('--board')
    ap.add_argument('--count',type=int,choices=COUNTS)
    ap.add_argument('--feed',type=int,choices=(60,75))
    ap.add_argument('--advance',choices=('off','on'))
    ap.add_argument('--offset',type=int)
    ap.add_argument('--finish',type=int)
    a=ap.parse_args()
    base=(a.meter/'tools/task0032').resolve()
    checker=digest(Path(__file__))
    src=sources(base)
    sys.path.insert(0,str(base))
    import g1_combined as run
    import g1_rx_credit
    assert Path(g1_rx_credit.__file__).resolve() == PRODUCER.resolve()
    from g1_rx_credit import make_work
    assert Path(run.__file__).resolve().parent == base
    assert digest(a.archive) == run.DIGEST
    opts=('board','count','feed','advance','offset','finish')
    if a.out:
        if not a.evidence or a.out.exists():
            ap.error('Supply --evidence and a fresh --out')
        cmd=[sys.executable,'-B',str(PRODUCER),'--meter',str(a.meter),'--archive',str(a.archive),
             '--evidence',str(a.evidence),'--out',str(a.out),'--guard',str(a.guard)]
        for opt in opts:
            if getattr(a,opt) is not None:
                cmd.extend(['--'+opt,str(getattr(a,opt))])
        subprocess.run(cmd,check=True,stdout=sys.stderr)
    raw=(a.capture or a.out).read_bytes()
    trace_hash=hashlib.sha256(raw).hexdigest()
    if a.sha256 is not None:
        assert trace_hash==a.sha256
    doc=json.loads(zlib.decompress(raw))
    assert src == doc['sources'] == sources(base)
    assert doc['archiveSha256']==run.DIGEST and doc['testedMerge']==run.SHA
    assert doc['releaseProof'] is False and doc['credit']==127
    w=doc['work']
    actual=dict(board=doc['board'],count=w['count'],feed=w['feed'],advance=doc['advance'],
                offset=w['start']-65536,finish=w['finishMs'])
    assert actual['count'] in COUNTS and actual['feed'] in (60,75)
    assert actual['board'] in run.BOARDS and actual['advance'] in ('on','off')
    for opt in opts:
        if getattr(a,opt) is not None:
            assert getattr(a,opt)==actual[opt],opt
    work=make_work(run,argparse.Namespace(**actual))
    assert doc['kind']==work.name and w==json.loads(json.dumps(work.case))
    board=actual['board']
    with zipfile.ZipFile(a.archive) as z:
        meta=json.loads(z.read('summary.json'))
        assert not meta['failures'] and meta['sha']==run.SHA
        elf=hashlib.sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
        assert elf==meta['targets'][board]['elf_sha256']==doc['elf']
    job=(board,work.name,actual['advance'],actual['feed'],actual['finish'],actual['offset'])
    assert 1 <= len(doc['rows']) <= 2
    rows=[audit(row,job,work,trace_hash,a.guard) for row in doc['rows']]
    assert src==sources(base) and checker==digest(Path(__file__))
    print(json.dumps(dict(job=job,producer=ORIGINAL,checker=checker,
                          archive=run.DIGEST,testedMerge=run.SHA,elf=elf,releaseProof=False,
                          captureSha256=trace_hash,observations=rows),indent=2))


if __name__=='__main__':
    main()
