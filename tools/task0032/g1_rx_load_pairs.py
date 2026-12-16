#!/usr/bin/env python3
r"""Compare all four powered 64 x (X8 E2), L20, feed 40 replays with #289.

Example (shell brace expansion):
  python3 -B g1_rx_load_pairs.py --reference-archive ci2909.zip \
    --reference-report delivery.json --reference j8-paired{4..7}.zip \
    --candidate-archive build.zip --candidate-report checks.zip \
    --candidate part{4..7}.zip > load-pairs.json

Use delivery.json or its ZIP for --candidate-report. Omit that option only
for the four single-case ZIPs containing their own checked JSON. Explicitly
pass --model-pwm159 for the B159 experiment on a B64 build (run 19).

Exit success checks trace identity, the one reversal, timing floors, the
Advance rule and step accounting. Pulse counts, lag and error distributions
are measurements for review. This script does not qualify a release.
"""
from argparse import ArgumentParser, RawDescriptionHelpFormatter
from bisect import bisect_left, bisect_right
from hashlib import sha256
from itertools import accumulate, groupby
import json
from pathlib import Path
import re
from zipfile import ZipFile
import zlib

BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
REFERENCE = ('b9137506e93b537b9f9953c8eebf504b9a688bee',
             '518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c')
REFERENCE_TRACES = dict(zip(BOARDS, (
    '7abef6ee64a58d194f0747daf3d15c0397d827cb5616a21ab6724f9db2cb5b85',
    'cba8391717a6bac8af1b9a77c5761a2e67ed0e25e4e8291077f16c7ec54f9288',
    'feab1251d6d988b9a92af7dda12d1fd72e96f095cd4e43579567735d55628a6b',
    '95a486a6629fbbd51b71531c709853d23de64347c83bc53a197f5f51cd51d91b')))
SOURCES = {
    'g1_combined.py': '602d822ab8c5171277e22bec88eac9c13b44154b0e575f14f676116263b3fb57',
    'g1_stream_linked.py': '839fecab5d341b63b66edee892f7d632529776f82e240d6e331ae9621ce7b98a',
    'mesh_host_credit.py': '03c8f22d2b2d2e47573516e03cfadf0a797529aa2032b63800186dc6b544856b',
    'mesh_powered.py': '0189c2391838721bf2d75c65835d97c61d1571ad58bd77f7868bc61111662338'}
WITNESS_METER = '0a48c6af93d78735eedb3cd4a9b1df5a75de0762d4e8d69f15bc406710f4e5a2'
WORK = dict(count=64, advanceMs=20, prefixSlots=48, prefixMaximumRate=2000, prefixJoinRate=2000,
            start=65536, finishMs=644, scopeMs=692, thermalPasses=6, eQuantum=1,
            feed=40, powered=True, moves=[[8, 0, 2]] * 64)
GAIN, Q, CLOCK = 327, 65536, 16_000_000


def digest(path):
    h = sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def names(z):
    files = z.namelist()
    assert len(files) == len(set(files)), ('duplicate ZIP member', z.filename)
    return files


def build(path, reference, model):
    archive = digest(path)
    with ZipFile(path) as z:
        names(z)
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and set(meta['targets']) == set(BOARDS)
        assert re.fullmatch('[0-9a-f]{40}', meta['sha'])
        if reference:
            assert (meta['sha'], archive) == REFERENCE, 'expected the #289 archive'
        elf, seeds = {}, set()
        for b in BOARDS:
            elf[b] = sha256(z.read(b + '/build/Repetier.ino.elf')).hexdigest()
            assert elf[b] == meta['targets'][b]['elf_sha256'], (path, b)
            source = z.read(b + '/build/sketch/FirmwareMain.cpp')
            seed, = re.findall(rb'(?m)^\s*OCR0B\s*=\s*(\d+)\s*;', source)
            seeds.add(int(seed))
    boot, = seeds
    assert boot in (64, 159) and (not model or boot == 64)
    return dict(testedMerge=meta['sha'], archiveSha256=archive, elf=elf,
                sourceOcr0B=boot, replayOcr0B=159 if model else boot)


