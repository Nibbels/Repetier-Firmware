#!/usr/bin/env python3
"""RF2000v2, fixed ADC, 30 mm/s, Advance. Pair both builds on the 20 original offsets.

Use an empty directory with fixed, paired and pwm159 clean checkouts supplied
as arguments, followed by the two exact ZIPs and a partition number 0..9.
Check the initial OCR value and the next target in steady operation separately.
No changes to a firmware file. Outputs include the real timeline per TX order.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from g1_rx_grant_series import PHASES, invoke
from g1_rx_ring import edit, run

PINS = {
    'paired': ('b9137506e93b537b9f9953c8eebf504b9a688bee',
               '518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c', 64, 476),
    'pwm159': ('1417f4e50a197a2b9ddadae6fcb09b07dc6a538b',
               '662b9b81235c43468575fc65485afdcb0902f49660c88f8e92c93168bfd45a93', 159, 388),
}


def setup(fixed, builds, archives):
    def git(*args):
        return subprocess.check_output(['git','-C',fixed,*args],text=True).strip()
    assert git('rev-parse','HEAD^{tree}')=='a242223f9237890a1f42eb9ef754c156981d2eaa'
    assert not git('status','--porcelain','--untracked-files=all')
    Path('fixsim').symlink_to(fixed.resolve())
    for trial,src,archive in zip(PINS,builds,archives,strict=True):
        head,digest,start,_=PINS[trial]
        assert sha256(archive.read_bytes()).hexdigest()==digest
        root=Path('build-'+trial)
        root.with_suffix('.zip').symlink_to(archive.resolve())
        Path(trial).symlink_to(src.resolve())
        with ZipFile(archive) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            meta=json.loads(z.read('summary.json'))
            assert meta['sha']==head and not meta['failures']
            code=z.read('RF2000v2/build/sketch/FirmwareMain.cpp').split(b'\n',1)[1]
            assert code==(src/'Repetier/FirmwareMain.cpp').read_bytes()
            assert code.count(f'OCR0B = {start};'.encode())==1
            assert sha256(z.read('RF2000v2/build/Repetier.ino.elf')).hexdigest()==meta['targets']['RF2000v2']['elf_sha256']
            for k in z.namelist():
                if k!='task0032/linked-advance-debt.json':
                    z.extract(k,root)
        invoke('g1_rx_ring.py','bind',trial,'fixed',64,'--extended-offsets')
        edit(Path(trial+'-fixed-64/tools/task0032/g1_combined_sweep.py'),[("board='RF2000'","board='RF2000v2'")])
        for value in (start,start%64):
            if value!=64:
                invoke('g1_rx_ring.py','bind',trial,'fixed',value)


def capture(job):
    subprocess.run([sys.executable,'-B',__file__,'run',*map(str,job)],check=True)


def series(part):
    assert 0<=part<10
    jobs=[(trial,b,t) for t in PHASES[part::10] for trial,(_,_,start,_) in PINS.items()
          for b in (start,start%64)]
    assert len(set(jobs))==8
    with ThreadPoolExecutor(4) as workers:
        list(workers.map(capture,jobs))
    stamps=set()
    for trial,b,t in jobs:
        name='RF2000v2.sweep.on.30'+(f'.p{t}' if t else '')
        f=Path('pairs')/f'{trial}-fixed-{b}'/(name+'.stats')
        s=json.loads(f.read_bytes())
        head,_,start,gap=PINS[trial]
        for r in s.get('orders',[s]):
            assert (r['sha'],r['board'],r['B'],r['offset'])==(head,'RF2000v2',b,t)
            assert sha256(f.with_suffix('.z').read_bytes()).hexdigest()==r['capture']
            stamps.add(r['stamp'])
            if not t and b==start:
                assert (r['gap'],r['peak'],r['rearm'])==(gap,72,485)
    assert len(stamps)==1


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1]=='run':
        trial,b,t=sys.argv[2:]
        root=Path('build-'+trial)
        run(trial+'-fixed',int(b),'on',30,int(t),root.with_suffix('.zip'),root,board='RF2000v2')
    else:
        assert len(sys.argv)==7
        setup(Path(sys.argv[1]),list(map(Path,sys.argv[2:4])),list(map(Path,sys.argv[4:6])))
        series(int(sys.argv[6]))
