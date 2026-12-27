"""Measure both guard reads and the following X edge in the N238 local sweep."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from solo_endpoint_binary import packets
from solo_join_sweep import DELAY, GRID, TRACES

BURST=packets()[223]


def analyze(d):
    i=d['index']
    t=d['start']
    assert i in GRID and t==143621339+DELAY+640*i
    assert len(d['reads'])==22
    ages=[]
    for j,((due,at,b),byte) in enumerate(zip(d['reads'],BURST,strict=True),1):
        assert due==t+640*j and byte==b and 33<=at-due<1280
        ages.append(at-due)
    assert all(a[1]<b[1] for a,b in zip(d['reads'],d['reads'][1:]))
    command=d['dispatch']
    assert d['reads'][-1][1]<command==d['commands'][0]
    assert all(a<b for a,b in zip(d['commands'],d['commands'][1:]))
    q=4
    last=147950000
    retired=[]
    pubs=[]
    for when,old,new,pc in d['queue']:
        assert last<when<d['b'] and q==old and abs(new-q)==1 and 0<new<=40
        assert pc==(0x1707a if new>q else 0x28484)
        (pubs if new>q else retired).append(when)
        q=new
        last=when
    assert len(retired)==4 and command<pubs[0]<d['commands'][1]
    assert pubs[0]<d['a']<retired[3]<d['b']
    def depth(when):
        return next((v for a,_,v,_ in reversed(d['queue']) if a<=when),4)
    events=d['probes']
    last=command
    for at,n,pc,q,r,x,z,irq in events:
        assert n==238 and last<at<pubs[0] and q==depth(at) and irq==0
        if pc in (0x170f2,0x175e8):
            assert q==r and at==last+2
        last=at
    pc=[v[2] for v in events]
    assert pc[:2]==[0x170ee,0x170f2]
    first=events[0][0]
    if events[0][3]<3:
        assert pc[2:]==[0x171f4] and first>retired[1]
        decision='first'
    else:
        assert pc[2:4]==[0x175e4,0x175e8] and first<retired[1]
        second=events[2][0]
        assert events[2][5]==2532
        if events[2][3]<3:
            assert pc[4:]==[0x17600,0x17604] and second>retired[1]
            decision='second'
        else:
            assert pc[4:]==[0x175ec] and second<retired[1] and events[-1][5]>0
            decision='join'
    return dict(result=decision,index=i,elapsed=t-143621339,gap=d['b']-d['a'],
                rx=max(ages),publish=pubs[0]-t,lead=retired[3]-pubs[0],depth=depth(command))


def controls(d):
    for key,index,col in [('reads',-1,2),('queue',0,1),('probes',1,4),('probes',-1,2)]:
        other=deepcopy(d)
        other[key][index][col]^=1
        try:
            analyze(other)
        except AssertionError:
            continue
        raise AssertionError((key,index,col))


def report(rows):
    assert [r['index'] for r in rows]==list(GRID)
    assert rows[-GRID.start]['gap']==49214
    for case in ('join','second','first'):
        sub=[r for r in rows if r['result']==case]
        print(case,len(sub),'depths',dict(Counter(r['depth'] for r in sub)))
        for key in ('elapsed','gap','rx','publish','lead'):
            values=[r[key] for r in sub]
            print(key,min(values),max(values))
    for a,b in zip(rows,rows[1:]):
        if a['result']!=b['result']:
            print('change',a['index'],b['index'],a['result'],b['result'],a['gap'],b['gap'])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply completed sweep directory')
    root=Path(sys.argv[1])
    assert sha256((root/'control.json').read_bytes()).hexdigest()==TRACES[8000000]
    assert sha256((root/'grid.jsonl').read_bytes()).hexdigest()=='5f636aad084c0a10abc35aa6f6dec98551b00fb7fe598cdbc1432b30b2193b77'
    records=list(map(json.loads,(root/'grid.jsonl').read_text().splitlines()))
    rows=[]
    for d in records:
        rows.append(analyze(d))
        controls(d)
    report(sorted(rows,key=lambda x:x['index']))