def delivery(path, pin):
    if path.suffix == '.json':
        data = path.read_bytes()
    else:
        with ZipFile(path) as z:
            names(z)
            data = z.read('delivery.json')
    d = json.loads(data)
    assert d['releaseProof'] is False and d['testedMerge'] == pin['testedMerge']
    assert d['archiveSha256'] == pin['archiveSha256']
    assert d['observedRxLosses'] == d['observedProgressFaults'] == 0
    assert d['rejected'] == sum(r['rejected'] for r in d['rows']) == 748
    assert d['rejectedArmChanges'] == sum(r['rejectedInternal'] for r in d['rows']) == 648
    assert d['checkedArms'] == sum(r['ledger']['internal'] for r in d['rows']) == 274984
    assert len(d['rows']) == d['completed'] == 108
    assert len({r['uart']['job'] for r in d['rows']}) == 108
    assert all(r['status'] == 'completed' for r in d['rows'])
    return sha256(data).hexdigest(), d['rows']


def arrivals(raw, report, board):
    rx, host = raw['actualRx'], raw['hostCredit']
    wire, consumed = rx['byteReads'], raw['actualForeground']['rxCommittedReads']
    net = report['transport']
    assert not net['comments'] and not rx['lostByteIds']
    assert rx['dorEvents'] == rx['firmwareLossFlags'] == 0
    assert rx['softwareRingInitialBytes'] == rx['softwareRingRemainingBytes'] == 0
    assert rx['softwareRingNewBytes'] == rx['softwareRingConsumedBytes'] == 1152
    assert rx['maximumFifoOccupancy'] <= 2 and rx['fifo2Certificate']['sufficient']
    assert len(wire) == len(consumed) == rx['udrReads'] == rx['offeredFrames'] == net['binary'] == 1152
    assert host['limit'] == 127 and host['peakReservedBytes'] == 126
    assert len(host['commands']) == len(host['acknowledgements']) == 64
    assert wire[0]['start'] == WORK['start']
    assert all(b['start'] - a['start'] >= 640 for a, b in zip(wire, wire[1:]))
    for i, (w, u) in enumerate(zip(wire, consumed)):
        assert w['id'] == i and not w['status'] and w['complete'] == w['start'] + 616
        assert w['complete'] <= w['readAccess'] < w['readComplete'] <= u['cycle']
        assert u['index'] == i % 256 and u['value'] == w['value']
    ack = host['acknowledgements'][-1]['receivedAt'] - WORK['start']
    assert ack == net['ackCycles'] and net['accepted'] == len(wire) * CLOCK / ack
    commits = [u['cycle'] for u in consumed]
    assert all(a < b for a, b in zip(commits, commits[1:]))
    peak = max(i+1-bisect_left(commits, w['readComplete']) for i, w in enumerate(wire))
    assert 0 < peak == net['udrToCommitBacklog'] <= 126
    frame = sha256(bytes(w['value'] for w in wire)).hexdigest()
    assert frame == raw['inputFrameSha256'] == net['inputSha256']
    gap, i = min((b['complete'] - a['readComplete'], i)
                 for i, (a, b) in enumerate(zip(wire, wire[2:])))
    assert gap > 0 and report['uart'] == dict(job=board+'.load.on.40.z', board=board,
        status='completed', index=i, gap=gap, read=wire[i]['readComplete'], third=wire[i+2]['complete'])
    return frame, gap


