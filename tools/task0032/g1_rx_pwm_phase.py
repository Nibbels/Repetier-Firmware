#!/usr/bin/env python3
"""Check all boards' long/30 and load/40 witnesses at the half-period phase.

Run from the B159 grant-series workdir. Only the initial modeled OCR0B
changes. No firmware or boot sequence is patched. Keep the separate B64
and B159 checks in the record, including changes in signed E pulses.
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
import zlib


def run(trial, part):
    assert 0 <= part < 10 and trial in ('slotaxis', 'slotcurve')
    if part >= 8:
        return
    meter = Path(trial+'-fixed-159/tools/task0032').resolve()
    sys.path.insert(0, str(meter))
    import g1_combined_matrix as g
    from g1_rx_uart import margin
    root = Path('build-'+trial)
    archive = root.with_suffix('.zip')
    assert g.DIGEST == sha256(archive.read_bytes()).hexdigest()
    with ZipFile(archive) as z:
        meta = json.loads(z.read('summary.json'))
    assert not meta['failures'] and g.SHA == meta['sha']
    board = ('RF1000','RF2000','RF2000v2','RF2000-X44')[part % 4]
    if part < 4:
        kind, feed, finish, script = 'long', 30, 940, 'g1_combined_long.py'
        extra = []
    else:
        kind, feed, finish, script = 'load', 40, 644, 'g1_combined.py'
        extra = ['--power','--finish',str(finish),'--start','65536']
    job = (board,kind,'on',feed,finish,0)
    assert job in g.cases()
    out = Path('witness')
    out.mkdir()
    capture = out/g.name(job)
    subprocess.run([sys.executable,'-B',meter/script,'--archive',archive,'--evidence',root,
                    '--out',capture,'--board',board,'--kind',kind,'--advance','on',
                    '--feed',str(feed),*extra],check=True)
    elf = meta['targets'][board]['elf_sha256']
    results = g.verify(capture,job,elf,all_orders=True)
    rows = json.loads(zlib.decompress(capture.read_bytes()))['rows']
    assert len(results) == len(rows) in (1,2)
    for result, raw in zip(results,rows):
        assert result['status'] == 'completed'
        per = raw['actualPeripherals']
        assert per['initialState']['timer0Ocr'] == [0,159]
        assert [s['due'] for s in per['actualPwmServices']] == list(range(10240,raw['elapsedCycles']+1,4096))
        result['uart'] = margin(raw,job,result)
        result['ledger'] = g.account(raw,160)
        result['rejectedInternal'] = g.controls(raw,160)
        assert result['motion']['e']['net'] == (384 if kind == 'long' else 128)
        print(board, kind, result['uart']['gap'], result['motion']['e']['negative'], flush=True)
    capture.with_suffix('.json').write_text(json.dumps(dict(rows=results,sha=g.SHA,elf=elf,
        archive=g.DIGEST,releaseProof=False,initialOcr0B=159),indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(sys.argv[1], int(sys.argv[2]))
