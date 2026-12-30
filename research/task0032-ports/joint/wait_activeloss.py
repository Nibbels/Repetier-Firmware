"""X44 #2995. What can set the low loss bits before a transport cut?"""
from contextlib import redirect_stdout
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activedirect as direct, wait_actual as actual, wait_margins as margins

fault,marker,job = direct.fault,direct.marker,direct.job
HEAD,TAIL,LOSS = 0x626,0x627,0x629


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    for addr,owners in ((HEAD,{0x29fcc,0x2a0ec}),(TAIL,{0xf65e,0x1068c,0x2a0e8}),
                        (LOSS,{0x29f90,0x1069e,0x29f5e,0x2a100})):
        assert marker.writes(op,ins,addr)==owners
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
        return pc
    row(0x2a0e8,'sts 0x0627, r1','sts 0x0626, r1')
    row(0x10688,'lds r24, 0x0626','sts 0x0627, r24')
    row(0xf644,'lds r24, 0x0627','lds r25, 0x0626','cp r24, r25','brne .+2',
        'rjmp .-320','mov r30, r24','ldi r31, 0x00','subi r30, 0xda','sbci r31, 0xfa',
        'ld r22, z','subi r24, 0xff','sts 0x0627, r24')
    assert row(0x29f7c,'lds r24, 0x00c0','lds r18, 0x00c6','lds r25, 0x0629',
        'andi r24, 0x1c','or r24, r25','breq .+30','cpse r25, r24','sts 0x0629, r24')==0x29f94
    assert row(0x29fac,'lds r30, 0x0626','ldi r24, 0x01','add r24, r30','lds r25, 0x0627',
        'cpse r24, r25','rjmp .+8','lds r24, 0x0629','ori r24, 0x01','rjmp .-52',
        'ldi r31, 0x00','subi r30, 0xda','sbci r31, 0xfa','st z, r18','sts 0x0626, r24',
        'rjmp .-62')==0x29fd2
    assert all(op(pc)[0] not in ('sei','call','rcall','icall','eicall')
               for pc in ins if 0x29f64<=pc<0x29fd2)
    assert [op(pc) for pc in ins if 0x29f64<=pc<0x29fd2 and op(pc)[0]=='out']==[
        ('out','0x3b, r0'),('out','0x3f, r0')]


def accept(h,t,flags,status):
    """Atomic RX path. A marker alone discards without adding a low bit."""
    if not all(type(v) is int and 0<=v<=255 for v in (h,t,flags,status)):
        raise ValueError('Expected unsigned bytes')
    state = flags|(status&28)
    if state:
        return h,state
    nxt = (h+1)&255
    return (h,1) if nxt==t else (nxt,0)


def transitions():
    for h in range(256):
        assert (h-0xfada)&65535==0x526+h<HEAD
        for t in range(256):
            new,loss = accept(h,t,0,0)
            n = (h-t)&255
            assert loss==int(n==255) and (new-t)&255==min(255,n+1)
            if n:
                # The read may span further publications. The slot stays
                # occupied until the single foreground tail store.
                assert (h-((t+1)&255))&255==n-1
    for flags in range(256):
        for status in range(256):
            for tail in (0,1):
                _,loss = accept(0,tail,flags,status)
                assert loss&flags==flags and loss&(status&28)==status&28
                assert (loss^flags)&127==((status&28)&~flags or int(not flags and tail==1))
                assert loss&128==flags&128
    return dict(capacity=255,positions=65536,flagCases=131072)


def profile():
    assert len(job.moves())==257
    with patch.object(job.binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        host = job.binary.Stream(None,None,None)
    direct.suffix(host.packets)
    return b''.join(host.batches[:2]),host.packets


def credit(sizes,window):
    """Upper bound for all prefixes. Each ACK implies consumption through its frame."""
    if type(window) is not int or window<=0 or not sizes or any(type(n) is not int or n<=0 for n in sizes):
        raise ValueError('Expected positive packet lengths and window')
    return max(sum(sizes[i:i+window]) for i in range(len(sizes)))


def histories(root,pre,packets):
    wire = pre+b''.join(packets)
    seen = []
    for ms,(pin,obs) in actual.PINS.items():
        d = actual.load(root/f'pause-{ms}.json',pin)
        pub,_,_ = actual.replies(d,actual.load(root/f'pause-{ms}.obs',obs))
        margins.host(d)
        reads = d['reads']
        assert d['ms']==ms and len(reads)==len(wire)==5734 and bytes(v for _,_,v in reads)==wire
        assert [(a,v) for a,_,v in reads]==[tuple(x) for x in d['received']]
        assert all(a<=b<a+1280 for a,b,v in reads)
        assert all(u-a>=640 and b<t for (a,b,_),(u,t,_) in zip(reads,reads[1:]))
        i = len(pre)
        gaps = []
        for (n,start,stop),frame in zip(d['packets'],packets,strict=True):
            for j in range(len(frame)):
                assert reads[i+j][0]==start+640*(j+1)
            i += len(frame)
            assert reads[i-1][0]==stop
            gaps.append(pub[n]-reads[i-1][1])
        assert min(gaps)>0 and i==len(reads)
        seen.append([ms,min(gaps),max(b-a for a,b,_ in reads)])
    return seen


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xf64e:'.+4',0xf65c:'r24, 0xfe',0x29f80:'r18, 0x00c0',
         0x29f88:'r24, 0x18',0x29fb8:'r25, r24',0x29fc0:'r24, 0x02',0x29fcc:'0x0627, r24'})
    with redirect_stdout(sys.stderr):
        marker.solo_tx_marker.verify(ins,irq['target'])
    direct.chain(r,0xf644,0xf648,0xf64c,0xf64e,0xf652,0xf654,0xf656,0xf658,0xf65a,0xf65c,0xf65e)
    direct.chain(r,0x10676,0x10678,0x1067c,0x10680,0x10684,0x10688,0x1068c)
    pre,packets = profile()
    sizes = list(map(len,packets))
    assert sizes==[22]*256+[10,10,14] and len(pre)==68
    peak = credit(sizes,5)
    assert peak==110 and peak+len(pre)==178<255
    assert credit(sizes,11)==242<255<credit(sizes,12)
    return dict(archive=fault.m.ARCHIVE,ring=transitions(),wire=len(pre)+sum(sizes),window=5,
            binary=peak,withPrelude=peak+len(pre),statusMask=28,lowMask=127,
            simulated=histories(traces,pre,packets),conditional=True,releaseProof=False,
            unconditionalPairReduction=0,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_ACTIVELOSS',json.dumps(run(*(Path(x).resolve() for x in sys.argv[1:])),sort_keys=True))