def check_path(raw, report, board, seed):
    assert raw['inputs'] == WORK and raw['board'] == report['board'] == board
    assert raw['status'] == report['status'] == 'completed'
    assert raw['case'] == report['kind'] == 'load'
    assert (report['advance'], report['feed'], report['offset']) == ('on', 40, 0)
    assert (report['rejected'], report['rejectedInternal'], report['ledger']['internal']) == (7, 6, 448)
    assert report['heater']['passes'] == 6 and report['heater']['watchdogGuardCycles'] > 0
    per = raw['actualPeripherals']
    assert per['initialState']['timer0Counter'] == 0 and per['initialState']['timer0Ocr'] == [0, seed]
    assert [s['due'] for s in per['actualPwmServices']] == list(
        range(64 * (seed + 1), raw['elapsedCycles'] + 1, 4096))
    adc = per['adc']['completions']
    assert adc and all(r['value'] == 512 for r in adc)
    init, planner = raw['initialPlanner'], raw['actualPlanner']
    assert init['prefixEndpointXYZ'] == [1144, 1000, 1000]
    assert init['stepsPerMm'] == [152.3800048828125] * 2 + [1280, 256 if board == 'RF2000v2' else 280]
    assert init['extrusionIntervalTicks'] == (40 if board == 'RF2000v2' else 36)
    lines = planner['activations'][3:]
    assert len(lines) == 64
    for i, line in enumerate(lines, 1):
        assert line['generation'] == i and line['deltaSigned'] == [8, 0, 0, 2]
        assert line['leadGain'] == GAIN and line['primaryAxis'] == 0
    edges = [r for r in planner['physicalXYZEdges'] if r['generation'] > 0]
    assert len(edges) == 1024
    for i, edge in enumerate(edges):
        assert edge['axis'] == 'X' and edge['value'] == 1 - i % 2 and edge['sign'] == 1
        assert edge['generation'] == 1 + i // 16
    assert all(a['cycle'] < b['cycle'] for a, b in zip(edges, edges[1:]))
    motion = report['motion']
    assert motion['x'] == 512 and motion['y'] == 0 and not motion['stops']
    last = max(planner['retirements'][-1]['cycle'], raw['extrusion']['pulses'][-1]['fall'])
    assert motion['first'] == lines[0]['cycle'] and motion['last'] == last
    assert motion['whole'] == 512 * CLOCK / (last - motion['first'])
    return [e['cycle'] for e in edges[::2]]


def pulses(e, summary, interval):
    """Reconstruct physical pulses and both DIR writes from the compare services."""
    direction, dirs, steps = 0, [], []
    assert len(e['timer0']) == summary['services']
    assert all(a['end'] <= b['start'] for a, b in zip(e['timer0'], e['timer0'][1:]))
    for t in e['timer0']:
        assert t['direction'] == direction
        if t['alignment']:
            assert t['rise'] is None and t['start'] < t['directionWrite'] < t['end']
            direction = t['alignment']
            assert t['pending'] * direction > 0
            dirs.append(dict(cycle=t['directionWrite'], direction=direction))
        else:
            assert t['directionWrite'] is None
        if t['rise'] is None:
            assert t['fall'] is None and not t['stores']
        else:
            assert t['pending'] * direction > 0
            (stamp, delta), = t['stores']
            assert t['start'] < t['rise'] < stamp < t['fall'] < t['end'] and delta == -direction
            steps.append(dict(cycle=t['rise'], fall=t['fall'], sign=direction))
    assert dirs == e['alignments'] and steps == e['pulses']
    signs = [v['sign'] for v in steps]
    assert [d['direction'] for d in dirs] == [s for s, _ in groupby(signs)] == [1, -1], (
        'unexpected E direction sequence', dirs)
    assert signs.count(1) == summary['positive'] and signs.count(-1) == summary['negative']
    assert summary['net'] == summary['base'] == sum(signs) == e['signedPhysicalSteps'] == e['nominalSteps'] == 128
    assert summary['finalLead'] == e['finalLead'] == summary['finalPending'] == e['finalPending'] == 0
    assert min(t['fall'] - t['cycle'] for t in steps) == summary['minimumHigh'] >= 31
    assert min(b['cycle'] - a['cycle'] for a, b in zip(steps, steps[1:])) == summary['minimumRiseGap'] >= interval * 64
    return [t['cycle'] for t in steps], [0] + list(accumulate(signs))


