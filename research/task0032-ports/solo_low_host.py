"""Check the sub-64 update and a five-window alternative, including age expiry."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch
import solo_rise_host as host
from solo_rise_build import edit
from solo_rise_stress import schedules
import solo_plateau

AGE=(4,123648,101394)
XE=((9,123648,104031,4000,50000),(9,123648,104031,3200,150000),
    (40,123648,101394,4000,50000),(14,83000,80000,4000,50000))


def travel(n):
    for r,inc in product(range(8*n,57),range(1,8)):
        seed=round((n*1000000)/(r+.35))
        ramp=round((n*1000000)/(r+inc+.45))
        yield (n,seed,ramp),host.command(ramp,count=3500,seed=seed,steps=n)


def extrusion(divisor,seed,ramp,index,gap):
    words=host.command(ramp,seed=seed,extrude=True).split()
    assert len(words)==25009 and words[3]=='20'
    for i in range(10,len(words),5):
        words[i+2]=str(float(words[i])/divisor)
    at=14+5*(index-2)
    assert words[at]=='1000'
    words[at]=str(gap)
    return ' '.join(words)+'\n'


def run(root,keys,jobs,mode):
    variant=solo_plateau.edit if mode=='plateau' else lambda s:edit(s,'low')
    with patch.object(host,'edit',variant):
        results=host.sample(root,jobs,mode!='ref')
    for k,(rows,summary) in zip(keys,results,strict=True):
        assert len(rows)==(3500 if len(k)==3 else 5000 if len(k)==5 or k[2]>=2000 else 2000)
        n=k[0] if len(k)==3 else 4
        assert all(m[1]==n for m in rows) and summary[0]==n*len(rows)
        if len(k)==5:
            assert summary[1]==round(20000/152.38*280/k[0])
        last=rows[-1][4]
        fixed=all(m[3]==39 and m[4]==last for m in rows[-301:])
        yield k,(summary,last,fixed,rows if k==AGE or k in XE else None)


def increases(group,ref,new):
    a=[ref[k][0] for k in group]
    b=[new[k][0] for k in group]
    assert all(x[:2]==y[:2] for x,y in zip(a,b,strict=True))
    return tuple(sum(y[j]>x[j] for x,y in zip(a,b,strict=True)) for j in range(2,7))


def clock_boundary(root):
    # Same queue and history. Change only the due time for G1 953 by one microsecond.
    n,seed,ramp=AGE
    words=host.command(ramp,count=3500,seed=seed,steps=n).split()
    field=14+5*(953-2)
    assert words[field]=='1000'
    jobs=[]
    for delay in (212544,212545):
        words[field]=str(delay)
        jobs.append(' '.join(words)+'\n')
    (a,x),(b,y)=host.sample(root,jobs,False)
    assert len(a)==len(b)==3500 and a[:952]==b[:952]
    assert a[952][1:]==(4,36,39,32,8,1000,28)
    assert b[952][1:]==(4,14939,39,32,8,1001,28)
    assert a[953][4]==32 and b[953][4]==0
    assert x[:6]==y[:6]==(14000,0,0,9,13,2536858)
    assert (x[-1],y[-1])==(1845743792,1817885787)
    print('reference G1 953',a[952],b[952],x[-1]-y[-1],flush=True)


def check_grid(root,n):
    keys,jobs=zip(*travel(n),strict=True)
    ref=dict(run(root,keys,jobs,'ref'))
    assert len(ref)==len(keys)=={2:287,3:231,4:175}[n]
    fixed=sum(x[2] for x in ref.values())
    assert fixed=={2:217,3:166,4:114}[n]
    if n==4:
        s,last,_,rows=ref[AGE]
        assert s==(14000,0,0,9,13,2536858,1831649552) and last==4000
        assert rows[960][2:]==(14939,39,33,8,1110,28) and rows[961][4]==0
    for mode in ('low','plateau'):
        new=dict(run(root,keys,jobs,mode))
        assert not any(x[2] for x in new.values())
        counts=increases(keys,ref,new)
        expected={'low':{2:8,3:0,4:0},'plateau':{2:5,3:1,4:1}}[mode][n]
        assert counts==(0,expected,expected,0,int(n==4 and mode=='low'))
        assert sum(new[k][0][-1]<ref[k][0][-1] for k in keys)==fixed+int(n==4 and mode=='plateau')
        print(n,mode,len(keys),fixed,counts,flush=True)
        if n==4:
            s,last,_,rows=new[AGE]
            if mode=='low':
                assert s[2:]==(0,9,13,2536858,3389195058) and last==164
                assert max(m[6] for m in rows)<=1000
            else:
                assert s[2:]==(0,18,29,2536858,1676043047) and last==3993
                assert rows[400][2:]==(14939,39,33,8,1010,28) and rows[401][4]==0
            print('age',mode,s,last,flush=True)


def check_pauses(root):
    cases,jobs=schedules()
    assert len(cases)==176
    keys=cases+list(XE)
    jobs.extend(extrusion(*k) for k in XE)
    ref=dict(run(root,keys,jobs,'ref'))
    for mode in ('low','plateau'):
        new=dict(run(root,keys,jobs,mode))
        for i,group in enumerate((cases[:80],cases[80:])):
            counts=increases(group,ref,new)
            assert counts==(((4,6,4,10,0),(20,6,8,12,0))[i] if mode=='low' else (0,0,0,0,0))
            print(mode,len(group),counts,flush=True)
        for k in XE:
            a,b=ref[k][0],new[k][0]
            print(mode,k,a,b,flush=True)
            assert a[:2]==b[:2]
        if mode=='plateau':
            assert ref[XE[0]][0][2:5]==(516,9,11) and new[XE[0]][0][2:5]==(33,18,27)
            assert ref[XE[1]][0][3:5]==(9,13) and new[XE[1]][0][3:5]==(19,26)
            assert ref[XE[2]][0][-1]==2078088328 and new[XE[2]][0][-1]==3627132951
            assert ref[XE[2]][3][1064][6]==1052
            assert ref[XE[3]][0][2:5]==(0,9,12) and new[XE[3]][0][2:5]==(4,9,12)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4 or sys.argv[3] not in ('2','3','4','pauses','age'):
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip 2|3|4|pauses|age')
    root,archive=(Path(x).resolve() for x in sys.argv[1:3])
    host.solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    if sys.argv[3]=='age':
        clock_boundary(root)
    elif sys.argv[3]=='pauses':
        check_pauses(root)
    else:
        check_grid(root,int(sys.argv[3]))
