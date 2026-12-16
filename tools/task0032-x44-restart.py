"""Replay the exact remaining X44 pause after the planner drains earlier.

Check the same FIFO predicate up to ACK and separately continue the
same last line to prove release of all four waits and final retirement.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import g1_stream_linked as stream
import late_frontier as lf
from late_2929 import probe
from warmup_observer import observe_warmups

BOARD, AT = 'RF2000-X44', 7581717


def test(evidence, archive):
    assert sha256(archive.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    mod, img, summary, irq, transport, _ = stream.load_inputs(evidence, archive, BOARD)
    assert summary['sha'] == os.environ['TARGET_SHA']
    assert irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    assert transport['rx'] and all(x['first_read'] == [33] and x['reads'] == 1 for x in transport['rx'])
    with observe_warmups():
        probe(evidence, archive, BOARD, 64, AT, None)
    name = 'late-frontier'
    stream.CASES[name] = dict(count=65, xQuantum=4., eQuantum=1.75, prefixSlots=144,
        start=85*16000, finishMs=850, scopeMs=890, thermalPasses=8)

    class Late(lf.CreditHost):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw, tail_release=(64, AT-lf.OFFSET))

    def replay(tx):
        with patch.object(stream, 'CreditHost', Late), observe_warmups():
            row = stream.trial(mod, img, irq, transport, name, tx, slope=lf.TailFade(40, 8))
        stats = lf.analyze(json.loads(json.dumps(row)), BOARD, name)
        p, e, h = row['actualPlanner'], row['extrusion'], row['hostCredit']
        assert len(h['acknowledgements']) == len(row['actualCommands']['executions']) == len(p['publications']) == 65
        assert h['commands'][64]['wireStart'] == AT-lf.OFFSET and h['peakReservedBytes'] == 126
        rx = row['actualRx']['byteReads']
        assert [x['complete'] for x in rx[64*18:]] == [AT+i*640 for i in range(18)]
        assert sha256(bytes(x['value'] for x in rx[:64*18])).hexdigest() == 'd00460b660c6aa8fafe9dfa78eff0a7e6440df3ecf2ad35b69cd7e52316956de'
        assert (lf.common(row)['rx'], lf.common(row)['grants']) == (1170, 8)
        assert e['finalLead'] == e['finalPending'] == p['countEvents'][-1]['count'] == 0
        assert p['signedNominalXYZ'] == [692,0,0] and p['signedPhysicalXYZ'] == [692,0,-9]
        assert e['signedPhysicalSteps'] == 118 and row['slope']['extra'] == 4
        assert [x['kind'] for x in p['countEvents'] if x['kind'].startswith('warmup')] == ['warmup-publish']*4 + ['warmup-retire']*4
        print('RETIRED', AT, p['generations'][-1]['retirementCycle'], e['signedPhysicalSteps'],
              stats['fifoSlack'], e['maximumObservedPending'], 'releaseProof=False', flush=True)
    lf.replay_store_orders(replay)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    test(*map(Path,sys.argv[1:]))