def advance(raw, x, summary, rises, net):
    """Check each trackLead decision, including pending at the actual setter."""
    e = raw['extrusion']
    pub = e['publications']
    assert all(a['cycle'] < b['cycle'] for a, b in zip(pub, pub[1:]))
    base = [p['cycle'] for p in pub if p['kind'] == 'base']
    assert [bisect_left(x, c) for c in base] == list(range(0, 512, 4))
    assert all(p['kind'] == 'lead' or (p['kind'] == 'base' and p['delta'] == 1) for p in pub)
    pub_cycles = [p['cycle'] for p in pub]
    records = [r for r in raw['newGenerationEnergyBoundaries']['records'] if r['consumedSlots']]
    timers = {t['start']: t for t in e['timer1']}
    assert len(timers) == len(e['timer1']) and len(records) == len(x)
    lead, times, rates, leads, changes = 0, [], [], [], []
    for i, r in enumerate(records):
        t = timers[r['start']]
        ts = t['setterCycle']
        assert r['consumedSlots'] == 1 and r['start'] < x[i] < r['end']
        assert r['start'] < ts < r['end'] and (not i or records[i-1]['end'] <= r['start'])
        (old, pending, new), = t['setters']
        before, after = r['before'], r['after']
        assert old == lead and before['profile']['leadGain'] == GAIN
        assert before['profile']['remaining'] == 8 - i % 8
        assert before['generation'] == r['consumedGeneration'] == 1 + i // 8
        assert pending == bisect_left(base, ts) + old - net[bisect_left(rises, ts)]
        rate = after['queuedRate']
        # The all-X grid in this load has no handoff rate reset before its end.
        assert rate == before['clock']['peak']
        if i == 511:
            assert after['profile'] is None and rate == 0
        else:
            assert rate > 0 and after['profile']['leadGain'] == GAIN
        floor, frac = divmod(rate * GAIN, Q)
        lead = floor + int(frac != 0 and floor < old and pending <= 0)
        assert lead == new == t['leadAfter'], ('trackLead', i+1, rate, t)
        window = pub[bisect_left(pub_cycles, r['start']):bisect_left(pub_cycles, r['end'])]
        assert [(p['kind'], p['delta'], p['cycle'] < ts) for p in window] == (
            ([('base', 1, True)] if i % 4 == 0 else []) +
            ([('lead', lead-old, False)] if lead != old else []))
        if lead != old:
            changes.append(lead - old)
        executed = net[bisect_left(rises, r['end'])]
        assert executed + t['pendingAfter'] == bisect_left(base, r['end']) + lead, ('balance', i+1)
        times.append(ts)
        rates.append(rate)
        leads.append(lead)
    assert changes == [p['delta'] for p in pub if p['kind'] == 'lead']
    assert max(leads) == summary['maxLead'] and lead == 0
    # Cross-check the order and timing of actual publications independently
    # of the continuously valued reference used for the error integral.
    events = sorted([(p['cycle'], p['delta'], p['kind'] == 'lead') for p in pub]
                    + [(p['cycle'], -p['sign'], False) for p in e['pulses']])
    stamps = [t for t, _, _ in events]
    assert len(stamps) == len(set(stamps))
    debt = [0] + list(accumulate(d for _, d, _ in events))
    held = [0] + list(accumulate(d * is_lead for _, d, is_lead in events))
    assert max(map(abs, debt)) == e['maximumObservedPending'] == summary['maxPending']
    for t in e['timer1']:
        assert debt[bisect_left(stamps, t['start'])] == t['pendingBefore']
    for t in e['timer0']:
        k = bisect_left(stamps, t['start'])
        assert (debt[k], held[k]) == (t['pending'], t['lead'])
    return base, times, rates, leads, sum(map(abs, changes))


