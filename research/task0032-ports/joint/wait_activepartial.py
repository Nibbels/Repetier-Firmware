"""X44 #2995, exclude the empty partial-frame timeout under arbitrary V2 splits."""
from collections import Counter
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activereplay as d, wait_activeloss as loss

PERIOD,STEP,READ,RX = 16384,640,1279,82
LAST = 0x217


def millis(n):
    if type(n) is not int or n<0:
        raise ValueError('Bad duration')
    # One carry plus even a fresh release at the left endpoint.
    k = 2+n//PERIOD
    return k+(124+3*k)//125


def budget(length):
    if type(length) is not int or not 2<=length<=96:
        raise ValueError('Bad V2 size')
    tail = (length-1)*STEP+READ+RX
    limit = 194*PERIOD-1-tail
    assert millis(limit+tail)==200 and millis(limit+tail+1)==201
    return dict(firstEnd=limit,tail=tail,positiveMs=200-millis(tail))


def splits():
    counts = Counter(map(len,d.gap.PACKETS))
    assert counts=={22:256,10:2,14:1}
    d.direct.suffix(d.gap.PACKETS)
    parts = 0
    for length,n in counts.items():
        # A nonempty piece advances the cursor by any positive number
        # of bytes. Empty visits keep the same prefix and cannot retire.
        paths = [1]
        for j in range(1,length+1):
            paths.append(sum(paths))
            if j<length:
                assert j*STEP+READ+RX<=budget(length)['tail']
        assert paths[-1]==1<<(length-1)
        parts += paths[-1]*n
    return dict(partitions=parts,sizes={k:budget(k) for k in counts})


def anchors(ins):
    op = partial(d.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0x8b54,'in r18, 0x3f','cli ','lds r22, 0x04a9','lds r23, 0x04aa',
        'lds r24, 0x04ab','lds r25, 0x04ac','out 0x3f, r18','ret ')
    row(0xa6c4,'lds r19, 0x04a8','ldi r18, 0x03','add r18, r19','cpi r18, 0x7d',
        'brcc .+48','adiw r24, 0x01','adc r26, r1','adc r27, r1','sts 0x04a8, r18')
    row(0xa700,'ldi r18, 0x86','add r18, r19','adiw r24, 0x02','adc r26, r1',
        'adc r27, r1','rjmp .-54')
    for p,out,reg,addr in ((0xa6b4,0xa6da,24,d.NOW),(0xf572,0xf5f2,24,LAST)):
        for i in range(4):
            row(p+4*i,f'lds r{reg+i}, 0x{addr+i:04x}')
            row(out+4*i,f'sts 0x{addr+i:04x}, r{reg+i if addr==d.NOW else 12+i}')
    row(0xf556,'call 0x8b54','movw r12, r22','movw r14, r24','lds r25, 0x0626',
        'lds r24, 0x0627','cpse r25, r24','rjmp .+104','lds r24, 0x0720','cpse r24, r1')
    row(0xf582,'movw r20, r14','movw r18, r12','sub r18, r24','sbc r19, r25',
        'sbc r20, r26','sbc r21, r27','movw r26, r20','movw r24, r18',
        'lds r18, 0x021f','sbrs r18, 7','rjmp .+10','lds r18, 0x0724','and r18, r18',
        'brne .+2','rjmp .+244')
    row(0xf5e4,'lds r25, 0x0626','lds r24, 0x0627','cp r25, r24','brne .+2','rjmp .-224')
    row(0xf6ac,'lds r24, 0x0aa2','subi r24, 0x01','cpi r24, 0x06','brcc .+52')
    row(0xf6ee,'call 0x815e')
    d.anchors(ins)
    loss.anchors(ins)


