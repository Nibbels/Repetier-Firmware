"""Re-run the two original 33-G1 counterexamples, with and without M400.

Each invocation covers one fixed wire payload and one fixed final release.
Only archive pins are supplied per build. Neither a changed worst arrival
nor a different sign of final debt can silently replace a fixed witness.
"""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import g1_stream_linked as stream
import late_frontier as lf
from warmup_observer import observe_warmups

# SHA-256 of exactly 33 G1 frames per board on #2935, before optional M400.
FRAMES = {
    'RF2000-X44': 'd1dc03de7024d89fd3fd1a18c32aaec4da8004718a8fc9028cc5ae1f900f1b28',
    'RF2000v2': '4eec1978f0a38e5b38b67002e4f95cf541287a4f4818d9d1f6194d81b87197d4',
}


def fixed_wire(row, key, with_m400):
    board, n, at = key
    host, planner, extrusion = (row[k] for k in ('hostCredit', 'actualPlanner', 'extrusion'))
    count = 33 + int(with_m400)
    assert n == 32 and row['board'] == board
    assert len(host['acknowledgements']) == len(row['actualCommands']['executions']) == count
    assert host['limit'] == 127 and host['peakReservedBytes'] == 126
    assert host['minimumFrameStartPeriodCycles'] == 18 * 800
    assert host['commands'][n]['wireStart'] == at - lf.OFFSET
    reads = row['actualRx']['byteReads']
    assert [r['complete'] for r in reads[n*18:33*18]] == [at + 640*i for i in range(18)]
    wire = bytes(r['value'] for r in reads)
    assert sha256(wire[:594]).hexdigest() == FRAMES[board]
    assert wire[594:] == (bytes.fromhex('83100000220090014737') if with_m400 else b'')
    assert sha256(wire).hexdigest() == row['inputFrameSha256']
    assert len(planner['publications']) == 33 and planner['countEvents'][-1]['count'] == 0
    assert planner['signedNominalXYZ'] == [696, 0, 0]
    slope = row['slope']
    assert planner['signedPhysicalXYZ'] == [696, 0, slope['finalTarget']-slope['initialTarget']]
    heat = lf.common(row)
    assert heat['rx'] == len(wire) and heat['grants'] == 6
    base, extra, before = lf.EXPECTED[key]
    assert extrusion['nominalSteps'] == base and slope['extra'] == extra
    assert extrusion['finalPending'] == int(with_m400)-1 and extrusion['finalLead'] == 0
    assert extrusion['signedPhysicalSteps'] == before-int(with_m400)
    stats = lf.analyze(json.loads(json.dumps(row)), board, 'late-frontier')
    print('FIXED', json.dumps(dict(board=board, n=n, complete=at, m400=with_m400,
        framesSha256=FRAMES[board], bytes=len(wire), peak=extrusion['maximumObservedPending'],
        physical=extrusion['signedPhysicalSteps'], pending=extrusion['finalPending'],
        udr=stats['udr'], fifoSlack=stats['fifoSlack'], pwm=stats['pwmRearm'], ovf=stats['ovfAck'],
        retired=planner['generations'][-1]['retirementCycle'], lastAck=host['acknowledgements'][-1]['receivedAt'],
        releaseProof=False), sort_keys=True), flush=True)


def held(evidence, archive, board):
    key, = [k for k in lf.EXPECTED if k[0] == board]
    _, n, at = key
    mod, img, summary, irq, transport, _ = stream.load_inputs(evidence, archive, board)
    assert summary['sha'] == lf.SHA and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    assert transport['rx'] and all(x['first_read'] == [33] and x['reads'] == 1 for x in transport['rx'])
    name = 'late-frontier'
    stream.CASES[name] = dict(count=33, xQuantum=8., eQuantum=3.5, prefixSlots=144,
        start=85*16000, finishMs=650, scopeMs=690, thermalPasses=6)

    class Late(lf.CreditHost):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw, tail_release=(n, at-lf.OFFSET))

    def replay(tx):
        with patch.object(stream, 'CreditHost', Late), observe_warmups():
            row = lf.negative_trial(key)(mod, img, irq, transport, name, tx, slope=lf.TailFade(40, 6))
        fixed_wire(row, key, False)
    lf.replay_store_orders(replay)


def drain(evidence, archive, board):
    path = Path(stream.__file__).parent.parent / 'task0032-m400-probe.py'
    assert sha256(path.read_bytes()).hexdigest() == 'f4c403dc1d5355761786fea3744888a436ea0fbbbe6e5423f5c64f991cf7266a'
    spec = importlib.util.spec_from_file_location('fixed_m400', path)
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    original = probe.verify

    def verify(row, key, elf):
        original(row, key, elf)
        fixed_wire(row, key, True)
    with patch.object(probe, 'verify', verify):
        probe.check(evidence, archive, board)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, zipname, board, mode = sys.argv[1:]
    evidence, archive = Path(source), Path(zipname)
    assert board in FRAMES and mode in ('held', 'm400')
    assert sha256(archive.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        for path in ('summary.json', 'task0032/irq-cpu.json', 'task0032/linked-transport.json',
                     board+'/symbols.txt', board+'/disassembly.txt'):
            assert (evidence/path).read_bytes() == z.read(path)
    with patch.multiple(lf, SHA=os.environ['TARGET_SHA'], DIGEST=os.environ['ZIP_SHA']):
        (held if mode == 'held' else drain)(evidence, archive, board)
