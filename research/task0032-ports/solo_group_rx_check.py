"""Audit optional Group sensitivity traces. Supply image-dir run-dir [original-run-dir]."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from solo_group_rx_floor import inspect


def linked(root):
    board=root/'RF2000-X44'
    elf=(board/'build/Repetier.ino.elf').read_bytes()
    digest=sha256(elf).hexdigest()
    assert digest==json.loads((root/'stats.json').read_bytes())['elf_sha256']
    pc,=re.findall(r'^([0-9a-f]+) <__vector_25>:',(board/'disassembly.txt').read_text(),re.M)
    pc=int(pc,16)
    prefix='1f920f920fb60f9211240bb60f922f938f939f93ef93ff938091c0002091c600'
    assert elf[148+pc:148+pc+32].hex()==prefix
    return digest,[[0xc0,pc+28],[0xc6,pc+32]]


def chain(row,first,packet=False):
    if packet:
        assert len(row)==30
    else:
        assert 2<=len(row)<30
    assert row[0][0]==first
    for i,(r,e) in enumerate(row):
        assert 33<=r<1280 and e==r+49
        if i:
            assert r-33+640>row[i-1][1]
        if not packet:
            assert (e<640)==(i==len(row)-1)


def audit(a,x,minimum):
    assert a['points']==x[-1]-x[0]+1
    prev=x[0]-1
    total=done=0
    peak=0
    sizes=Counter()
    maxima=Counter()
    faults=[]
    for first,t,last,cases,fault in a['gaps']:
        assert prev<first<=last==min(t,x[-1])
        prev=t
        count=min(last,t-558)-first+1
        assert count>0 and len(cases)<=count
        total+=count
        done+=len(cases)
        age=t-first+33
        if age>peak:
            peak=age
            at=first
            firstrow=cases[0] if cases else None
        if fault is None:
            assert count==len(cases) and age<1280
        else:
            assert isinstance(fault,str) and fault
            assert (fault=='strict FIFO2 limit')==(age>=1280)
            faults.append([first,t,count-len(cases),fault])
        for i,row in enumerate(cases):
            chain(row,age-i)
            sizes[len(row)]+=1
            for j,(r,e) in enumerate(row):
                maxima[j+1]=max(maxima[j+1],r)
    assert total>=minimum['overlapsAtLeast'] and done==a['followed']
    assert peak==a['maximum']>=minimum['firstAtLeast']
    assert len(faults)==a['unresolved']
    result=dict(points=a['points'],firstAt=at,maximum=peak,long=total,
                followed=done,sizes=sizes,maxima=maxima,unresolved=len(faults))
    if faults:
        result.update(missing=total-done,failures=faults)
    else:
        assert done==total and maxima[1]==peak
        assert maxima[2]>=minimum['secondAtLeast']
        p,d,packet=a['peak']
        assert (p,d)==(peak,at) and packet[:len(firstrow)]==firstrow
        chain(packet,p,True)
        result.update(burst=len(packet),burstMax=max(r for r,e in packet))
    return result


def check(identity,folder,name,prior=None):
    raw=(folder/f'{name}.json').read_bytes()
    if prior is not None:
        assert raw==(prior/f'{name}.json').read_bytes()
    a=json.loads((folder/f'{name}-rx.json').read_bytes())
    d=json.loads(raw)
    assert a['trace']==sha256(raw).hexdigest() and (a['elf'],a['sites'])==identity
    assert d['case']==a['case']==name
    x=[t for t,k,s,r,p,n in d['pulses'] if t>d['commands'][7] and k==0 and r]
    return audit(a,x,inspect(d))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4):
        raise SystemExit(__doc__)
    root,folder,*prior=map(Path,sys.argv[1:])
    identity=linked(root)
    unresolved=0
    for name in ('dry','split','wet'):
        result=check(identity,folder,name,*prior)
        unresolved+=result['unresolved']
        print(name,json.dumps(result),flush=True)
    if unresolved:
        raise SystemExit(f'{unresolved} unresolved windows')
    print('releaseProof=False')