def linked(ins,irq,g,r,c):
    from pwm_sample_state import edge_cycles
    op = partial(d.fault.dms.axes.op,ins)
    anchors(ins)
    d.fault.reject_changes(anchors,ins,{0xf55e:'r25, 0x0627',0xf5e4:'r25, 0x0627',
        0xf586:'r19, r24',0xf5f2:'0x0217, r13',0xa6cc:'r18, 0x7c',0x8b58:'r22, 0x04a8'})
    writes = partial(d.marker.writes,op,ins)
    assert writes(0x4a8)=={0xa6d6}
    for i in range(4):
        assert writes(d.NOW+i)=={0xa6da+4*i}
        assert writes(LAST+i)=={p+4*i for p in (0xf5b6,0xf5f2,0xf6d8,0xf6f2)}
    watched = {*range(0x4a8,0x4ad),*range(LAST,LAST+4)}
    assert not any(watched&targets for targets in d.marker.objects.expected().values())
    d.chain(r,0xf556,0xf55a,0xf55c,0xf55e,0xf562,0xf566,0xf56a,0xf56e,0xf572)
    d.chain(r,0xf5e4,0xf5e8,0xf5ec,0xf5ee,0xf5f2,0xf5f6,0xf5fa,0xf5fe)
    d.chain(r,0xf5a4,0xf5a6,0xf5a8,0xf5aa,0xf5ac,0xf5b0,0xf5b2)
    assert r[0xf5a4]=={0xf598,0xf5a0}
    assert g[0xf566]=={0xf568,0xf56a} and g[0xf5ee]=={0xf5f0,0xf5f2}
    assert c[0xf5b2]==d.REQUEST and c[0xf556]==0x8b54
    local = d.marker.local
    # In a healthy readFrame, data retirement requires the stamp.
    assert 0xf65e in local(g,[d.gap.READ])
    for stop in (0xf556,0xf55e,0xf5e4,0xf5f2,0xf5fe):
        assert 0xf65e not in local(g|{stop:set()},[d.gap.READ])
    assert 0xf5b2 not in local(g|{0xf566:{0xf568}},[d.gap.READ])
    assert not {0xf5b2,0xf65e}&local(g|{0xf556:set()},[d.gap.READ])
    # Clock until positive head. At most one interrupt per instruction.
    # Treat a possible 'wait' print separately from the visible own cycles.
    @cache
    def cycles(p,q):
        return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
    def price(end,wait):
        gates = {0xf566:0xf56a,0xf5ac:0xf5ae,0xf6b4:0xf6ea}
        if not wait:
            gates[0xf6a8] = 0xf6aa
        assert all(q in g[p] for p,q in gates.items())
        @cache
        def walk(p,stop):
            if p==stop:return (2,1)
            if not g[p]:
                assert ins[p][1]=='ret' and irq['cost']('ret')==5
                return (5,1) if stop is None else None
            if p==0xf512:return None
            a,b = (0,0)
            if p in c:
                assert p in (0xf5d2,0xf6ee)
                if p!=0xf6ee:
                    a,b = walk(c[p],None)
            ways = [(cycles(p,q)+w[0]+a,1+w[1]+b) for q in g[p] if q==gates.get(p,q)
                    and (w:=walk(q,stop))]
            return tuple(map(max,zip(*ways))) if ways else None
        own,n = walk(0xf55a,end)
        return own+14,n+1   # four LDS, OUT, RET. Include an offer before RET.
    # UDR to publication on the healthy RX path, charging the full read.
    path = (0x29f80,0x29f84,0x29f88,0x29f8a,0x29f8c,0x29fac,0x29fb0,0x29fb2,
            0x29fb4,0x29fb8,0x29fba,0x29fc4,0x29fc6,0x29fc8,0x29fca,0x29fcc,0x29fd0)
    assert sum(cycles(p,q) for p,q in zip(path,path[1:]))<=RX
    times = [price(0xf55e,False),price(0xf5e4,False),price(0xf5e4,True)]
    assert times==[(18,4),(109,61),(131,72)]
    return dict(profile=times,**splits())


def races(img,ins,irq):
    from pwm_sample_state import edge_cycles
    @cache
    def cycles(p,q):
        return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
    class Arrival(d.room.Trial):
        inject = None
        def boundary(self,pc):
            # Supply the first byte AFTER the first head sample. A stale
            # positive second sample can arm a timeout on the next visit.
            if self.inject is not None and pc==0xf562:
                head = self.get(loss.HEAD)
                self.put(d.gap.RX+head,d.gap.PACKETS[0][0])
                self.put(loss.HEAD,(head+1)&255)
                self.put(d.NOW,self.inject,4)
                self.inject = None
            super().boundary(pc)
    for since in (0,0xfffffff0):
        for age in (200,201):
            cpu = Arrival(img)
            cpu.trace,cpu.events = [],[]
            cpu.put(d.tx.B,0x98)
            cpu.put(d.NOW,since,4)
            assert d.feed(cpu,cycles,b'N14 M110*22\n')==b'ok\r\n'
            d.consume(cpu,cycles)
            cpu.inject = (since+age)&0xffffffff
            assert not d.feed(cpu,cycles,b'') and cpu.inject is None
            assert cpu.get(d.gap.FRAME)==1 and cpu.get(LAST,4)==since
            assert not d.feed(cpu,cycles,b'')
            assert cpu.get(d.PHASE)==(4 if age>200 else 0)
            assert (0xf5b2 in {p for p,t,f in cpu.trace})==(age>200)
    return 4


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    img = d.tx.w.cold_boot.linked.Image(archive,d.tx.w.image.BOARD)
    def inspect(ins,irq,*args):
        return dict(**linked(ins,irq,*args),races=races(img,ins,irq))
    with patch.object(d.fault,'check_graph',inspect):
        result = d.fault.prepare(archive,root)
    return dict(**result,archive=d.fault.m.ARCHIVE,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVEPARTIAL',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
