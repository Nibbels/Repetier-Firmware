#!/usr/bin/env python3
"""Run with two checkouts: python3 -B onset.py PR294 ONSET > paired.json

Compare 504 identical arrival schedules on the ideal 40-slot host timer.
The first 20 decoded moves are staged. All coordinates, feed, L and delays
match within each pair. No serial, service time or linked AVR timing claim.
"""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import subprocess
import sys
import tarfile
import tempfile

LOOK = 'research/task0044-lookahead'
PINS = {
    'base': ('688acc4876cc0b1259f8558c55bbbc24eb1d108a', '4eb34eceac8ef28bbe31bd8052e7562f26d0e251'),
    'onset': ('b7da6e35275219e1ebc8ea3d854b74eb519e1a32', 'd2ed2bcf05201814ad65a1983e1055994ea82a3f'),
}
INPUT = 'cf4c5396cb14a5e66abceba00f3936063c0352da426589ea23a0caca64f0745c'
FIELDS = ('capacity L us burst pause samples low high variation valleys stops empty '
          'warmups idle X E forward reverse retire drain').split()


def schedules():
    for dx,us,mult,advance in product((8,12,16,20,24,28,32),(6250,6750,7600),(4,6,8),(20,32)):
        n = 768 if dx>=28 else 1000
        # F in mm/min, 1.5x, 1.75x or 2x nominal supply before the periodic pause.
        feed = round((1+mult/8)*dx*1e6/152.38/us*60)
        line = ' '.join(f'{(1524+i*dx)/152.38:.8f} 10 {i*dx/2048} {feed}' for i in range(1,n+1))
        for delay,burst in ((9000,11),(11000,16),(16000,32),(11000,26)):
            yield (dx,us,delay,burst,feed,advance), f'1 {n} 0 {advance} 10 10 0 {us} {burst} {delay-us} {line}\n'


def replay(model, checkout):
    git = ['git','-C',checkout]
    pin = subprocess.check_output([*git,'rev-parse','HEAD'],text=True).strip()
    dirs = ['Repetier','tests',LOOK,'research/task0039/FastRoot98.h']
    trees = subprocess.check_output([*git,'rev-parse',*(pin+':'+d for d in dirs)],text=True).splitlines()
    assert tuple(trees[:2]) == PINS[model] and trees[2] == '1aaf91b54b5c0c1e69db20ad46e452eca22e1510'
    with tempfile.TemporaryDirectory() as tmp:
        with subprocess.Popen([*git,'archive',pin,*dirs],stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
                tar.extractall(tmp,filter='data')
        assert proc.returncode == 0
        fixture = Path(tmp)/LOOK
        trace = fixture/'trace_replay.inc'
        src = trace.read_text()
        # The two longest chords need shorter strokes for the available travel.
        # Keep 6096 inner samples and verify each absolute X/E endpoint below.
        old = 'empty && n==1000 && !omitted'
        assert src.count(old)==1
        trace.write_text(src.replace(old, 'empty && (n==1000 || (n==768 && '
                         '(xyPulseRise[X_AXIS]==24576 || xyPulseRise[X_AXIS]==21504))) && !omitted'))
        sys.path.insert(0,str(fixture))
        from trace_replay import replay as host
        keys,lines = zip(*schedules())
        assert len(keys)==len(set(keys))==504 and sha256(''.join(lines).encode()).hexdigest()==INPUT
        raw = host((),capacity=40,schedules=lines)
    rows = [dict(zip(FIELDS,map(int,line.split()[1:]),strict=True))
            for line in raw.splitlines() if line.startswith('pace ')]
    for r,(dx,us,delay,burst,feed,advance) in zip(rows,keys,strict=True):
        assert (r['us'],r['burst'],r['pause'])==(us,burst,delay-us)
        n = 768 if dx>=28 else 1000
        assert r['X']==n*dx and r['E']==r['forward']-r['reverse']==n*dx//8
        assert r['capacity']==40 and r['L']==advance and r['samples']==6096
    return dict(head=pin, sources=dict(zip(dirs,trees)), rows=rows)


def compare(paths):
    result = {m:json.loads(subprocess.check_output([sys.executable,'-B',__file__,'--one',m,p]))
              for m,p in zip(PINS,paths,strict=True)}
    keys = [k for k,_ in schedules()]
    a,b = [result[m]['rows'] for m in PINS]
    totals = {}
    for f in ('retire','valleys','stops','empty','reverse','variation','idle'):
        d = [(y[f]-x[f],k,x[f],y[f]) for k,x,y in zip(keys,a,b,strict=True)]
        totals[f] = dict(lower=sum(t[0]<0 for t in d), higher=sum(t[0]>0 for t in d),
                         minimum=min(d),maximum=max(d))
    # Fixed L20 and L32 witnesses. Net E alone hides both regressions.
    for k,old,new in [((20,6750,11000,16,1750,20),5,46), ((20,6250,11000,26,2520,32),87,155)]:
        i = keys.index(k)
        assert (a[i]['reverse'],b[i]['reverse'])==(old,new)
    assert totals['reverse']['lower']==totals['reverse']['higher']==137
    return dict(inputSHA256=INPUT,keyOrder=['dx','us','delay','burst','feed','L'],keys=keys,
                results=result,changes=totals,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    print(json.dumps(replay(*sys.argv[2:]) if sys.argv[1:2]==['--one'] else compare(sys.argv[1:])))
