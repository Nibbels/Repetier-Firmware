"""X44 E intervals 17..254, at most one TOV3 consumption per B. See reloc_17.md.

Same arguments as reloc_timer.py. Reuses all of its graph calculations.
"""
from struct import pack
import sys
from unittest.mock import patch
import networkx as nx

import reloc_timer as timer
import solo_handoff as hand


def intervals(img):
    def valid(block,payload):
        c=hand.Cpu(img,q=0)
        c.r[24],c.r[20]=block,len(payload)
        c.setpair(22,0x1840)
        c.mem[0x1840:0x1840+len(payload)]=payload
        c.execute(img.find('EepromZones::validBlock('))
        assert c.trace[-1][0]==hand.RETURN
        return c.r[24]
    def motion(feed):
        return pack('<fffff',feed,8,30,0,0)
    assert not valid(6,pack('<Bff',7,560,3000)) and not valid(17,motion(100))
    fn=img.symbols['Extruder::applyCurrentSettings()']
    start,stop=fn+0x182,fn+0x1e8
    examples=((5,280,25,36),(5,280,53,17),(6,560,25,18),
              (6,560,27,17),(6,560,28,16),(6,560,99,5))
    # Synthetic block inputs for every smaller interval, not a loaded job.
    shorter=tuple((6,250000//(i*99)+1,99,i) for i in range(1,17))
    for mode,step,feed,ticks in examples+shorter:
        data=pack('<Bff',mode,step,3000)
        assert valid(6,data)==valid(17,motion(feed))==1
        assert (ticks-1)*step*feed<250000<ticks*step*feed
        for delta in (0,1,2):
            c=hand.Cpu(img,q=0,direction=1,armed=False,delta=delta)
            obj=img.addr('extruder')
            c.put(img.addr('Extruder::current'),obj,2)
            c.mem[obj+9:obj+17]=data[1:5]+motion(feed)[:4]
            c.put(hand.E+5,254,4)
            c.execute(start,stop=(stop,))
            assert c.trace[-1][0]==stop and c.flag(7)
            assert {img.find('PhysicalEClock::prepareInterval('),img.find('ExtrusionOutput::resetClock(')}<={p for p,_,_ in c.trace}
            assert c.get(hand.E+5,4)==ticks and c.state()==(0,0,0,ticks,1,0,5)
            c.setpair(24,2)
            c.execute(img.find('ExtrusionOutput::setLeadSteps('),masked=True)
            assert c.state()==(2,2,0,ticks if delta<2 else 0,1,0,7)
            assert (c.mem[0x47]-c.mem[0x46])%256==(delta if delta<2 else ticks+1)
            for remaining in ([2] if delta<2 else [])+[1,0]:
                c.vector(21)
                assert [v for _,a,v,t in c.events if a==0x22]==([] if remaining==2 else [80,64])
                assert (c.mem[0x47]-c.mem[0x46])%256==ticks+1
                assert c.state()==(remaining,2,0,0,1,0,7)
            c.vector(21)
            assert c.state()==(0,2,0,0,1,0,5)
        print('E',step,feed,ticks,'retained distances 0,1 and fresh 2',flush=True)


def minimum(img):
    # A paid rearm selection can only start after the previous A has
    # returned. Obtain a lower bound allowing even impossible short paths.
    raw=timer.spacing.irq
    edges={}
    start=img.symbols['__vector_21']
    with patch.dict(raw.VECTORS,{21:start}):
        _,_,_,ends,_=raw.audit(img.flash,21,edges=edges)
    finish,=ends
    g=nx.DiGraph()
    for (p,s),out in edges.items():
        assert not s
        for q,stack in out:
            assert not stack
            g.add_edge(p,q,weight=1+int(img.code[p][1] in ('push','pop','lds','sts')))
    assert img.code[finish][1]=='reti'
    elapsed=nx.shortest_path_length(g,start,finish,weight='weight')+5
    assert elapsed==110 and elapsed+101>=175
    print('COMPA body floor',elapsed,flush=True)


def prices(g,root,ins,labels,cost,target):
    from pwm_sample_state import edge_cycles,operands
    sync,=[a for name,a in labels.items() if 'synchronizeHeaterSamples(' in name]
    snap,=[a for name,a in labels.items() if 'heaterClockSnapshot(' in name]
    def op(pc):
        return ins[pc][1],operands(ins[pc][2])
    calls={u[0] for u in g if ins[u[0]][1]=='call' and target(ins[u[0]][2])==sync}
    sites={snap+d for d in (8,38,60)}
    assert all(ins[p][1]=='call' and target(ins[p][2])==sync and
               op(p-2)==('sbic',('0x18','0')) for p in sites)
    # The third static site would need a further new overflow. Already
    # excluded by the one-new-wrap graph, even if a stale flag is allowed.
    assert calls==sites-{snap+60}
    clear,={u[0] for u in g if op(u[0])==('out',('0x18','r24'))}
    assert op(clear-2)==('ldi',('r24','0x01'))
    assert ins[clear+2][1]=='ret'
    publish,={u[0] for u in g if ins[u[0]][1]=='sts' and
              'temperatureAdcCount' in ins[u[0]][2] and op(u[0])[1][1]=='r1'}
    paths={root:{(0,0,0):0}}
    peaks={}
    for u in nx.topological_sort(g):
        pc=u[0]
        if pc in calls or pc==clear:
            assert {v[0] for v in g.pred[u]}=={pc-2}
        if pc==sync:
            assert {v[0] for v in g.pred[u]}<=calls
        for (tested,n,acks),t in paths.pop(u).items():
            tested+=pc==snap+6
            n+=pc==sync
            acks+=pc==clear
            if pc==publish:
                assert tested==1 and n==acks
            if not g[u]:
                assert ins[pc][1]=='reti' and n==acks
                peaks[n]=max(peaks.get(n,0),t+cost('reti'))
            for v in g[u]:
                record=paths.setdefault(v,{})
                key=tested,n,acks
                record[key]=max(record.get(key,0),t+edge_cycles(ins,cost,target,u,v))
    assert peaks=={0:853,1:982,2:1122},peaks
    assert 4032+1567+14*128<2*4096
    assert 64*4096+4032+1567<65536*256
    print('COMPB by Timer3 acknowledgements',peaks,flush=True)
    return 10+max(peaks[0],peaks[1])


def bound(bmax,raw,switched,fg,fragment,prefix,suffix):
    # First selection to second flag, subsequent flag to flag.
    first=101+18*64+1
    after=18*64+1-48
    later=min(175+18*64+1,119+41*64+1)
    grid=64*((later+63)//64)
    assert (first,after,later,grid)==(1254,1105,1328,1344)
    assert bmax+2<after<=1122+10+2
    assert 2*236+fragment[3]<2*first
    deadline=4032-112
    assert first+2*grid>deadline
    assert 101+17*64+1+2*1280<=deadline  # I=16 fails this sufficient test
    observed={}
    for h,b,tail,shift in ((4032,0,112,0),(8128,1,112,4096),(16384,4,74,0)):
        a=2+(h+262-first)//grid
        j=timer.hold.bounded_returns(raw,b)
        assert (a,j)=={4032:(4,2),8128:(7,3),16384:(13,3)}[h]
        for m in range(1+b//2):
            assert max(1+a+1+m+2+b,a+6+b-m,a+3+b-m+j,1+a+b+2)<=23
        base=111+6+(bmax+690*b if b else 0)+tail-shift
        held=base+suffix[1+b]+raw[1+b+1+j+1]+j*306+404
        if not b:
            def direct(count,charge):
                other=max(fg[count+6]+404,switched[count+3+j]+j*306)
                return charge+max(max(fragment),suffix[4]+other)
            left=deadline-after-2*grid
            assert left==127
            three=direct(3,base+3*236)
            four=direct(4,base-111+left+3*236)
            assert (three,four)==(3946,3967)
            result=max(held,three,four)
            without_fourth=max(held,three)
            gap_work=6+direct(4,0)
        else:
            regular=max(fg)+404
            stop=max(switched)+j*306
            total=max(suffix)+b//2*(400+max(prefix))+max(regular,stop)
            result=max(held,base+a*236+max(max(fragment),total))
        assert result=={4032:3967,8128:3453,16384:15851}[h]
        assert result<(4032 if b<4 else 16384)
        observed[h]=result
        print('E17',h,'held',held,'max',result,'conditional releaseProof=False')
    # D's pilot16 argument at d89b364c, applied to this image's curves.
    first=101+17*64+1
    after=first-101-48
    later=min(175+17*64+1,119+41*64+1,110+first)
    assert (first,after,later)==(1190,1041,1264)
    assert bmax+2<after and max(fragment)<2*after
    assert gap_work==3020<3*after and without_fourth==3946<4032
    for h,n,value in ((8128,7,observed[8128]+4096),(16000,13,observed[16384])):
        assert 2+(h+262-first)//later==n and value<h
    assert 2+(16384+262-first)//later==14
    print('E16',without_fourth,observed[8128],observed[16384],'conditional releaseProof=False')


def main():
    args,ref,images=timer.reloc_clock.inputs(timer=True)
    sys.path.insert(0,str(args.checkout/'tools/task0034'))
    import pwm_sample_state as pwm
    for _,img,_ in images:
        with patch.object(hand,'E',img.addr('Printer::extrusionOutput')):
            intervals(img)
            minimum(img)
    observations=[]
    curves=[]
    diagnostic,short=pwm.diagnostic,timer.short.short
    def observe(z,p,g,root,ins,labels,cost,target):
        observations.append(prices(g,root,ins,labels,cost,target))
        return diagnostic(z,p,g,root,ins,labels,cost,target)
    def collect(*rows):
        short(*rows)
        curves.append(rows)
    with patch.object(timer.reloc_clock,'inputs',return_value=(args,ref,images)), \
         patch.object(pwm,'diagnostic',observe),patch.object(timer.short,'short',collect):
        timer.main()
    assert len(observations)==len(curves)==len(images)
    for price,rows in zip(observations,curves,strict=True):
        bound(price,*rows)


if __name__=='__main__':
    main()
