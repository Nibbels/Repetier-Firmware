"""Resume the two fixed held-reverse streams with one or five more real G1s.

Run from the diagnostic checkout with evidence directory, ZIP, board and
34 or 38 as arguments. The gap belongs to the transmitter. No drain,
clock change, RAM edit, injected slot or restart at the handoff.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / d) for d in ('task0032', 'task0032-planner', 'task0032-point5')]
import g1_stream_linked as stream
import late_frontier as lf
from nested_e_linked import OUTPUT
from warmup_observer import observe_warmups, WarmQueue

START = 8000000
BASE = '67dfd05ec956c7ec7939debe17346897646fde0e'
DIGEST = '7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52'
X44, V2 = 'RF2000-X44', 'RF2000v2'
ELF = {X44: 'b0d264367b8022de6dd4062f49a91d51010dfeab787e6ae01941549e2db35a2c',
       V2: '307fb4dddddd747b9255afe6da20fd202e53be3b5aa36f7a0d34c21b96008806'}
PREFIX = {X44: 'd1dc03de7024d89fd3fd1a18c32aaec4da8004718a8fc9028cc5ae1f900f1b28',
          V2: '4eec1978f0a38e5b38b67002e4f95cf541287a4f4818d9d1f6194d81b87197d4'}
# Initial reverse publication, first resumed base, peak absolute balance,
# longest |balance| >= 2, delay from queue empty to last rise, concurrent Z rises.
EXPECTED = {
    (X44, 34): (7215528, 8521110, 6, 13565, 16051, 1),
    (X44, 38): (7215528, 8537114, 6, 13512, 16048, 0),
    (V2, 34):  (7042416, 8526064, 6, 14855, 17544, 0),
    (V2, 38):  (7042416, 8544062, 7, 17977, 20643, 0),
}


def measure(e, p, initial):
    # Signed demand including lead, minus STEP rises. Never identify a
    # reversal with a FIFO service. Count half-open spans [start, end).
    events = sorted([(v['cycle'], v['delta'], v['kind']) for v in e['publications']] +
                    [(v['cycle'], -v['sign'], 'pulse') for v in e['pulses']])
    assert len({v[0] for v in events}) == len(events)
    pending = lead = peak = net = base = extra = 0
    opened = first = previous = None
    spans = []
    for stamp, delta, kind in events:
        if stamp >= START and first is None:
            assert (base, extra, net) == initial and (pending, lead) == (-1, 0)
            assert previous[1:] == (-1, 'lead') and (delta, kind) == (1, 'base')
            held, first = previous[0], stamp
        if kind == 'pulse':
            assert abs(delta) == 1 and pending * delta < 0
            net -= delta
        elif kind == 'lead':
            lead += delta
        elif kind == 'ecmp':
            extra += delta
        else:
            assert kind == 'base'
            base += delta
        pending += delta
        assert base + extra == net + pending - lead
        peak = max(peak, abs(pending))
        if abs(pending) >= 2 and opened is None:
            opened = stamp
        if abs(pending) < 2 and opened is not None:
            spans.append((opened, stamp))
            opened = None
        previous = stamp, delta, kind
    assert opened is None and first is not None
    assert peak == e['maximumObservedPending']
    assert pending == lead == e['finalPending'] == e['finalLead'] == 0
    assert base == e['nominalSteps'] and extra == 4 and net == e['signedPhysicalSteps']
    xyz = [v for v in p['physicalXYZEdges'] if v['value']]
    assert not any(v['axis'] == 'X' and held <= v['cycle'] < first for v in xyz)
    concurrent = [v['axis'] for v in xyz if any(a <= v['cycle'] < b for a, b in spans)]
    assert set(concurrent) <= {'Z'}
    empty = p['generations'][-1]['retirementCycle']
    return (held, first, peak, max(b-a for a, b in spans),
            e['pulses'][-1]['cycle'] - empty, len(concurrent))


def verify(row, key, count):
    board, n, at = key
    host, p, e = (row[f] for f in ('hostCredit', 'actualPlanner', 'extrusion'))
    assert row['board'] == board and n == 32 and row['releaseProof'] is False
    assert len(host['acknowledgements']) == len(row['actualCommands']['executions']) == count
    assert host['limit'] == 127 and host['peakReservedBytes'] == 126
    assert host['commands'][n]['wireStart'] == at - lf.OFFSET
    assert host['commands'][33]['wireStart'] == START
    wire = bytes(r['value'] for r in row['actualRx']['byteReads'])
    assert len(wire) == 18 * count and sha256(wire[:594]).hexdigest() == PREFIX[board]
    assert sha256(wire).hexdigest() == row['inputFrameSha256']
    assert len(p['publications']) == count and p['countEvents'][-1]['count'] == 0
    assert sum(v['kind'] == 'warmup-retire' for v in p['countEvents']) == 4
    assert p['signedNominalXYZ'] == [432 + count*8, 0, 0]
    z = row['slope']['finalTarget'] - row['slope']['initialTarget']
    assert p['signedPhysicalXYZ'] == [432 + count*8, 0, z]
    assert z == (-8 if count == 34 else -6)
    assert e['nominalSteps'] == 7*count//2 and row['slope']['extra'] == 4
    assert e['signedPhysicalSteps'] == e['nominalSteps'] + 4
    heat = lf.common(row)
    assert heat['rx'] == len(wire) and heat['grants'] == 6
    stats = lf.analyze(json.loads(json.dumps(row)), board, 'late-frontier')
    measured = measure(e, p, lf.EXPECTED[key])
    assert measured == EXPECTED[board, count], measured
    for damaged in (dict(e, pulses=e['pulses'][:-1]),
                    dict(e, publications=e['publications'][:1] + e['publications'])):
        try:
            measure(damaged, p, lf.EXPECTED[key])
        except AssertionError:
            continue
        raise AssertionError('missing rise or duplicate publication accepted')
    print('RESUME', board, count, measured, 'net', e['signedPhysicalSteps'],
          'fifoSlack', stats['fifoSlack'], 'wire', sha256(wire).hexdigest(),
          'controls=2 releaseProof=False', flush=True)


def run(evidence, archive, board, count):
    assert (board, count) in EXPECTED
    assert ('TARGET_SHA' in os.environ) == ('ZIP_SHA' in os.environ)
    target = os.environ.get('TARGET_SHA', BASE)
    digest = os.environ.get('ZIP_SHA', DIGEST)
    assert (target != BASE or digest == DIGEST) and sha256(archive.read_bytes()).hexdigest() == digest
    with ZipFile(archive) as z:
        for path in ('summary.json', 'task0032/irq-cpu.json', 'task0032/linked-transport.json',
                     board+'/symbols.txt', board+'/disassembly.txt'):
            assert (evidence/path).read_bytes() == z.read(path)
    key, = [k for k in lf.EXPECTED if k[0] == board]
    _, n, at = key
    mod, img, summary, irq, transport, _ = stream.load_inputs(evidence, archive, board)
    assert summary['sha'] == target and summary['targets'][board]['elf_sha256'] == ELF[board]
    name = 'late-frontier'
    stream.CASES[name] = dict(count=count, xQuantum=8., eQuantum=3.5, prefixSlots=144,
        start=85*16000, finishMs=650, scopeMs=690, thermalPasses=6)

    class Late(lf.CreditHost):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw, tail_release=(n, at-lf.OFFSET))

        def _fill(self, now):
            if len(self.scheduled) == 33:
                self.next_start = max(self.next_start, START)
            super()._fill(now)

    original = WarmQueue.begin

    def begin(self, slot):
        original(self, slot)
        c = self.c
        assert self.current_line() == 34 and self.clock.now() > START
        assert c.symget(OUTPUT, 2, signed=True) == -1 and c.symget(OUTPUT, 2, 2) == 0
        assert c.symget(OUTPUT, 1, 13) == 1 and not c.symget(OUTPUT, 1, 14)
        assert not c.mem[0x6e] & 2 and self.clock.due is None

    def replay(tx):
        with patch.object(stream, 'CreditHost', Late), observe_warmups(resume_at=34), \
                patch.object(WarmQueue, 'begin', begin):
            row = stream.trial(mod, img, irq, transport, name, tx, slope=lf.TailFade(40, 6))
        verify(row, key, count)
    lf.replay_store_orders(replay)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, zipname, board, count = sys.argv[1:]
    run(Path(source), Path(zipname), board, int(count))
