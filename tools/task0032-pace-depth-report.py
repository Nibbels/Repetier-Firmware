"""Audit two pace-depth JSONL files at the same simulated foreground cost.

First file is the 59885aba result. Second is the reference or any of the
tested overlays. Optionally pass --edges for the 80 default pace-edges
outputs to cross-check the unprimed baseline at zero cost. Each summary
reports the number of cases with an increase, a decrease and the raw sum
of candidate minus baseline. Use one clock and one Advance setting at
a time. Zero targets, gap and RMS refer to the central 60% of the stroke.
"""
from argparse import ArgumentParser
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import runpy


DRIVER=runpy.run_path(str(Path(__file__).with_name('task0032-pace-depth.py')))
CURRENT='f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf'
SINGLE='24eaf6b8a79c00a7b51343243a640588e0caa8c8b8003cb0a83fcb24bcf11a72'
SLOT3='77039c32bbf4cc97d27606705015afe7a035e9a9357ffa0bda966e5b8ac0b559'


def first_limit(n,feed,depth,planner):
    # The prefix and first measured G1 arrive together. With no elapsed
    # time the supply estimator cannot be the limiting factor here.
    t=Fraction(n*16_000_000*60*100,feed*15238)
    target=250000
    if planner==SINGLE and depth==1:
        # X-only fixture. Print and travel both use 1500 mm/s².
        u=Fraction(n*4096,228570)
        t=max(t,target,target*(Fraction(3,2)-u/6))
    elif planner==SLOT3 and depth<2:
        u=1536*n
        t=max(t,u+Fraction(3*(target-u),depth+1))
    elif t<target:
        t+=Fraction(3,depth+1)*(target-t)
    return 16_000_000//int(t/n)


def read(path):
    head,*records=map(json.loads,path.read_text().splitlines())
    assert head['cases']==len(records)==1856 and head['releaseProof'] is False
    digest=sha256()
    output={}
    for (key,lengths,delays),row in zip(DRIVER['trials'](),records,strict=True):
        digest.update(DRIVER['command'](key,lengths,delays,head['workUs']).encode())
        assert key==tuple(row['case']) and key not in output
        assert row['x']==sum(lengths) and row['net']==round(Fraction(row['x']*42,625))
        assert row['firstLimit']==first_limit(lengths[0],key[2],key[-2],head['planner'])
        assert row['q0']==row['drains']+(key[-2]==0)
        assert sum(row[k] for k in ('q0','q1','q2to9','q10plus'))==len(lengths)
        assert row['duration']==row['timeAfterPrefix']+row['prefixTicks']
        assert 0<row['innerGap']<=row['innerSpan']<=row['timeAfterPrefix']
        assert 0<=row['innerZeros']<=row['zeros'] and row['reverse']>=0
        assert key[1] or not row['reverse']
        for k in ('w8','w16'):
            w=row[k]
            assert 0<=w['rms']<=w['maximum']<1 and 0<=w['p99']<=w['maximum']
        if key[-1]=='offer' and not head['workUs']:
            other=output[(*key[:-1],'publication')]
            if not other['blocked']:
                assert row==dict(other,case=row['case'])
        output[key]=row
    assert head['schedules']==digest.hexdigest()
    return head,output


def controls(root,edges):
    header,*rows=map(json.loads,edges.read_text().splitlines())
    assert header['cases']==len(rows)==80
    for (key,_),record in zip(DRIVER['PROBE']['cases'](),rows,strict=True):
        assert tuple(record.pop('case'))==key
        baseline=root[(*key,0,0,'publication')]
        extra={'case','q0','q1','q2to9','q10plus','prefixTicks','firstLimit',
               'blocked','earlierOffers','timeAfterPrefix'}
        assert record=={k:v for k,v in baseline.items() if k not in extra}


def summary(before,after,keys):
    def metric(row,name):
        return row[name]['rms'] if name.startswith('w') else row[name]
    result=dict(cases=len(keys),changed=sum(before[k]!=after[k] for k in keys))
    for name in ('drains','innerZeros','reverse','innerGap','w8','w16','timeAfterPrefix'):
        values=[metric(after[k],name)-metric(before[k],name) for k in keys]
        result[name]=dict(more=sum(x>0 for x in values),less=sum(x<0 for x in values),
                          difference=sum(values))
    return result


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('baseline',type=Path)
    p.add_argument('candidate',type=Path)
    p.add_argument('--edges',type=Path)
    args=p.parse_args()
    h,a=read(args.baseline)
    other,b=read(args.candidate)
    assert h['planner']==CURRENT and h==dict(other,planner=CURRENT)
    if args.edges:
        assert not h['workUs']
        controls(a,args.edges)
    for clock in ('publication','offer'):
        for adv in (0,20):
            for jitter in (False,True):
                for depth in (None,0,1,2,4):
                    keys=[k for k in a if k[1]==adv and k[-1]==clock and bool(k[-3])==jitter
                          and (depth is None or k[-2]==depth)]
                    assert len(keys)==(76 if jitter else 40)*(4 if depth is None else 1)
                    print(json.dumps(dict(clock=clock,advance=adv,depth=depth,jitter=jitter,
                                          **summary(a,b,keys)),sort_keys=True))