def tracking_error(start, times, rates, base, rises, net):
    """Half-open intervals. Apply all events at the left edge, in Q16 units."""
    begin, end = times[start-1], rises[-1]
    assert begin < end and times[-1] < end
    points = sorted(set(c for c in times + base + rises if begin <= c <= end))
    area = signed = peak = above = 0
    for a, b in zip(points, points[1:]):
        actual = net[bisect_right(rises, a)] - bisect_right(base, a)
        error = actual * Q - rates[bisect_right(times, a)-1] * GAIN
        area += abs(error) * (b-a)
        signed += error * (b-a)
        peak = max(peak, abs(error))
        if abs(error) > Q:
            above += b-a
    return dict(firstSetter=start, beginCycle=begin, endCycle=end, cycles=end-begin,
                absoluteStepCycles=area/Q, meanAbsoluteSteps=area/Q/(end-begin),
                meanSignedSteps=signed/Q/(end-begin), peakAbsoluteSteps=peak/Q, aboveOneCycles=above)


def observe(raw, report, board, seed):
    x = check_path(raw, report, board, seed)
    frame, gap = arrivals(raw, report, board)
    e, motion = raw['extrusion'], report['motion']
    m = motion['e']
    rises, net = pulses(e, m, raw['initialPlanner']['extrusionIntervalTicks'])
    base, times, rates, leads, variation = advance(raw, x, m, rises, net)
    # End of each physical X bin, just before the following X rise. The
    # last bin includes all four final correction pulses on the reference.
    by_x = [net[bisect_left(rises, c)] for c in x[1:]] + [net[-1]]
    tail = [dict(x=i+1, rate=rates[i], target=rates[i]*GAIN/Q, lead=leads[i],
                 baseAtSetter=bisect_left(base, times[i]), physicalAtBinEnd=by_x[i]) for i in range(499, 512)]
    reverse = [p['cycle'] for p in e['pulses'] if p['sign'] < 0]
    metrics = dict(wireSha256=frame, rxGapCycles=gap, motionStepsPerSecond=motion['whole'],
        pulseSummary=m, leadVariation=variation, setters=len(times), handoffs=64,
        maxQuantizationSteps=max(abs(l-r*GAIN/Q) for l,r in zip(leads, rates)),
        directionWrites=[dict(d, x=bisect_left(x, d['cycle'])) for d in e['alignments']],
        reverseAtX=[bisect_left(x, c) for c in reverse], reverseCycles=reverse,
        lastXrise=x[-1], lastEfall=e['pulses'][-1]['fall'], afterXcycles=e['pulses'][-1]['fall']-x[-1],
        tail=tail, txOrder=raw['actualTx'].get('emptyCompletionStore'),
        pathError=tracking_error(1, times, rates, base, rises, net),
        tailError=tracking_error(503, times, rates, base, rises, net))
    return metrics, by_x, leads


def pair(ref, candidate):
    a, x, lead_a = ref
    b, y, lead_b = candidate
    assert a['wireSha256'] == b['wireSha256']
    return dict(samePulseRuns=a['pulseSummary']['positive'] == b['pulseSummary']['positive'],
        sameReversePositions=a['reverseAtX'] == b['reverseAtX'],
        sameTailRates503to512=[v['rate'] for v in a['tail'][3:]] == [v['rate'] for v in b['tail'][3:]],
        maxLeadDifference=max(abs(u-v) for u, v in zip(lead_a, lead_b)),
        maxPhysicalDifference=max(abs(u-v) for u, v in zip(x, y)),
        maxAfterLead=max(abs((u-p) - (v-q)) for u, v, p, q in zip(x, y, lead_a, lead_b)),
        deltaAfterXcycles=b['afterXcycles'] - a['afterXcycles'])


