#!/usr/bin/env python3
"""Private finite G1 diagnostic against an archive-bound 255-slot combined meter.

Run --self-test with a meter only to exercise frame construction and seam checks
without emulating the firmware. A linked run requires --archive, --evidence and
a fresh --out path for the compressed capture. No hardware or release claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zlib


def make_work(run, a):
    n = a.count
    w = run.Work(argparse.Namespace(start=65536+a.offset, credit=127, finish=a.finish,
                                    feed=a.feed, advance=a.advance, power=True, kind='track'))
    w.name = f'credit-{n}'
    w.moves = [(3072//n, 0, 384//n)]*n
    w.case.update(count=n, moves=w.moves)
    return w


def continuity(r, n):
    """Distinguish a stop with queued work from an empty queue, excluding endpoints."""
    p = r['actualPlanner']
    pub = p['publications']
    retired = [s for s in p['retirements'] if s['generation'] > 0]
    order = list(range(1, n+1))
    for seq in (pub, retired):
        assert [s['generation'] for s in seq] == order
    entry, exit_rate = {}, {}
    for rec in r['newGenerationEnergyBoundaries']['records']:
        for event in rec['activations']:
            g = event['generation']
            if g > 0:
                assert g not in entry and rec['after']['generation'] == g
                entry[g] = rec['after']['queuedRate']
        if rec['consumedSlots'] and rec['before']['profile']['remaining'] == 1:
            g = rec['consumedGeneration']
            if g > 0:
                assert g not in exit_rate and rec['before']['generation'] == g
                exit_rate[g] = rec['before']['clock']['peak']
    assert list(entry) == list(exit_rate) == order
    assert entry[1] == exit_rate[n] == 0
    stops, empty = [], {}
    for g, (ret, nxt) in enumerate(zip(retired, pub[1:]), 1):
        gap = nxt['cycle'] - ret['cycle']
        assert gap and (gap > 0) == (ret['countAfter'] == 0)
        if gap > 0:
            empty[g] = gap
        if not exit_rate[g] or not entry[g+1]:
            stops.append(g)
    return dict(emptyCyclesAfterLine=empty, zeroRateAfterLine=stops,
                noInternalStop=not empty and not stops)


def self_test(run):
    from usart_rx import UsartRx

    class Boot:
        def symget(self, key, size):
            assert (key, size) == ('Printer::feedrate', 4)
            return 0x41200000

        def symput(self, key, value, size):
            assert (key, size) == ('Printer::feedrate', 4)
            self.feed = value

    initial = dict(stepsPerMm=[run.f32(152.38), run.f32(152.38), 1280., 280.],
                   prefixEndpointXYZ=[1144, 1000, 1000], moveTargetFloats=[0.]*11,
                   extrusionPlannerFloats=[0.]*3)
    for count in (12, 24, 32, 48, 64, 96, 128):
        for feed in (60, 75):
            for advance in ('off', 'on'):
                w = make_work(run, argparse.Namespace(count=count, feed=feed,
                              advance=advance, finish=940, offset=0))
                boot = Boot()
                manifest, expected = w.manifest(initial, boot)
                assert boot.feed == {60: 0x42700000, 75: 0x42960000}[feed]
                assert len(expected) == len(manifest.frames) == count
                assert all(len(f) == 18 for f in manifest.frames)
                assert [sum(e['deltaSigned'][i] for e in expected) for i in range(4)] == [3072, 0, 0, 384]
                host = w.host(UsartRx([]), manifest.frames)
                assert not w.tail and host.outstanding == 126 and len(host.scheduled) == 7
    # Positive join, planned zero with work available, empty queue, terminal stop.
    p = dict(publications=[], retirements=[dict(generation=-1)])
    records = []
    r = dict(actualPlanner=p, newGenerationEnergyBoundaries=dict(records=records))
    for g, (at, remaining, rate, end) in enumerate(((1, 1, 0, 5), (5, 1, 5, 0),
                                                    (18, 0, 0, 0), (33, 0, 0, 0)), 1):
        p['publications'].append(dict(generation=g, cycle=at))
        p['retirements'].append(dict(generation=g, cycle=g*10, countAfter=remaining))
        records.append(dict(activations=[dict(generation=g)], consumedSlots=0,
                            after=dict(generation=g, queuedRate=rate)))
        before = dict(generation=g, profile=dict(remaining=1), clock=dict(peak=end))
        records.append(dict(activations=[], consumedSlots=1, consumedGeneration=g, before=before))
    assert continuity(r, 4) == dict(emptyCyclesAfterLine={3: 3}, zeroRateAfterLine=[2, 3],
                                    noInternalStop=False)
    p['retirements'][-2]['countAfter'] = 1
    try:
        continuity(r, 4)
    except AssertionError:
        pass
    else:
        raise AssertionError('inconsistent empty queue accepted')
    print('OK: 28 manifest/initial-credit cases + synthetic joins, queue gap, mutation. No AVR run.')


def describe(r, a, w, digest):
    from g1_combined_check import check_row
    job = (a.board, w.name, a.advance, a.feed, a.finish, a.offset)
    assert r['status'] == 'completed'
    verified = check_row(r, job, json.loads(json.dumps(w.case)), w.moves, digest)
    m, t, h = verified['motion'], verified['transport'], r['hostCredit']
    assert verified['rejected'] == 7 and (m['x'], m['y'], m['e']['net']) == (3072, 0, 384)
    assert t['binary'] == a.count*18 and t['comments'] == 0 and h['peakReservedBytes'] == 126
    assert 0 < t['udrToCommitBacklog'] <= 126
    ack = h['acknowledgements']
    for i, cmd in enumerate(h['commands']):
        assert cmd['queued'] == 0 if i < 7 else cmd['queued'] >= ack[i-7]['receivedAt']
    edges = [e['cycle'] for e in r['actualPlanner']['physicalXYZEdges']
             if e['generation'] > 0 and e['axis'] == 'X' and e['value']]
    start, end = edges[768], edges[2304]
    def overlap(seq, key):
        return sum(start <= e[key] < end for e in seq)
    scale = r['initialPlanner']['stepsPerMm'][0]
    summary = dict(continuity=continuity(r, a.count), feedMmPerS=a.feed,
                   requiredG1perS=a.feed*scale/(3072//a.count),
                   throughLastAckG1perS=t['accepted']/18,
                   throughLastDispatchG1perS=t['dispatch']/18,
                   middleMmPerS=m['middle']/scale, wholeMmPerS=m['whole']/scale,
                   middleRxBytes=overlap(r['actualRx']['byteReads'], 'complete'),
                   middleAcks=overlap(ack, 'receivedAt'),
                   middlePublications=overlap(r['actualPlanner']['publications'], 'cycle'),
                   afterFirstXRxBytes=sum(edges[0] <= b['complete'] < edges[-1]
                                         for b in r['actualRx']['byteReads']),
                   peakGapCycles=m['peakIntervalGap'], peakBacklog=t['udrToCommitBacklog'],
                   queuePeak=m['queuePeak'], heater=verified['heater'])
    if a.guard:
        from g1_queue_service import account, controls
        summary.update(internal=account(r, a.guard), rejected=controls(r, a.guard))
    return summary


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.dont_write_bytecode = True
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--meter', type=Path, required=True)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--count', type=int, choices=(12, 24, 32, 48, 64, 96, 128), default=96)
    ap.add_argument('--board', default='RF2000')
    ap.add_argument('--feed', type=int, choices=(60, 75), default=60)
    ap.add_argument('--advance', choices=('off', 'on'), default='on')
    ap.add_argument('--offset', type=int, default=0)
    ap.add_argument('--finish', type=int, default=940)
    ap.add_argument('--guard', type=int, choices=(128, 160))
    for name in ('archive', 'evidence', 'out'):
        ap.add_argument('--'+name, type=Path)
    a = ap.parse_args()
    base = (a.meter/'tools/task0032').resolve()
    sys.path.insert(0, str(base))
    import g1_combined as run
    assert Path(run.__file__).resolve().parent == base
    if a.self_test:
        return self_test(run)
    if not all((a.archive, a.evidence, a.out)):
        ap.error('Linked mode requires --archive, --evidence and --out')
    assert not a.out.exists() and a.board in run.BOARDS
    def sources():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__), *sorted(base.glob('*.py'))]}
    before = sources()
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest() == run.DIGEST
    mod, image, summary, irq, link, _ = run.load_inputs(a.evidence, a.archive, a.board)
    assert summary['sha'] == run.SHA and image.sizes['UsbSerial::rx_'] == 258
    w = make_work(run, a)
    def capture(tx):
        return dict(run.trial(mod, image, irq, link, w.name, tx, credit=127, workload=w),
                    status='completed')
    rows = run.replay_store_orders(capture)
    assert rows and sources() == before
    doc = dict(work=w.case, kind=w.name, board=a.board, advance=a.advance, credit=127,
               sources=before, testedMerge=run.SHA, archiveSha256=run.DIGEST, releaseProof=False,
               elf=summary['targets'][a.board]['elf_sha256'], rows=rows)
    data = zlib.compress(json.dumps(doc, separators=(',', ':')).encode(), 2)
    digest = hashlib.sha256(data).hexdigest()
    with a.out.open('xb') as f:
        f.write(data)
    checks = [describe(row, a, w, digest) for row in json.loads(zlib.decompress(data))['rows']]
    print(json.dumps(dict(captureSha256=digest, observations=checks), indent=2))


if __name__ == '__main__':
    main()
