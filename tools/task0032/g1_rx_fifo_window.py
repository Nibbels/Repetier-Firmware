"""Reproduce the short RF2000/75/Advance/8000 negative control on PR 288.

Run as a standalone process with the extended fixed B64 meter generated
by g1_rx_ring, ZIP and unpacked evidence. The regular sweep must still
fail its strict FIFO assertion on this image. For every replacement run
the original positive sweep, never this counterexample as a pass gate.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
from zipfile import ZipFile

HEX = '91886ed3b1ce727173312036fbe83a1992254912de86ba60ce4029bf157deccd'


def digest(rows):
    return hashlib.sha256(json.dumps(rows, separators=(',', ':'), sort_keys=True).encode()).hexdigest()


def verify(rx, commits, interrupts):
    reads = rx['byteReads']
    assert rx['offeredFrames'] == rx['udrReads'] == len(reads) == len(commits) == 10108
    assert not rx['dorEvents'] and not rx['firmwareLossFlags']
    assert rx['maximumCompletedShiftHoldCycles'] == 12 and not rx['softwareRingRemainingBytes']
    wire = bytes(r['value'] for r in reads)
    assert hashlib.sha256(wire).hexdigest() == 'e0354cfe2c1dfe6f39f0a232c704305c46234207516181449228908a50a36dc1'
    for i, (r, c) in enumerate(zip(reads, commits)):
        j = i - 108
        start = (73536 + i//18*14400 + i%18*640 if i < 108
                 else 1952000 + j//4*3200 + j%4*640)
        assert r['start'] == start and r['complete'] == start+616
        assert r['id'] == i and not r['status']
        assert r['complete'] <= r['readAccess'] < r['readComplete'] < c['cycle']
        assert c['index'] == i % 256 and c['value'] == r['value']
    late = [(i, b['complete']-a['readComplete'])
            for i, (a, b) in enumerate(zip(reads, reads[2:])) if b['complete'] <= a['readComplete']]
    assert late == [(9136, -12)]
    cert = rx['fifo2Certificate']
    assert not cert['sufficient'] and cert['allOfferedIdsRead'] and cert['sequenceAndCausalityValid']
    assert cert['firstFailedConstraint'] == dict(arrivalId=9138, arrivalCycle=9176296,
        requiredReadId=9136, readComplete=9176308, slackCycles=-12)
    start, end = reads[9136]['complete'], reads[9136]['readComplete']
    assert start == 9175016 and end == 9176308
    spans = [(r['vector'], r['start'], r['end']) for r in interrupts
             if r['end'] > start and r['start'] < end]
    assert spans == [(23, 9175047, 9175127), (22, 9175128, 9175689),
                     (17, 9175690, 9176273), (25, 9176275, 9176357)]
    assert end-start == 31+80+1+561+1+583+2+33
    assert digest(reads) == '613191341058a36c521e2ea5526d34ba9ecbfb7ae8c916b8adc3882b09638372'
    assert digest(commits) == '130504a0c4b65e8fb00a48e7d26272034bd3472dd9e9b228d7ace6670a8c18eb'
    assert digest(interrupts) == 'f588d47bfdca64c28cd87e98a57954de341b516a7ebabe737dfb7b911e8406ba'
    return dict(negativeControl=True, releaseProof=False, interruptSpans=spans,
                failed=cert['firstFailedConstraint'], bytesConsumed=len(commits), dor=0)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    source, archive, evidence = [Path(p).resolve() for p in sys.argv[1:]]
    meter = source/'tools/task0032'
    stream = meter/'g1_stream_linked.py'
    assert hashlib.sha256(stream.read_bytes()).hexdigest() == '839fecab5d341b63b66edee892f7d632529776f82e240d6e331ae9621ce7b98a'
    member = 'RF2000/build/Repetier.ino.hex'
    with ZipFile(archive) as z:
        assert hashlib.sha256(z.read(member)).hexdigest() == HEX
        assert (evidence/member).read_bytes() == z.read(member)
    sys.path.insert(0, str(meter))
    with tempfile.TemporaryDirectory() as work:
        script = meter/'g1_combined_sweep.py'
        sys.argv = [str(script), '--archive', str(archive), '--evidence', str(evidence),
                    '--advance', 'on', '--feed', '75', '--offset', '8000', '--out', work+'/control.z']
        try:
            runpy.run_path(str(script), run_name='__main__')
        except AssertionError as error:
            trace = error.__traceback__
            while trace.tb_next:
                trace = trace.tb_next
            code = trace.tb_frame.f_code
            assert Path(code.co_filename) == stream and code.co_name == 'trial'
            assert stream.read_text().splitlines()[trace.tb_lineno-1].strip() == (
                "assert not rx.dropped and rx_report['fifo2Certificate']['sufficient']")
            row = trace.tb_frame.f_locals
            assert not row['rx'].dropped and row['peripherals']['initialState']['timer0Ocr'] == [0, 64]
            print(json.dumps(verify(row['rx_report'], row['fg'].rx_reads, row['irq_spans'])))
        else:
            raise AssertionError('The expected preimage failure was not reproduced')


if __name__ == '__main__':
    main()
