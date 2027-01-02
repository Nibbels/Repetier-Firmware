"""X44 fan. Audit the one-byte sweep, anchored to two complete seam histories.
Arguments: objdump, 3006 1442 3007 1443 ZIPs, seam A N, phase A N.
"""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import reloc_seam_check as seam
from reloc_seam_body import NEAR,BEGIN,KEYS
from parallel.c.current_join import cost
from parallel.c import planner

def instructions(img):
    for pc,ins,args in [
        (0x2cebc,'lds',('r24','0x062F')),(0x2cec0,'lds',('r25','0x062E')),
        (0x2cec4,'cp',('r24','r25')),(0x2ced6,'sts',('0x062F','r24'))]:
        assert img.code[pc][1:3]==(ins,args)
    for pc,op,target in [(0x2cec6,'brne',0x2ceca),(0x2cec8,'rjmp',0x2cd8a)]:
        assert img.code[pc][1]==op
        ins=int.from_bytes(img.flash[pc:pc+2],'little')
        if op=='brne':delta=(ins>>3)&127;width=7
        else:delta=ins&4095;width=12
        if delta&(1<<(width-1)):delta-=1<<width
        assert pc+2+2*delta==target

def overlap(row,d,fan):
    start,stop=BEGIN,row['stop']
    assert d['start']==row['start']
    for k in KEYS:
        if k=='sent':
            assert d['packets'][43:43+len(row[k])]==row[k]
        elif k=='acked':
            assert d['acks'][43:43+len(row[k])]==row[k]
        elif k=='received':
            assert [[a,c] for a,b,c in d['reads'] if start<=b<stop]==row[k]
        else:
            field={'e_edges':'extruder','eBook':'book'}.get(k,k)
            data=fan[1] if k=='pwm' else d[field]
            assert [v for v in data if start<=(v if k=='commands' else v[0])<stop]==row[k],k
    for k,group in row['rows'].items():
        assert group==[v for v in d['rows'][k] if start<=v[1]<stop],k

def comm(d,frames):
    s=d['start']
    sender=d['sent'];acks=d['acked']
    wire=[]
    assert [r[0] for r in acks[:2]]==[58,59]
    for i,(n,x,y) in enumerate(sender):
        assert n==58+i and y-x==640*len(frames[n])
        earliest=s if not i else sender[i-1][2]
        if i>=5:earliest=max(earliest,acks[i-5][1]+640)
        assert x==earliest
        wire.extend([[x+j*640,c] for j,c in enumerate(frames[n],1)])
    assert d['received']==wire[:len(d['reads'])]==[[a,c] for a,b,c in d['reads']]
    assert len(d['reads'])>=121 and d['sent'][6][0]==64
    heads=[];tails=[];fifo=[];pops=[]
    for t,addr,old,new,pc,q in d['storage']:
        if addr in (0x62e,0x62f):
            seq=heads if addr==0x62e else tails
            assert old==(93+len(seq))%256 and new==(old+1)%256
            assert pc==(0x339fa if addr==0x62e else 0x2ceda)
            seq.append(t)
            assert len(tails)<=len(heads)<=len(tails)+255
        else:
            assert addr==0x16f4
            if (old,new)==(0,1):
                assert pc==0x2db18
                fifo.append(t)
            else:
                assert (old,new)==(1,0) and pc==0x2cc5c
                pops.append(t)
    for (x,y,v),(f,u,t),head in zip(d['reads'],d['rows']['25'],heads,strict=True):
        assert x==f<=u and y==u+33 and head==u+55 and t==u+82 and y-f<1280
    assert len(tails)>=26
    for j in (0,1):
        assert heads[6+19*j]<tails[6+19*j]<fifo[j]<d['commands'][j]<pops[j]
    assert fifo[0]<pops[0]<fifo[1]
    return heads,tails,fifo

def selected(d,gm):
    g=[[t,n,gm[pc],*args] for t,n,pc,*args in d['guards'] if n==59]
    v=planner.decision(g)
    assert v in ('pair','second') and g[0][3]==3 and g[2][5]==6009
    a,b=g[0][0],g[2][0]
    retired=d['retired'][0]
    u=retired[0]
    assert retired[2:5]==[5054,194,561]
    f,i,t=next(v for v in d['rows']['17'] if v[1]<u<v[-1])
    pub,=[t for t,q,pc,n in d['depths'] if pc==0x151be and n==59]
    assert d['commands'][1]<a<b<pub
    c=cost(d,a,b)
    assert c[0]==8989
    if v=='pair':
        assert b+19<=i and retired[1]==3
    else:
        assert a<i<u<b and retired[1]==2
    return v,a,b,i,pub

