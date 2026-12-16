#!/usr/bin/env python3
"""Compare the 21 checked, credit-paced G1 captures against #289, without emulation.

Supply OUTPUTS, --archive BUILD.zip, --experiments with the #289 arrivals
and double directories, and --rxdata with density, density75 and ab2909.
See reference() for the historical file names. Redirect stdout to JSON.
The compact table goes to stderr. OUTPUTS can contain several unpacked parts.
Missing or empty receipts are reported as pending only with --partial. Bad data
always fails. --require-same-e requires all 21 starts, identical base-step
positions, signed pulse sequence and direction sequence for every order
combination. Each TX order reports audit.pathError from the first setter to
the final E rise, in steps and CPU cycles. audit.afterXcycles runs from the
last X rise to the last E fall. No release qualification.
"""
import argparse
from bisect import bisect_left
from hashlib import sha256
from itertools import groupby, product
import json
from math import isclose
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
import sys
from zipfile import ZipFile
import zlib

from g1_rx_tracking import Q, tracking_error

GAIN = 163
CLOCK = 16_000_000
SCALE = 152.3800048828125  # binary32 152.38
STARTS = (0, 320, 2048, 8000, 12000, 16000)
SERIES = [('RF2000', 128, 75), ('RF2000', 96, 60), ('RF2000v2', 96, 60)]
JOBS = [(b, n, f, t) for b, n, f in SERIES for t in STARTS] + [
    ('RF2000', 12, 60, 0), ('RF2000', 48, 60, 0), ('RF2000', 256, 75, 320)]
REFERENCE = dict(
    testedMerge='b9137506e93b537b9f9953c8eebf504b9a688bee',
    archive='518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c',
    elf={'RF2000': 'e2a9a1f6ec846b122144ef817644043a3abae66e0488afbe82d68d6af3ff1dd2',
         'RF2000v2': '4d12c457f6185d1cf57e65114e62cca488de47b441271f7929e42db1c26f9a86'})
METERS = {
    'short': ('0c2a7a314a4fe7f75dd23fd8856748cd866f525d529837221abe1039f4366aac',
              '497a2ee90694bc4191a9e8f7fba00438a26309f1b1fbe9c732aca69d50d21831'),
    'long': ('6972368e78c63639d5402e79fbf763ed75094a094e46b2da16971c9a98d7d926',
             '7cd64af321b6e621aafcd59d2617218d6999d85ddd2859689a5b96eaf49e33d1'),
    'legacy': ('d8f1dac1adfe3ba304f5374866ced5d78addc935061adb7143409b538fc29111',
               'fec43cfdd32b41d22f3b48da509fcac2e4eca47d5714cd25914d1ea306d1a07f')}


def candidate_pin(archive):
    digest = sha256()
    with archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures']
        elf = {b: sha256(z.read(b + '/build/Repetier.ino.elf')).hexdigest() for b in REFERENCE['elf']}
        assert all(meta['targets'][b]['elf_sha256'] == h for b, h in elf.items())
    return dict(testedMerge=meta['sha'], archive=digest.hexdigest(), elf=elf)


def reference(args, key):
    b, n, f, t = key
    if n == 256:
        return args.experiments / 'double/reference-320.json'
    if t:
        prefix = 'v2-' if b.endswith('v2') else ''
        return args.experiments / 'arrivals' / f'{prefix}reference-{n}-{f}-{t}.json'
    group = 'ab2909' if b.endswith('v2') else 'density75' if f == 75 else 'density'
    return args.rxdata / group / f'{b}-{n}-on.json'


