#!/usr/bin/env python3
"""Recheck the 16 unmodified #14 ratio captures after g1_rx_grant_occupancy.

Pass the bound grant meter, original zip files in array order (parts 0..3),
a new LDS observation directory and a new result directory. If a previously
collected observation directory exists, verify the pinned observations instead.
Use the existing, pinned g1_rx_ratios.py reader. Stage one raw file at a time.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile
import importlib.util
import shutil
import subprocess
import sys

from g1_rx_grant_occupancy import SHA, DIGEST, CASES, digest
from g1_rx_ratios import reader

RECEIPTS = {'RF1000': '67b0f909bc70f842c4f6b7908f6eefe5e4ea48ec70997e5fe3eb4c51311c6ddf', 'RF2000v2': '8f9972dce8452a793d2e3eba59bf6675c77237bb86ed9ff1c92d56aea5cb51c3'}
ZIPS = ('cdcb186de0a7406c1a24e09b2f6c6dc9284c408a8f402551e1c66753ff7561b1',
        '00e8f7cce9f3a979fb33a053f3fdd09b3cfeed028ccdf0ce8fbc1b9137d9a96c',
        'e9310cbbe083e7677b60b8c8ec091f6827dfd6f23f5dbd8cd50cca45e9085141',
        'f859123d86356ebccdeda68f4eadaf4910dd9c7c608688bc487cb350cddcfd33')


def verify(a):
    assert digest(Path(reader.__code__.co_filename)) == "e6bc681568bc0396e1057d43a7edc52090da2bea11c54d362ea002a30a6456ee"
    paths = {}
    for archive, expected in zip(a.parts, ZIPS, strict=True):
        assert digest(archive) == expected
        with ZipFile(archive) as z:
            assert len(z.namelist()) == 4
            for member in z.namelist():
                name = Path(member).name
                assert member == 'ratio/'+name and name not in paths
                paths[name] = archive
    a.out.mkdir(exist_ok=False)
    archive = a.meter.parent / 'build-paired.zip'
    assert digest(archive) == DIGEST
    with ZipFile(archive) as z:
        targets = json.loads(z.read('summary.json'))['targets']
        if not a.proof.exists():
            with TemporaryDirectory() as work:
                from g1_rx_grant_clock import check
                z.extractall(work)
                check(Path(work))
                for board,(mode,*_) in CASES.items():
                    name = board+'-bursts-'+mode+'.json'
                    with ZipFile(paths[name]) as part:
                        path = Path(part.extract('ratio/'+name,work))
                    observer = Path(__file__).with_name('g1_rx_grant_occupancy.py')
                    subprocess.run([sys.executable,'-B',observer,a.meter,work,path.parent,
                                    board,a.proof],check=True)
                    path.unlink()
    witnesses = {}
    for board, (mode, pc, address, end, start, retire, reti, read, geometry, expected) in CASES.items():
        assert digest(a.proof/(board+".json")) == RECEIPTS[board]
        obs = json.loads((a.proof/(board+'.json')).read_bytes())
        assert (obs['testedMerge'],obs['archiveSha256'],obs['capture']) == (SHA,DIGEST,expected)
        assert obs['releaseProof'] is False and obs['elf'] == targets[board]['elf_sha256']
        assert (obs['pc'],obs['address'],obs['board'],obs['case']) == (pc,address,board,'xe-eight-128-bursts-'+mode)
        assert obs['observer'] == digest(Path(__file__).with_name('g1_rx_grant_occupancy.py'))
        assert [v[0] for v in obs['reads']] == list(range(1,129))
        assert obs['reads'][78] == [79,read,6]
        witnesses[board,obs['case'],79] = end,start,retire,reti,read,geometry
    with TemporaryDirectory() as tmp:
        script = reader(a.meter, Path(tmp), ('grant', SHA, DIGEST))
        assert digest(script) == '72073792c3e471f9c6ee0b1eed28b875ef1ec059a1c1fff2140f97a29f0b252e'
        p = script.with_name('g1_eight_step.py')
        assert digest(p) == '1e5e9631645e30a154e43ae9c1649774a03fafb07ba8bb94ec27e2e3af9683d0'
        s = p.read_text()
        old = '            for possible in range(after,q):'
        assert s.count(old) == 1
        # Resolve only this pair of windows. Still run the original assertion
        # for every possible depth, now narrowed by the actual LDS snapshots.
        new = f'''            observed = {witnesses!r}
            identity = row['board'],row['case'],g
            if identity in observed:
                end,start,retire,reti,read,front = observed[identity]
                assert (q,after,refill)==(7,6,0)
                assert extrusion['end']==end < start < retire < reti < read == front-50
                assert front == geometry['start']
                assert sum((v['vector'],v['start'],v['end'])==(17,start,reti) for v in row['irqSpans'])==1
                assert count_at(read)==6 and result[g]['maximum']==875
                q = count_at(read)
                result[g] = projection(q,refill)
                assert result[g]['maximum']==825
            for possible in range(after,q+1):'''
        p.write_text(s.replace(old,new))
        spec = importlib.util.spec_from_file_location('grant_matrix',script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        checked = {}
        # The matrix and all its assertions execute unmodified. Provide
        # the exact requested input for each sequential verification.
        def staged_run(cmd, *, check):
            assert check and '--report' in cmd and Path(cmd[2]).name=='g1_multistep_ring.py'
            raw = cmd[cmd.index('--report')+1]
            assert raw.parent==a.out and raw.name not in checked
            with ZipFile(paths[raw.name]) as z, z.open('ratio/'+raw.name) as source, raw.open('xb') as sink:
                shutil.copyfileobj(source, sink)
            checked[raw.name] = digest(raw)
            for board, (mode, *_, expected) in CASES.items():
                if raw.name==board+'-bursts-'+mode+'.json':
                    assert checked[raw.name]==expected
            try:
                return subprocess.run(cmd,check=True)
            finally:
                raw.unlink()
        module.subprocess = SimpleNamespace(run=staged_run)
        sys.argv = [str(script),'--archive',str(archive),'--work',str(a.out),'--jobs','1','--verify-only']
        module.main()
        assert len(paths)==16 and paths.keys()==checked.keys()
        rows = json.loads((a.out/'summary.json').read_bytes())['cases']
        assert len(rows)==16 and sum(r['rejected'] for r in rows)==384
        assert {r['board']+'-'+r['timing']+'-'+r['mode']+'.json':r['captureSha256'] for r in rows}==checked
        print('16/16 captures, 384/384 negative controls, reader',digest(p),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('meter', type=Path)
    arg.add_argument('parts', type=Path, nargs=4)
    arg.add_argument('proof', type=Path)
    arg.add_argument('out', type=Path)
    args = arg.parse_args()
    args.meter = args.meter.resolve()
    args.out = args.out.resolve()
    verify(args)