def cursor(d,heads,tails):
    # The instruction tap precedes execution. SRAM updates use the
    # completion timestamp, so a preceding store at t is visible at t.
    trace=d['cursor']
    assert all(x[0]<y[0] for x,y in zip(trace,trace[1:]))
    for t,pc,r24,r25,h,k in trace:
        assert (h,k)==(93+bisect_right(heads,t),93+bisect_right(tails,t))
    seen=[r for r in trace if r[5]==99]
    read=[0x2cebc,0x2cec0,0x2cec4,0x2cec6]
    take=read+[0x2ceca,0x2ced6]
    retry=read+[0x2cec8,0x2cd8a,0x2cdb8,0x2cd24,0x2cdd6,0x2cdda,
                0x2cdde,0x2cde0,0x2ce5c,0x2ce60,0x2ce64,0x2ce66]
    again=seen[1][4]==99
    assert [r[1] for r in seen]==(retry if again else [])+take
    for attempt in ([seen,seen[-6:]] if again else [seen]):
        tail,head,cp,branch,path=attempt[:5]
        assert head[2]==tail[-1]==99
        assert cp[2:4]==branch[2:4]==path[2:4]==[99,head[4]]
        assert (path[1]==0x2cec8)==(head[4]==99)
    assert seen[-1][2]==100 and seen[-1][0]+2==tails[6]
    f,u,t=d['rows']['25'][6]
    assert f==d['start']+4480
    assert seen[1][0]==(144061300 if again else 144061382)
    if again:
        assert seen[1][0]<f and seen[7][0]>heads[6] and seen[-5][4] in (114,116)
        assert 144070901<=tails[6]<=144072051
    else:
        assert f<=144061300 and t<=seen[1][0] and tails[6]==144061396
    changed=seen[2][4]!=seen[2][3]
    if changed:
        assert again and seen[1][0]+2==u and seen[2][0]==t
        assert seen[2][2:]==[99,99,100,99]
    return again,changed

def verify(d,frames,gm):
    assert 144175000<=d['stop']<=144175026
    assert len(d['acked'])==2 and len(d['sent'])==7 and len(d['reads'])==121
    assert len(d['retired'])==1
    heads,tails,fifo=comm(d,frames)
    again,changed=cursor(d,heads,tails)
    v,a,b,i,pub=selected(d,gm)
    assert again==(v=='second')==(d['start']>=NEAR[1])
    release=[d['retired'][0][0],2 if again else 3,0x31eae,59]
    insert=[pub,3 if again else 4,0x151be,59]
    assert d['depths']==sorted([release,insert])
    assert fifo[1]<a
    if d['start'] in NEAR:
        assert i==144159954 and heads[25]==144073516
        assert tails[6]==(144072051 if again else 144061396)
        assert (a,b)==((144152556,144167928) if again else (144145584,144155821))
    return v,changed,tails[6],max(y-x for x,y,c in d['reads'])

def controls(d,frames,gm):
    load,cp,branch,path=[r for r in d['cursor'] if r[5]==99][1:5]
    head=next(r for r in d['storage'] if r[1:4]==[0x62e,99,100])
    for row,i in ((load,4),(cp,3),(branch,2),(path,1),(head,0),(d['reads'][6],0),
                  (d['sent'][6],1),(d['rows']['25'][6],2),(d['guards'][2],3),(d['depths'][0],1)):
        old=row[i]
        try:
            row[i]+=1
            try:verify(d,frames,gm)
            except AssertionError:continue
            raise RuntimeError('accepted invalid input',row,i)
        finally:row[i]=old
    print('negative controls rejected',10)

def run(dump,oa,on,fa,fn,la,ln,pa,pn):
    seam.stream.bind_pair((oa,on),(fa,fn))
    chk=seam.plan.chk
    placed=chk.verify_map(dump,oa,oa,pa)
    for app,long,short in ((oa,la,pa),(on,ln,pn)):
        assert chk.verify_map(dump,oa,app,short)==placed
        for name in ('map.json','loader.hex'):
            seam.checked_pair(short,long,name)
        img,*_=chk.cap.load(dump,oa,app)
        instructions(img)
    frames=chk.log.transport.profile()
    raw=seam.checked_pair(pa,pn,'phase.jsonl')
    lines=raw.splitlines(keepends=True)
    assert len(lines)==640
    results=Counter()
    changed=[]
    for j,line in enumerate(lines,BEGIN+1):
        d=json.loads(line)
        assert d['start']==j
        if j in NEAR:
            name=str(j)
            assert line==seam.checked_pair(pa,pn,name)
            trace,clock,fan=[json.loads(seam.checked_pair(la,ln,name+ext)) for ext in ('','.clock','.pwm')]
            seam.result(trace,placed,clock,fan)
            overlap(d,trace,fan)
            if j==NEAR[1]:controls(d,frames,placed[3])
        v,moved,t,delay=verify(d,frames,placed[3])
        results[v,t]+=1
        if moved:changed.append(j)
        if j==BEGIN+1:peak=delay
        peak=max(peak,delay)
    assert results=={('pair',144061396):319,('second',144070901):81,
                     ('second',144072025):150,('second',144072051):90}
    assert changed==[144056821,144056822] and peak==626
    digest=sha256(raw).hexdigest()
    assert digest=='8c3983dd2bf9fbbdae7df359763af41ccb0742729629a08b7a7634f5701a2618'
    print('phase',len(lines),'UDR',len(lines)*121,'max',peak,'changed',changed)
    print(results)
    print('SHA256',digest,'releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