def rx_metrics(raw, net, n, start):
    rx = raw['actualRx']
    wire = rx['byteReads']
    consumed = raw['actualForeground']['rxCommittedReads']
    assert rx['offeredFrames'] == rx['udrReads'] == len(wire) == len(consumed) == net['binary'] == 18*n
    assert not net['comments'] and not rx['lostByteIds'] and rx['dorEvents'] == rx['firmwareLossFlags'] == 0
    assert rx['softwareRingRemainingBytes'] == rx['softwareRingInitialBytes'] == 0
    assert rx['fifo2Certificate']['sufficient'] and rx['maximumFifoOccupancy'] <= 2
    assert wire[0]['start'] == start and all(b['start']-a['start'] >= 640 for a,b in zip(wire,wire[1:]))
    for i, (b,u) in enumerate(zip(wire, consumed)):
        assert b['id'] == i and b['status'] == 0 and b['complete'] == b['start'] + 616
        assert b['complete'] <= b['readAccess'] < b['readComplete'] <= u['cycle']
        assert u['value'] == b['value'] and u['index'] == i % 256
    digest = sha256(bytes(b['value'] for b in wire)).hexdigest()
    assert digest == raw['inputFrameSha256'] == net['inputSha256']
    h = raw['hostCredit']
    assert h['limit'] == 127 and h['peakReservedBytes'] == 126
    assert len(h['commands']) == len(h['acknowledgements']) == n
    span = h['acknowledgements'][-1]['receivedAt'] - start
    assert span == net['ackCycles'] and net['accepted'] == len(wire)*CLOCK/span
    # Match the checked UDR-to-parser metric, including the short ISR handoff.
    times = [u['cycle'] for u in consumed]
    assert all(a < b for a,b in zip(times,times[1:]))
    peak = max(i+1-bisect_left(times,b['readComplete']) for i,b in enumerate(wire))
    assert 0 < peak == net['udrToCommitBacklog'] <= 126
    # Use the actual third byte. Pauses between commands can exceed two frame times.
    gaps = [b['complete']-a['readComplete'] for a,b in zip(wire,wire[2:])]
    gap = min(gaps)
    assert gap > 0
    return dict(wire=digest, ackG1s=n*CLOCK/span, rxMin=gap, rxPeak=peak,
                rxIndices=[i for i,v in enumerate(gaps) if v == gap])


def verify_advance(raw, rises):
    """Check the actual setter, physical E balance and Advance at every slot.

    The credited fixtures keep L20 and gain 163 through the entire path.
    Last slots use the handoff rate, including the zero rate after the path.
    """
    e = raw['extrusion']
    timers = {t['start']: t for t in e['timer1']}
    assert len(timers) == len(e['timer1'])
    pulses = e['pulses']
    physical = [p['cycle'] for p in pulses]
    counts = [0]
    for p in pulses:
        counts.append(counts[-1] + p['sign'])
    base = [p['cycle'] for p in e['publications'] if p['kind'] == 'base']
    assert all(a < b for a,b in zip(base,base[1:]))
    total = [0] * (len(rises) + 1)
    for p in pulses:
        total[bisect_left(rises,p['cycle'])] += p['sign']
    for i in range(1,len(total)):
        total[i] += total[i-1]
    leads, changes, times, rates = [], [], [], []
    handoffs = 0
    lead = 0
    for r in raw['newGenerationEnergyBoundaries']['records']:
        if not r['consumedSlots']:
            continue
        assert r['consumedSlots'] == 1 and r['start'] < rises[len(leads)] < r['end']
        t = timers[r['start']]
        (old, pending, new), = t['setters']
        before, after = r['before'], r['after']
        assert old == lead and before['profile']['leadGain'] == GAIN
        rate = after['queuedRate']
        if before['profile']['remaining'] == 1:
            handoffs += 1
            if after['profile'] is None:
                assert rate == 0 and len(leads)+1 == len(rises)
            else:
                assert after['profile']['leadGain'] == GAIN
        else:
            assert rate == before['clock']['peak']
        floor, rem = divmod(rate * GAIN, Q)
        ceiling = floor + int(rem != 0 and pending <= 0)
        lead = min(ceiling, max(floor, old))
        assert lead == new == t['leadAfter']
        if lead != old:
            changes.append(lead - old)
        leads.append(lead)
        assert r['start'] < t['setterCycle'] < r['end']
        times.append(t['setterCycle'])
        rates.append(rate)
        executed = counts[bisect_left(physical, r['end'])]
        assert executed + t['pendingAfter'] == bisect_left(base, r['end']) + lead
    assert len(leads) == len(rises) and lead == 0
    assert changes == [p['delta'] for p in e['publications'] if p['kind'] == 'lead']
    assert len(base) == len(rises)//8
    error = tracking_error(1, times, rates, base, physical, counts, gain=GAIN, leads=leads)
    # One scalar summary per trace, shared by every TX order pairing.
    for k in ('firstSetter', 'beginCycle', 'endCycle', 'absoluteStepCycles'):
        del error[k]
    return dict(handoffs=handoffs, inner=len(leads)-handoffs, leadVariation=sum(map(abs,changes)),
                pathError=error, afterXcycles=pulses[-1]['fall']-rises[-1],
                baseAtX=[bisect_left(rises,b) for b in base], byX=total, leadByX=leads)


