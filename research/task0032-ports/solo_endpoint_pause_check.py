"""Cross-check queue, host credit and pin traces for one changed supply interval."""
from bisect import bisect_right
from pathlib import Path
import json
import sys
import solo_endpoint_print_check as print_check


def inspect(d, ms, reference):
    assert d['ms']==ms and d['mode']=='binary' and d['adc13']==107 and not d['adcLost']
    assert [d[k] for k in ('sender','external','bank','switches')]==[
        reference[k] for k in ('sender','external','bank','switches')]
    raw = d['before']
    assert d['packets'][223][1]==raw+ms*16000 and reference['packets'][223][1]==raw
    assert d['packets'][:223]==reference['packets'][:223]
    assert d['acknowledgements'][:219]==reference['acknowledgements'][:219]
    for key in ('reads','pulses','extruder','controls','x4','grants'):
        assert [x for x in d[key] if x[0]<raw]==[x for x in reference[key] if x[0]<raw]
    if ms==0:
        assert {k:d[k] for k in reference}==reference
    age=print_check.wire(d,True,pause=ms*16000)
    nested,hits=print_check.nested_tx(d)
    assert len(nested)=={0:859,200:859,275:820,500:807}[ms]
    expected=[(56,78,0xec12,114672122,114672196,114672175,114672230,2950,3014,None)]
    if ms==275:
        expected.extend([
            (5027,204,0x2ed9a,148055897,148055971,148055899,148056005,9767,1639,None),
            (5028,52,0x2d290,148056537,148056611,148056539,148056646,9127,999,None)])
        n,begin,end=d['packets'][240-15]
        assert n==240 and begin<hits[1][5]<hits[2][5]<end
    assert hits==expected
    for j,_,_,start,end,done,read,*_ in hits:
        assert d['rows']['25'][j-1][-1]<start<done<end<read
        assert d['rows']['25'][j][-1]<d['reads'][j+1][0]
    ovf=print_check.base.clocks(d)
    times, positions=print_check.base.path(d,print_count=266)
    et, steps, width=print_check.motor(d)
    assert 'Error:' not in d['tx'] and d['tx'].count('X:51.20 Y:0.00 Z:0.20 E:3.20\r\n')==1
    assert d['x4'][0][1] and not d['x4'][-1][1] and d['leaseMask'][-1][1]==0
    assert d['commands'][1]<d['x4'][0][0]<d['x4'][-1][0]
    assert len(d['checkpoints'])==266 and [v for _,v in d['x44']]==[True]
    for i, t in enumerate(d['commands']):
        count=bisect_right(et,t)
        assert d['checkpoints'][i]==[i+1,t,*positions[bisect_right(times,t)],steps[count],count]
    assert d['checkpoints'][264][2:]==[7802,0,254,896,len(et)]
    assert positions[-1]==[7802,0,254] and steps[-1]==896 and width==31
    assert times[-1]<d['commands'][264] and et[-1]<d['commands'][264]
    assert d['states'][-1]['z']==[254,256,0,-2,-2] and d['states'][-1]['cmp']
    x=[(t,sign) for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    assert [sign for t, sign in x]==[False]*1402+[True]*7772
    slots=d['depths']
    depth=0
    publications={n:[] for n in range(15,271)}
    retired=[]
    before=0
    stamp=0
    for t,old,new,pc in slots:
        assert t>stamp and old==depth and 0<=new<=40 and abs(old-new)==1
        stamp=t
        depth=new
        if t<=raw:
            before=new
        if new>old:
            # One G1 may publish four warmups before its motion entry.
            assert pc==0x1707a
            n=bisect_right(d['commands'],t)+7
            publications[n].append(t)
        else:
            assert pc==0x28484
            retired.append((t,new))
    assert depth==0 and max(r[2] for r in slots)==d['sampledDepth']==40
    # A repeat shares the previous queue entry. Independently match each
    # retirement to the number of STEP rises at the corresponding endpoint.
    plan=[]
    repeated=[]
    warm=[]
    for n,pubs in publications.items():
        assert len(pubs) in (0,1,5)
        if not pubs:
            assert plan and plan[-1][0]==n-1 and n-1 not in repeated
            plan[-1]=(n,plan[-1][1])
            repeated.append(n)
            continue
        if len(pubs)==5:
            warm.append(n)
            plan.extend((None,v) for v in pubs[:-1])
        plan.append((n,pubs[-1]))
    assert len(plan)==len(retired)==256-len(repeated)+4*len(warm)
    assert all(front[0] < back[0] for front,back in zip(retired,retired[1:]))
    assert warm[0]==15 and repeated[:2]==[57,223]
    pos=[t for t,_ in x]
    empty=[]
    finished={}
    rises=0
    for (n,pub),(ret,remaining) in zip(plan,retired,strict=True):
        assert pub<ret
        if n is not None:
            rises=1402+int(152.38*(n-14)/5+.5)-30
            finished[n]=ret
        assert bisect_right(pos,ret)==rises,(n,rises,bisect_right(pos,ret))
        if not remaining:
            assert n is not None
            empty.append(n)
    assert empty[-1]==270 and len(empty)==len(warm)
    assert warm[1:]==[n+1 for n in empty[:-1]]
    last=bisect_right(pos,finished[237])
    assert last==1402+6796-30
    left,right=pos[last-1],pos[last]
    pub238=publications[238][-1]
    assert d['packets'][223][2]<pub238<right and left<finished[237]<right
    low=min([before]+[new for t,_,new,_ in slots if raw<t<pub238])
    cut=[t for t,_ in x[1433:-31]]
    assert len(cut)==7710
    # Keep wire start, first warmup, motion publication and STEP distinct.
    sent = d['packets'][223][1]
    at_send = next(new for t,old,new,pc in reversed(slots) if t<=sent)
    idle = max(0, publications[238][0]-finished[237])
    reverse = (len(et)//2-896)//2
    assert (raw,before,len(d['reads']),age,ovf)==(143621339,40,5734,948,1013)
    assert repeated==[57,223,265] and warm==([15,238] if ms==500 else [15])
    assert (at_send,low,idle,right-left,cut[-1]-cut[0],reverse)=={
        0:   (40,39,      0,   4170,26566895, 7),
        200: (15,14,      0,   4093,27324774, 7),
        275: ( 3, 2,      0,  49214,28094749,20),
        500: ( 0, 0,3168381,3618019,31342910,15)
    }[ms]
    if ms==500:
        assert finished[237]-raw==4889064 and publications[238][0]-sent==57445
    return dict(pauseMs=ms, start=raw, before=before, atSend=at_send, low=low,
        empty=empty[:-1], emptyClocks=idle, nested=len(nested), overlaps=len(hits),
        warm=warm, repeat=repeated, slots=len(plan),
        gap=right-left,maxGap=max(b-a for a,b in zip(cut,cut[1:])),
        duration=cut[-1]-cut[0], rx=age, ovf=ovf, reverse=reverse,
        zMargin=d['commands'][264]-max(t for t,axis,_,rise,*_ in d['pulses'] if axis==2 and rise),
        eMargin=d['commands'][264]-et[-2],releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('Supply binary.json and four pause traces in order 0, 200, 275, 500')
    reference=json.loads(Path(sys.argv[1]).read_bytes())
    print_check.check(reference,'binary')
    for ms,name in zip((0,200,275,500),sys.argv[2:],strict=True):
        print(json.dumps(inspect(json.loads(Path(name).read_bytes()),ms,reference)))
