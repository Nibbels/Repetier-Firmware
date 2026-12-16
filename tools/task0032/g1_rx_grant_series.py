#!/usr/bin/env python3
"""Replay 40 heated phases plus 21 credited paths on one Canonical archive.

Use a new working directory. Arguments are the fixed and ramp meter trees,
tested checkout, archive, expected SHA256, trial and zero-based part.
Optional final argument 159 selects only the initial warm OCR0B value.
Only the pinned space512 trial uses OCR0B+=128 with a 16-sample ADC.
All raw observations and checked receipts are retained in outputs.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PHASES = (0,1,80,160,320,480,640,800,1280,2048,4096,4800,8000,12000,15360,15920,16000,16080,16640,32000)
STARTS = (0,320,2048,8000,12000,16000)
CREDIT = [(b,n,f,t) for b,n,f in [('RF2000',128,75),('RF2000',96,60),('RF2000v2',96,60)]
          for t in STARTS] + [('RF2000',n,60,0) for n in (12,48)] + [('RF2000',256,75,320)]


def partition(part):
    assert 0 <= part < 10
    return CREDIT[part::10] + [(mode,t) for t in PHASES[part::10] for mode in ('fixed','ramp')]


def invoke(script,*args,**kw):
    return sp.run([sys.executable,'-B',str(HERE/script),*map(str,args)],check=True,**kw)


def bind(fixed,ramp,tested,archive,digest,trial):
    assert trial in ('paired','paneledge','resendhandoff','edgehandoff','tapclock','grant','three','axis','entry','fold','curve','slotaxis','slotcurve','pwm159','equal','phasebase','space512','keyphase') and sha256(archive.read_bytes()).hexdigest()==digest
    for folder,src,tree in [('fixsim',fixed,'a242223f9237890a1f42eb9ef754c156981d2eaa'),
                            ('fixramp',ramp,'4e3cfdfb78f8676fbd7735f8c83d1bf9016859bc')]:
        assert sp.check_output(['git','-C',src,'rev-parse','HEAD^{tree}'],text=True).strip()==tree
        assert not sp.check_output(['git','-C',src,'status','--porcelain','--untracked-files=all'])
        Path(folder).symlink_to(src.resolve())
    root=Path('build-'+trial)
    root.with_suffix('.zip').symlink_to(archive.resolve())
    Path(trial).symlink_to(tested.resolve())
    with ZipFile(archive) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        assert not json.loads(z.read('summary.json'))['failures']
        for name in z.namelist():
            if name != "task0032/linked-advance-debt.json":
                z.extract(name,root)
    invoke('g1_rx_ring.py','bind',trial,'fixed',64,'--extended-offsets')
    invoke('g1_rx_ring.py','bind',trial,'ramp',64)
    invoke('g1_rx_double_credit.py','double')
    Path('outputs').mkdir()
    Path('pairs').symlink_to('outputs')


def run(trial,job,pwm_start=64):
    if len(job)==2:
        mode,t=job
        feed=75 if mode=='fixed' else 60
        invoke('g1_rx_ring.py','run',trial,mode,pwm_start,'on',feed,t)
        stem=f'RF2000.sweep.on.{feed}'+(f'.p{t}' if t else '')
        out=Path('outputs')/f'{trial}-{mode}-{pwm_start}'/stem
        with Path(str(out)+'.jsonl').open('x') as out_file:
            invoke('g1_rx_mask_phase.py',str(out)+'.stats',stdout=out_file)
        return
    board,n,f,t=job
    out=Path('outputs')/f'{board}-{n}-{f}-{t}.z'
    meter=f'{trial}-fixed-{pwm_start}'
    root=Path('build-'+trial)
    archive=root.with_suffix('.zip')
    args=('--meter',meter,'--archive',archive,'--evidence',root,'--out',out,
          '--board',board,'--count',n,'--feed',f,'--offset',t,'--advance','on','--guard',160)
    if n==256:
        # The pinned producer writes the trace before its historical non-modular
        # assertion. Accept only that failure and independently replay all checks.
        try:
            invoke(Path('double/g1_rx_credit.py').resolve(),*args,'--finish',1740,stderr=sp.PIPE)
        except sp.CalledProcessError as e:
            if e.returncode != 1:
                raise
            assert b"assert 4<left<=12500 and feed['counter']==feed['cycle']//256" in e.stderr, e.stderr[-2000:]
        else:
            raise AssertionError('missing legacy Timer5 wrap control')
        with out.with_suffix('.json').open('x') as receipt:
            invoke('g1_rx_credit_wrap.py','double',meter,archive,out,t,stdout=receipt)
    else:
        with out.with_suffix('.json').open('x') as receipt:
            invoke('g1_rx_credit_check.py',*args,'--finish',940,stdout=receipt)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert len({job for p in range(10) for job in partition(p)})==61
    if sys.argv[1:]==['--list']:
        for i in range(10):
            print(i,partition(i))
        sys.exit(0)
    fixed,ramp,tested,archive=map(Path,sys.argv[1:5])
    digest,trial,part=sys.argv[5:8]
    pwm_start = 64 if len(sys.argv) == 8 else int(sys.argv[8])
    assert len(sys.argv) in (8,9) and pwm_start in (64,159)
    assert trial not in ('pwm159','equal','phasebase','space512','keyphase') or pwm_start == 159
    if trial in ('paired','paneledge','resendhandoff','edgehandoff','tapclock'):
        assert pwm_start == 64
    jobs=partition(int(part))
    bind(fixed,ramp,tested,archive,digest,trial)
    if pwm_start != 64:
        for mode in ('fixed', 'ramp'):
            invoke('g1_rx_ring.py','bind',trial,mode,pwm_start)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job:run(trial,job,pwm_start),jobs))
    assert len(list(Path('outputs').rglob('*.z')))==len(jobs)