def extrusion(raw, summary, rises, interval):
    e = raw['extrusion']
    pulses = e['pulses']
    signs = [p['sign'] for p in pulses]
    assert set(signs) <= {-1,1}
    assert signs.count(1) == summary['positive'] and signs.count(-1) == summary['negative']
    assert sum(signs) == e['signedPhysicalSteps'] == e['nominalSteps'] == len(rises)//8
    assert summary['base'] == summary['net'] == sum(signs)
    assert summary['finalPending'] == e['finalPending'] == summary['finalLead'] == e['finalLead'] == 0
    assert 0 < summary['maxPending'] == e['maximumObservedPending']
    lead = base = maximum = 0
    for event in e['publications']:
        if event['kind'] == 'base':
            assert event['delta'] == 1
            base += 1
        else:
            assert event['kind'] == 'lead'
            lead += event['delta']
            assert lead >= 0
            maximum = max(maximum, lead)
    assert lead == 0 and base == sum(signs) and maximum == summary['maxLead'] > 0
    assert min(p['fall']-p['cycle'] for p in pulses) == summary['minimumHigh'] >= 31
    assert min(b['cycle']-a['cycle'] for a,b in zip(pulses,pulses[1:])) == summary['minimumRiseGap'] >= interval*64
    reverse = [p['cycle'] for p in pulses if p['sign'] < 0]
    positions = [bisect_left(rises,c) for c in reverse]
    dirs = [v['direction'] for v in e['alignments']]
    assert dirs == [v['alignment'] for v in e['timer0'] if v['alignment']]
    return dict(advance=summary, audit=verify_advance(raw, rises), reverseAtX=positions, directions=dirs,
                pulseRuns=[[sign,len(list(group))] for sign,group in groupby(signs)],
                reverseCycles=reverse,
                reverseFromPriorX=[c-rises[i-1] if i else None for c,i in zip(reverse,positions)],
                reverseFromNextX=[c-rises[i] if i<len(rises) else None for c,i in zip(reverse,positions)])


def motion_variation(x, width=24):
    """Total absolute change over whole X intervals, every offset once.

    No extrapolated end interval. Only compare like lengths. Keep the
    established middle-half metric separately for historical comparisons.
    """
    assert len(x) > 3*width and all(a < b for a,b in zip(x,x[1:]))
    totals = []
    for start in range(width):
        speed = [width*CLOCK/SCALE/(x[k+width]-x[k])
                 for k in range(start,len(x)-width,width)]
        totals.append(sum(abs(a-b) for a,b in zip(speed,speed[1:])))
    return dict(first=totals[0], minimum=min(totals), maximum=max(totals),
                mean=sum(totals)/len(totals))


