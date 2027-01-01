"""X44 six paired V1 histories, existing TX at heated controller entry.
Arguments: objdump, 3006, 1442, 3007, 1443, V1 Arduino and Native directories.
"""
from bisect import bisect_left
import json
from pathlib import Path
import sys
import reloc_reg_head as head
import reloc_six as six

R=head.reg.R
H=0x2bcb0
CASES={'ack':(172094637,133,172096174,1,0),
       'gap':(207318280,218,207320218,2,2)}
IDLE=156066079


def credit(d,name):
    r,n,lf,k,axis=CASES[name]
    i=d['controllers'].index([r,k])
    a,b=[row[0] for row in d['temperatures'][2*i:2*i+2]]
    events=[row for row in d['txevents'] if r<=row[0]<=b]
    t,pc,address,_,h,l,ctrl,depth,mask,_=events[0]
    assert (t,pc,address,(h-l)%64,ctrl,depth,mask)==(r,R,R,k,184,40,5)
    assert [(x[0],x[6],x[7]) for x in events if x[2]==H]==[(a,152,40),(b,152,40)]
    assert [x[2] for x in events]==[R]+[198,0x673]*k+[193,H,H]
    off,=[x for x in events if x[2]==193]
    assert off[3:7]==[152,h,h,184]
    tx=[x for x in d['rows']['26'] if r<=x[1]<=b]
    assert len(tx)==k+1 and tx[-1][1]<off[0]<tx[-1][-1]<a
    assert [x[1] for x in tx]==[t for t,_,v in d['txSelections'] if r<=t<=b and v==26]
    tail=[x for x in d['txevents'] if x[2]==198 and x[0]<a][-8:]
    assert bytes(x[3] for x in tail)==f'ok {n}\r\n'.encode()
    assert tail[-k-1][0]<r<tail[-k][0] and tail[-1][0]<off[0]
    assert [n,lf] in d['acks'] and lf==tail[0][0]+640*8
    # ACK(n-1) has already released n+4. No earlier credit for n+5.
    assert [j for j,t in d['acks'] if t<r][-1]==n-1
    assert [j for j,t,e in d['packets'] if t<r][-5:]==list(range(n,n+5))
    p=[row for row in d['packets'] if row[0] in (n+4,n+5)]
    assert len(p)==2 and p[0][-1]<r and p[1]==[n+5,lf+640,lf+640*20]
    assert d['received']==[[f,v] for f,t,v in d['reads']]
    j=bisect_left(d['received'],[r])
    assert d['received'][j-1][0]==p[0][-1] and d['received'][j][0]==lf+1280
    assert d['reads'][j-1][1]<r
    prev=[x for x in d['rows']['25'] if x[0]<r][-1]
    assert prev[0]==p[0][-1] and prev[-1]<r
    assert tx[-1][-1]<lf<lf+640<a
    assert not [x for key in ('book','extruder','retired') for x in d[key] if r<=x[0]<=b]
    z=bisect_left(d['retired'],[r])
    prev,nxt=d['retired'][z-1:z+1]
    assert [i for i in range(3) if prev[i+2]!=nxt[i+2]]==[axis]
    pulses=[x for x in d['pulses'] if x[0]>=r and x[3]]
    assert pulses[0][1]==axis
    count=sum(x[0]<b for x in pulses)
    assert count==(3 if not axis else 0)
    return dict(R=r,ack=n,queue=depth,axis=axis,pulses=count,first=pulses[0][0]-r,
                off=off[0]-r,txReti=tx[-1][-1]-r,lf=lf-r,earliest=lf+640-r,
                margin=lf+640-tx[-1][-1],cli=[a-r,b-r])


def controls(d):
    r,n,lf,k,_=CASES['ack']
    for key,i,j,v in [('acks',d['acks'].index([n,lf]),1,r+100),
                      ('txevents',next(i for i,x in enumerate(d['txevents'])
                                      if x[0]>=r and x[2]==193),3,184),
                      ('reads',bisect_left(d['received'],[r])-1,1,r+1),
                      ('packets',next(i for i,x in enumerate(d['packets']) if x[0]==138),1,r)]:
        row=d[key][i][:]
        row[j]=v
        items=list(d[key]);items[i]=row
        try:credit({**d,key:items},'ack')
        except AssertionError:continue
        raise AssertionError(key)


def run(dump,oa,on,fa,fn,one,two):
    head.archive_pair(dump,(oa,on),(fa,fn))
    x,y=map(six.files,(one,two))
    for files in (x,y):six.digest(files)
    for k in x:assert not x[k].samefile(y[k]) and x[k].read_bytes()==y[k].read_bytes()
    total=seen=0
    queued=[]
    for name in six.PROFILES:
        d=json.loads(x[name].read_bytes())
        obs={r:(q,ctrl) for r,q,ctrl,_,_ in json.loads(x[name+'.open'].read_bytes())}
        points={x[0]:x for x in d['txevents'] if x[2]==R}
        for i,(r,q) in enumerate(d['controllers'][:len(d['grants'])]):
            total+=1
            if q:queued.append((name,r,q))
            if r in obs:
                seen+=1
                e=points[r]
                assert obs[r]==(q,e[6]) and (e[4]-e[5])%64==q and bool(e[6]&32)==bool(q)
            else:
                assert i<3 and not q
            end=d['temperatures'][2*i+1][0]
            assert bool(q)==any(r<=f<=end and v==26 for f,p,v in d['txSelections'])
        if name in CASES:
            print(name,credit(d,name))
            if name=='ack':controls(d)
        if name=='aligned':
            assert points[IDLE][7]==0 and d['commands'][50]<IDLE<d['commands'][51]
            assert any(IDLE<f<IDLE+640 for f,v in d['received'])
    assert (total,seen)==(402,384)
    assert queued==[('aligned',IDLE,15),('ack',172094637,1),('gap',207318280,2)]
    print('hot',total,'ctrl',seen,'queued',queued,'mutants rejected',4,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