def read_part(path, pin, checked, reference):
    with ZipFile(path) as z:
        name, = [n for n in names(z) if n.endswith('.load.on.40.z')]
        board = Path(name).name.split('.')[0]
        assert board in BOARDS and z.getinfo(name).file_size < 8 * 1024**2, path
        packed = z.read(name)
        if checked is None:
            assert name == board + '.load.on.40.z'
            data = z.read(name[:-1] + 'json')
            doc = json.loads(data)
            assert doc['releaseProof'] is False and doc['initialOcr0B'] == pin['replayOcr0B']
            assert doc['sha'] == pin['testedMerge'] and doc['archive'] == pin['archiveSha256']
            assert doc['elf'] == pin['elf'][board]
            report_hash, rows = sha256(data).hexdigest(), doc['rows']
            expected = {**SOURCES, 'g1_combined.py': WITNESS_METER}
        else:
            assert name == 'joint/' + board + '.load.on.40.z'
            report_hash, all_rows = checked
            rows = [r for r in all_rows if r['uart']['job'] == Path(name).name]
            assert len(rows) == 1
            expected = SOURCES
    trace = sha256(packed).hexdigest()
    assert 1 <= len(rows) <= 2 and all(r['captureSha256'] == trace for r in rows), path
    if reference:
        assert trace == REFERENCE_TRACES[board], path
    decoder = zlib.decompressobj()
    data = decoder.decompress(packed, 24 * 1024**2)
    assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail, path
    doc = json.loads(data)
    del data
    assert doc['sources'] == expected and doc['work'] == WORK
    assert doc['releaseProof'] is False and doc['testedMerge'] == pin['testedMerge']
    assert doc['archiveSha256'] == pin['archiveSha256'] and doc['elf'] == pin['elf'][board]
    assert (doc['board'], doc['kind'], doc['advance'], doc['credit']) == (board, 'load', 'on', 127)
    assert len(doc['rows']) == len(rows)
    results = [observe(raw, report, board, pin['replayOcr0B']) for raw, report in zip(doc['rows'], rows)]
    orders = [r[0]['txOrder'] for r in results]
    if len(orders) == 1:
        assert orders == [None]
    else:
        assert [t['order'] for t in orders] == ['complete-before-store', 'store-before-complete']
        assert orders[0] == dict(orders[1], order=orders[0]['order'])
    return board, dict(partSha256=digest(path), member=name, captureSha256=trace,
                       reportSha256=report_hash, sources=expected), results


def collect(pin, report, paths, reference=False):
    checked = delivery(report, pin) if report else None
    parts, observations = {}, {}
    for path in paths:
        try:
            board, part, results = read_part(path, pin, checked, reference)
        except (AssertionError, KeyError, ValueError, zlib.error) as error:
            raise ValueError(f"Invalid load/40 evidence in {path}") from error
        assert board not in parts, ('duplicate board', board)
        parts[board], observations[board] = part, results
    assert set(parts) == set(BOARDS)
    return dict(pin, parts=parts), observations


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    for name in ('reference', 'candidate'):
        parser.add_argument('--'+name+'-archive', type=Path, required=True, help='firmware build ZIP')
        parser.add_argument('--'+name+'-report', type=Path, required=name == 'reference',
                            help='delivery.json or ZIP with delivery.json')
        parser.add_argument('--'+name, type=Path, nargs=4, required=True, metavar='PART',
                            help='four ZIPs with one load.on.40.z each')
    parser.add_argument('--model-pwm159', action='store_true',
                        help='explicitly allow candidate B159 modeled on B64 firmware')
    args = parser.parse_args()
    ref = build(args.reference_archive, True, False)
    cand = build(args.candidate_archive, False, args.model_pwm159)
    reference, baseline = collect(ref, args.reference_report, args.reference, True)
    candidate, trial = collect(cand, args.candidate_report, args.candidate)
    boards = {}
    for b in BOARDS:
        old, = baseline[b]
        boards[b] = dict(reference=old[0], candidate=[r[0] for r in trial[b]],
                         pairs=[pair(old, r) for r in trial[b]])
    result = dict(reference=reference, candidate=candidate, boards=boards,
        work=WORK, clockHz=CLOCK, gainQ16=GAIN, modelOnlyPwmOverride=args.model_pwm159,
        errorDefinition='Signed physical E rises minus published base minus last setter rate * 327/65536. '
                        'Time weighted from the indicated setter until the final E rise.',
        scope='Four linked AVR load/40 samples per variant. No physical pressure measurement.',
        releaseProof=False)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