def observation(raw, obs, work, job, digest, pwm_start, spacing=4096):
    b, kind, advance, feed, finish, offset = job
    n = work['count']
    size = 6144 if n == 256 else 3072
    base = obs['base']
    assert [base[k] for k in ('board','kind','advance','feed','offset')] == [b,kind,advance,feed,offset]
    assert raw['board'] == b and raw['case'] == kind and raw['inputs'] == work
    assert base['status'] == raw['status'] == 'completed' and base['captureSha256'] == digest
    assert (base['rejected'],obs['rejectedArmControls'],obs['rejectedTraceControls']) == (7,6,5)
    assert obs['armGuard'] == 160 and obs['adc'] == 'fixed'
    assert obs['continuity'] == dict(noInternalStop=True,zeroRateAfterLine=[],emptyCyclesAfterLine={})
    assert base['heater']['passes'] == work['thermalPasses'] and base['heater']['watchdogGuardCycles'] > 0
    peripherals = raw['actualPeripherals']
    adc = peripherals['adc']['completions']
    assert adc and all(v['value'] == 512 for v in adc) and peripherals['initialState']['timer0Ocr'] == [0,pwm_start]
    assert [v['due'] for v in peripherals['actualPwmServices']] == list(
        range(64*(pwm_start+1),raw['elapsedCycles']+1,spacing))
    initial = raw['initialPlanner']
    assert initial['prefixEndpointXYZ'] == [1144,1000,1000]
    assert initial['stepsPerMm'] == [SCALE,SCALE,1280,256 if b.endswith('v2') else 280]
    interval = initial['extrusionIntervalTicks']
    assert interval == (40 if b.endswith('v2') else 36)
    planner = raw['actualPlanner']
    lines = planner['activations'][3:]
    assert len(lines) == n
    for i, line in enumerate(lines,1):
        assert line['generation'] == i and line['deltaSigned'] == [size//n,0,0,size//8//n]
        assert line['leadGain'] == GAIN and line['primaryAxis'] == 0
    m = base['motion']
    assert not m['stops'] and m['y'] == 0
    edges = [e for e in planner['physicalXYZEdges'] if e['generation'] > 0]
    assert len(edges) == 2*size
    for i,e in enumerate(edges):
        assert e['axis'] == 'X' and e['sign'] == 1 and e['value'] == 1-i%2
        assert e['generation'] == 1+i//(2*size//n)
    x = [e['cycle'] for e in edges[::2]]
    assert size == len(x) == m['x'] and all(a < b for a,b in zip(x,x[1:]))
    first, last = lines[0]['cycle'], max(planner['retirements'][-1]['cycle'],raw['extrusion']['pulses'][-1]['fall'])
    assert m['first'] == first <= x[0] < x[-1] <= last == m['last']
    i, j = size//4, 3*size//4
    mid = obs['windows']['middle']
    assert (mid['firstCycle'],mid['lastCycle'],mid['observedTicks']) == (x[i],x[j],x[j]-x[i])
    whole = size*CLOCK/SCALE/(last-first)
    middle = (j-i)*CLOCK/SCALE/(x[j]-x[i])
    assert isclose(whole, obs['wholeMmPerS'],rel_tol=1e-12)
    assert isclose(middle, mid['observedMmPerS'],rel_tol=1e-12)
    v = [24*CLOCK/SCALE/(x[k+24]-x[k]) for k in range(i,j,24)]
    result = rx_metrics(raw, base['transport'], n, work['start'])
    assert isclose(result['ackG1s'], obs['throughLastAckG1perS'],rel_tol=1e-12)
    result.update(extrusion(raw, m['e'], x, interval))
    return dict(result, txOrder=raw['actualTx'].get('emptyCompletionStore'), x=size,
                whole=whole, middle=middle, wholeCycles=last-first, middleCycles=x[j]-x[i],
                windows24=len(v), low24=min(v), high24=max(v), fullVariation24=motion_variation(x),
                variation24=sum(abs(a-b) for a,b in zip(v,v[1:])), watchdogGuard=base['heater']['watchdogGuardCycles'])


def read(path, key, pin, pwm_start=64):
    b, n, f, t = key
    receipt = json.loads(path.read_bytes())
    finish = 1740 if n == 256 else 940
    job = [b,f'credit-{n}','on',f,finish,t]
    assert receipt['job'] == job, (path, receipt['job'], job)
    meter = 'long' if n == 256 else 'short'
    if pin == REFERENCE and key == ('RF2000v2',96,60,0):
        meter = 'legacy'
    assert (receipt['producer'],receipt['checker']) == METERS[meter]
    data = path.with_suffix('.z').read_bytes()
    digest = sha256(data).hexdigest()
    assert digest == receipt['captureSha256'], path
    # Both TX orders of a 256-line case can exceed 100 MiB of compact
    # JSON. Keep the authenticated bytes, decode only one trace at a time.
    # The pinned producer serializes the rows array as its last member.
    count = len(receipt['observations'])
    assert count in (1,2)
    if count == 2:
        payload = zlib.decompress(data).decode('utf-8')
        marker = ',"rows":['
        start = payload.index(marker)
        doc = json.loads(payload[:start] + '}')
        assert 'rows' not in doc
        cursor = start + len(marker)
    else:
        doc = json.loads(zlib.decompress(data))
        assert len(doc['rows']) == 1
    assert doc['releaseProof'] is receipt['releaseProof'] is False
    assert doc['sources']['g1_rx_credit.py'] == receipt['producer']
    assert doc['archiveSha256'] == receipt['archive'] == pin['archive'], path
    assert doc['testedMerge'] == receipt['testedMerge'] == pin['testedMerge']
    assert doc['elf'] == receipt['elf'] == pin['elf'][b]
    assert [doc['board'],doc['kind'],doc['advance'],doc['credit']] == [b,job[1],'on',127]
    size = 6144 if n == 256 else 3072
    work = doc['work']
    assert work == dict(count=n,advanceMs=20,prefixSlots=48,prefixMaximumRate=2000,prefixJoinRate=2000,
                        start=65536+t,finishMs=finish,scopeMs=finish+48,thermalPasses=finish//100,
                        eQuantum=1,feed=f,powered=True,moves=[[size//n,0,size//8//n]]*n), path
    spacing = 8192 if pin['testedMerge'] == '9642411f778642e7acfd06e1a8ef1dc1085f72c0' else 4096
    rows = []
    for i, obs in enumerate(receipt['observations']):
        if count == 2:
            if i:
                assert payload[cursor] == ','
                cursor += 1
            raw, cursor = json.JSONDecoder().raw_decode(payload,cursor)
        else:
            raw = doc['rows'][0]
        rows.append(observation(raw,obs,work,job,digest,pwm_start,spacing))
        del raw
    if count == 2:
        assert payload[cursor:] == ']}'
    ties = [r['txOrder'] for r in rows]
    if len(rows) == 1:
        assert ties == [None]
    else:
        assert [x['order'] for x in ties] == ['complete-before-store','store-before-complete']
        assert ties[0] == dict(ties[1],order=ties[0]['order'])
    return dict(capture=digest, rows=rows)


METRICS = ('ackG1s','whole','middle','low24','high24','variation24','rxMin','rxPeak')


def compare(key, old, new):
    pairs = []
    for (i,a),(j,b) in product(enumerate(old['rows']),enumerate(new['rows'])):
        assert a['wire'] == b['wire'], key
        delta = {m:b[m]-a[m] for m in METRICS}
        same_e = (a['directions'],a['pulseRuns']) == (b['directions'],b['pulseRuns'])
        same_x = a['reverseAtX'] == b['reverseAtX']
        x, y = a['audit'], b['audit']
        assert x['handoffs'] == y['handoffs'] == key[1]
        diff = [v-u for u,v in zip(x['byX'],y['byX'],strict=True)]
        dlead = [v-u for u,v in zip(x['leadByX'],y['leadByX'],strict=True)]
        pairs.append(dict(sameBasePositions=x['baseAtX'] == y['baseAtX'],
                          maxNetEDifference=max(map(abs,diff)),
                          maxAfterLead=max(abs(u-v) for u,v in zip(diff[1:],dlead,strict=True)),
                          reference=i,candidate=j,delta=delta,sameDirectionsAndPulses=same_e,
                          sameReversePositions=same_x))
        fields = [f"{a[k]:.2f}/{b[k]:.2f}" for k in METRICS[:-2]]
        fields += [f"{a[k]}/{b[k]}" for k in METRICS[-2:]]
        print(f'{key[0]:10} {key[1]:3} {key[2]} {key[3]:5} {i}/{j}', *fields,
              'same' if same_e and same_x else 'SHIFT' if same_e else 'E-CHANGE', file=sys.stderr)
        if not (same_e and same_x):
            for r in (a,b):
                print('  E',r['pulseRuns'],'DIR',r['directions'],'reverse X',r['reverseAtX'],file=sys.stderr)
    for img in (old,new):
        for row in img['rows']:
            for k in ('baseAtX','byX','leadByX'):
                del row['audit'][k]
    return dict(key=key,reference=old,candidate=new,pairs=pairs)


def summarize(key, jobs):
    # Every start counts exactly once, even if a TX tie gives several outcomes.
    summary = {}
    for m in METRICS:
        def bounds(samples):
            return [mean(fn(values) for values in samples) for fn in (min,max)]
        a,b = ([[row[m] for row in case[side]['rows']] for case in jobs] for side in ('reference','candidate'))
        d = [[pair['delta'][m] for pair in case['pairs']] for case in jobs]
        summary[m] = dict(reference=bounds(a),candidate=bounds(b),delta=bounds(d),
                          positive=sum(min(v)>0 for v in d),negative=sum(max(v)<0 for v in d))
        if m in ('rxMin','rxPeak'):
            extreme = min if m == 'rxMin' else max
            summary[m]['extreme'] = [extreme(map(extreme,values)) for values in (a,b)]
    def fmt(m):
        def span(vals):
            return '..'.join(dict.fromkeys(f'{x:.3f}' for x in vals))
        return span(summary[m]['reference']) + '/' + span(summary[m]['candidate'])
    print(f'{key[0]:10} {key[1]:3} {key[2]} n={len(jobs)} means',
          *(fmt(m) for m in METRICS[:-2]),'extremes',summary['rxMin']['extreme'],summary['rxPeak']['extreme'],
          file=sys.stderr)
    return dict(key=key,starts=len(jobs),metrics=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs',type=Path)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--experiments',type=Path,required=True)
    parser.add_argument('--rxdata',type=Path,required=True)
    parser.add_argument('--long',type=Path,help='separate 256-line JSON receipt, e.g. double/projecteq-320.json')
    parser.add_argument('--candidate-pwm-start',type=int,choices=(64,159),default=64)
    parser.add_argument('--partial',action='store_true')
    parser.add_argument('--require-same-e',action='store_true')
    args = parser.parse_args()
    if args.partial and args.require_same_e:
        parser.error('The E check requires all starts')
    candidate = candidate_pin(args.archive)
    names = {f'{b}-{n}-{f}-{t}.json':(b,n,f,t) for b,n,f,t in JOBS}
    ready = {}
    for path in args.outputs.rglob('RF2000*.json'):
        if path.name in names:
            key = names[path.name]
            assert key not in ready, ('duplicate',key)
            ready[key] = path
    if args.long:
        assert JOBS[-1] not in ready
        ready[JOBS[-1]] = args.long
    pending = [k for k in JOBS if k not in ready or not ready[k].stat().st_size]
    if pending and not args.partial:
        parser.error(f'missing or empty receipts: {pending}')
    if len(pending) == len(JOBS):
        parser.error('no finished captures')
    print(f'{len(JOBS)-len(pending)}/21 starts, #289/candidate {candidate["testedMerge"]}',file=sys.stderr)
    print('board       G1 feed start TX   ACK G1/s    whole     middle     low24      high24    variation24  RXmin peak E',file=sys.stderr)
    cases = []
    # A worker terminated while decoding a large capture must fail this
    # comparison instead of leaving an unclaimed Pool result pending.
    with ProcessPoolExecutor(max_workers=1, max_tasks_per_child=1) as pool:
        for key in JOBS:
            if key in pending:
                continue
            old = pool.submit(read, reference(args,key), key, REFERENCE).result()
            new = pool.submit(read, ready[key], key, candidate, args.candidate_pwm_start).result()
            cases.append(compare(key,old,new))
    groups = [summarize(key,list(seq)) for key,seq in groupby(cases,lambda c:c['key'][:3])]
    report = dict(reference=REFERENCE,candidate=candidate,candidatePwmStart=args.candidate_pwm_start,releaseProof=False,complete=not pending,
                  pending=pending,starts=len(cases),comparisons=sum(len(c['pairs']) for c in cases),
                  groups=groups,cases=cases)
    changed = [dict(key=c['key'], reference=p['reference'], candidate=p['candidate'])
               for c in cases for p in c['pairs']
               if not (p['sameDirectionsAndPulses'] and p['sameBasePositions'])]
    report['eChanges'] = changed
    print(json.dumps(report,allow_nan=False,indent=2),flush=True)
    if args.require_same_e and changed:
        raise SystemExit(f'E baseline mismatch: {changed}')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
