"""On a new planner, re-run #2935's old positive phases as well as its two
explicit negatives (tested with the independent held/M400 runner).
Require the unmodified strict trial and positive two-byte FIFO margins.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import g1_stream_linked as stream
import late_frontier as lf
from warmup_observer import observe_warmups

PHASES = {
    'RF1000': {16:8781806, 32:4325058, 64:11665054},
    'RF2000': {16:6291431, 32:5898111, 48:9568151, 64:8388608},
    'RF2000-X44': {16:3145339, 24:2621274, 64:7864314},
    'RF2000v2': {16:3276415, 64:5898018, 96:12582912},
}


def run(evidence, archive, board, n):
    at = PHASES[board][n]
    assert sha256(archive.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (evidence/path).read_bytes() == z.read(path)
    mod, img, summary, irq, transport, _ = stream.load_inputs(evidence, archive, board)
    assert summary['sha'] == os.environ['TARGET_SHA']
    assert irq['17']['pendingAdvanceGate']['idleCorrectionReturnGate']
    assert transport['rx'] and all(x['first_read'] == [33] and x['reads'] == 1 for x in transport['rx'])
    name = 'late-frontier'
    grants = lf.GRANTS[n] + 1
    stream.CASES[name] = dict(count=n+1, xQuantum=256/n, eQuantum=112/n, prefixSlots=144,
        start=85*16000, finishMs=100*grants+50, scopeMs=100*grants+90, thermalPasses=grants)

    class Late(lf.CreditHost):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw, tail_release=(n, at-lf.OFFSET))

    def replay(tx):
        with patch.object(stream, 'CreditHost', Late), observe_warmups():
            row = stream.trial(mod, img, irq, transport, name, tx, slope=lf.TailFade(40, grants))
        stats = lf.analyze(json.loads(json.dumps(row)), board, name)
        heat = lf.common(row)
        p,e,h,s = (row[k] for k in ('actualPlanner','extrusion','hostCredit','slope'))
        assert len(h['acknowledgements']) == len(row['actualCommands']['executions']) == len(p['publications']) == n+1
        assert h['commands'][n]['wireStart'] == at-lf.OFFSET and h['peakReservedBytes'] == 126
        rx = row['actualRx']['byteReads']
        assert [x['complete'] for x in rx[n*18:]] == [at+i*640 for i in range(18)]
        assert heat['rx'] == len(rx) == (n+1)*18 and heat['grants'] == grants
        assert stats['fifoSlack'] == min(y['complete']-x['readComplete'] for x,y in zip(rx,rx[2:])) > 0
        assert e['finalLead'] == e['finalPending'] == p['countEvents'][-1]['count'] == 0
        assert p['signedNominalXYZ'] == [688+round(256/n),0,0]
        assert p['signedPhysicalXYZ'] == [p['signedNominalXYZ'][0],0,s['finalTarget']-s['initialTarget']]
        assert e['signedPhysicalSteps'] == e['nominalSteps']+s['extra']
        print('OLD', json.dumps(dict(board=board,n=n,at=at,read=rx[18*n]['readComplete'],
            peak=e['maximumObservedPending'],pending=e['finalPending'],physical=e['signedPhysicalSteps'],
            prefixHash=sha256(bytes(r['value'] for r in rx[:18*n])).hexdigest(),fifoSlack=stats['fifoSlack'],
            pwm=stats['pwmRearm'],ovf=stats['ovfAck'],releaseProof=False),sort_keys=True),flush=True)
    lf.replay_store_orders(replay)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, archive, board, n = sys.argv[1:]
    run(Path(source), Path(archive), board, int(n))
