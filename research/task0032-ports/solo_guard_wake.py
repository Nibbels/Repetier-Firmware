"""Linked Z wake state in four. Same arguments and queue assumptions as solo_guard_axes."""
from collections import defaultdict
from pathlib import Path
import sys
from typing import NamedTuple
import networkx as nx
import solo_guard_axes as axes

HOME,AWAKE,READY=0x0487,0x0672,0x0673
COLD={0x36c84:0x36c98}
LAST=0x30d86


def predecessors(ins,irq):
    from pwm_sample_state import SKIP
    # Code addresses include call entries and the post-return successor.
    # As in the previous queue analysis, require valid calls and stack.
    pred=defaultdict(set)
    for p,(w,op,arg) in ins.items():
        q=p+w
        if op in ('rjmp','jmp','rcall','call') or op.startswith('br'):
            pred[irq['target'](arg)].add(p)
        if op in SKIP and q in ins:
            pred[q+ins[q][0]].add(p)
        if op not in ('jmp','rjmp','ret','reti','ijmp','eijmp'):
            pred[q].add(p)
    return pred


class WakeLayout(NamedTuple):
    """Linked group starts. Check every internal offset and branch on the supplied image."""
    data: int
    reset: int
    mask_e: int
    publish: int
    check_stop: int
    check_run: int
    wake: int
    ready: int
    irq_count: int


FOUR = WakeLayout(0x3c65e, 0x6786, 0xce42, 0x131cc, 0x394f0, 0x1a9f4, 0x36836, 0x36c44, 8710)


def initial(folder, layout=FOUR):
    # The homed byte is in .data. Bind it to the verified flash image,
    # including the data load address in the linked startup sequence.
    assert 0<=layout.data<0x40000
    address=layout.data+HOME-0x200
    base=0
    values=[]
    for line in (folder/'RF2000-X44/build/Repetier.ino.hex').read_text().splitlines():
        assert line.startswith(':')
        rec=bytes.fromhex(line[1:])
        assert len(rec)==rec[0]+5 and sum(rec)%256==0
        data=rec[4:-1]
        if rec[3] in (2,4):
            base=int.from_bytes(data,'big')<<(4 if rec[3]==2 else 16)
        elif rec[3]==0:
            offset=address-base-int.from_bytes(rec[1:3],'big')
            if 0<=offset<len(data):
                values.append(data[offset])
    assert values==[0]


def owners(h,ins,irq,layout=FOUR):
    """Induction on direct stores. H => R => W, for the Z bit only."""
    pred=predecessors(ins,irq)
    pub,wake,ready=layout.publish,layout.wake,layout.ready
    def op(p):
        return axes.operation(ins,p)
    def target(p):
        return irq['target'](ins[p][2])
    def chain(*pcs):
        for p,q in zip(pcs,pcs[1:]):
            assert pred[q]=={p}, (hex(q),pred[q])
    def interval(a,b):
        return [p for p in range(a,b+1,2) if p in ins]
    writes=defaultdict(set)
    for p in ins:
        if ins[p][1]=='sts':
            writes[int(op(p)[1].split(',')[0],0)].add(p)
    assert writes[HOME]=={pub+0x80,0x200fc}
    assert writes[READY]=={layout.reset+0x4,layout.mask_e,0x22720,0x227ee,0x22906,wake+0xb8}
    assert writes[AWAKE]=={layout.reset,layout.mask_e+0xa,0x2272a,0x227f8,0x22910,wake+0x70}

    # Boot with unreferenced Z. The only foreground publication of H
    # requires R=1 and runs under CLI. The alternative skips the store.
    assert op(0x5094)==('eor','r1, r1') and target(0)==0x5094
    for p,r,value in ((0x50be,18,0x17),(0x50c0,26,0xa8),(0x50c2,27,4),
                      (0x50ce,17,4),(0x50d0,26,0),(0x50d2,27,2),
                      (0x50d4,30,layout.data&255),(0x50d6,31,layout.data>>8&255),(0x50d8,16,layout.data>>16)):
        assert op(p)==('ldi',f'r{r}, 0x{value:02x}')
    assert 0x4a8<=AWAKE<READY<0x17d5 and 0x200<=HOME<0x4a8
    assert [op(p)for p in (0x50c6,0x50c8,0x50ca,0x50da,0x50de,0x50e0,0x50e2,0x50e4)]==[
        ('st','x+, r1'),('cpi','r26, 0xd5'),('cpc','r27, r18'),('out','0x3b, r16'),
        ('elpm','r0, z+'),('st','x+, r0'),('cpi','r26, 0xa8'),('cpc','r27, r17')]
    assert target(0x50cc)==0x50c6 and target(0x50e6)==0x50de
    assert op(layout.reset)==('sts','0x0672, r1') and op(layout.reset+0x4)==('sts','0x0673, r1')
    assert op(pub)==('cli','') and op(pub+0x12)==('lds','r24, 0x0673')
    assert op(pub+0x16)==('sbrs','r24, 2') and target(pub+0x18)==pub+0xb8
    assert op(pub+0x7e)==('ldi','r25, 0x01') and op(pub+0x80)==('sts','0x0487, r25')
    chain(pub,pub+0x2,pub+0x6,pub+0xa,pub+0xe,pub+0x12,pub+0x16,pub+0x1a,
          *interval(pub+0x1e,pub+0x80))
    assert {ins[p][1] for p in interval(pub+0x1e,pub+0x80)}<={'cli','sts','in','ldd','ldi'}
    assert ins[pub+0xa][1]=='call' and target(pub+0xa)==layout.check_stop

    # Masked writes for E, X and Y preserve bits 2 of both bytes.
    for p,mask in ((layout.mask_e,0xe7),(0x22720,0xfe),(0x227ee,0xfd),(0x22906,0xfb)):
        for pc,addr in ((p,READY),(p+10,AWAKE)):
            chain(pc-6,pc-2,pc)
            assert op(pc-6)==('lds',f'r24, 0x{addr:04x}')
            assert op(pc-2)==('andi',f'r24, 0x{mask:02x}')
            assert op(pc)==('sts',f'0x{addr:04x}, r24')
        assert bool(mask&4)==(p!=0x22906)

    # Disable Z passes {-1,-1,0} to setHomed. Follow the three actual
    # equality decisions up to the zero write before clearing R and W.
    chain(*interval(0x228e8,0x228fc),*interval(0x22900,0x22910))
    assert [op(p) for p in (0x228e8,0x228ea,0x228ec,0x228ee)]==[
        ('ldi','r20, 0x00'),('ldi','r22, 0xff'),('ldi','r24, 0xff'),('call','0x200ac')]
    assert [op(p) for p in interval(0x200b2,0x200b6)]==[
        ('mov','r29, r24'),('mov','r28, r22'),('mov','r17, r20')]
    for p,register,dst in ((0x200b8,24,0x200d4),(0x200d4,28,0x200f0),(0x200f0,17,0x20112)):
        assert op(p)==('cpi',f'r{register}, 0xff')
        assert ins[p+2][1]=='breq' and target(p+2)==dst
    assert op(0x200f4)==('call',hex(layout.check_stop))
    assert op(0x200fa)==('cli','') and op(0x200fc)==('sts','0x0487, r1')
    assert [op(p) for p in (0x228f4,0x228f6)]==[('cli',''),('call',hex(layout.check_run))]
    for a,b in ((layout.check_stop,layout.check_stop+0x1a),(layout.check_run,layout.check_run+0x12)):
        for pc in interval(a,b):
            assert ins[pc][1] in 'lds ldi and subi cpi brcs brcc breq ret'.split()
            if ins[pc][1].startswith('br'):
                assert a<=target(pc)<=b

    # Remaining wake updates only add bits to W or copy W to R.
    # No intervening writes to r18 between the load and its use.
    # Both wake transactions start under CLI. millis saves and restores
    # SREG and cannot introduce a nested update.
    assert op(wake)==('cli','') and op(0x23682)==('in','r18, 0x3f')
    assert op(0x23684)==('cli','') and op(0x23696)==('out','0x3f, r18')
    assert all(op(pc)[0]=='lds' and not op(pc)[1].startswith('r18,')
               for pc in interval(0x23686,0x23692))
    todo=[wake+0x70,wake+0xb8]
    covered=set()
    while todo:
        pc=todo.pop()
        if pc in covered or pc==wake:
            continue
        covered.add(pc)
        code,arg=op(pc)
        assert pred[pc] and wake<pc<=wake+0xb8
        assert code not in ('sei','out','st','std','icall','eicall','rcall')
        if code=='call':
            assert target(pc)==0x23682
        todo.extend(pred[pc])
    chain(*interval(wake+0x62,wake+0x70))
    assert op(wake+0x62)==('lds','r18, 0x0672') and op(wake+0x6e)==('or','r18, r28')
    assert op(wake+0x70)==('sts','0x0672, r18')
    chain(*interval(wake+0x8a,wake+0xb8))
    assert op(wake+0x8a)==('lds','r18, 0x0672') and op(wake+0xb8)==('sts','0x0673, r18')
    for start,stop in ((wake+0x66,wake+0x6c),(wake+0x8e,wake+0xb6)):
        for pc in interval(start,stop):
            code,arg=op(pc)
            assert code in 'mov com and breq lds cp sub sbc cpi cpc brcs'.split()
            assert not arg.startswith('r18,') or code=='cp'

    # H is not published by an IRQ. This prevents a re-home between
    # the foreground clear and physical shutdown, even if IRQs reopen.
    from pwm_sample_state import SKIP
    assert {v for v in range(1,57) if target(4*v)!=0x2001e}=={17,21,22,23,25,26,32,33}
    assert target(4*32)==target(4*33)
    todo=[4*v for v in (17,21,22,23,25,26,32)]
    seen=set()
    while todo:
        p=todo.pop()
        if p in seen:
            continue
        seen.add(p)
        w,code,arg=ins[p]
        assert code not in ('icall','eicall','ijmp','eijmp')
        if code in ('ret','reti'):
            continue
        if code in ('call','rcall','jmp','rjmp') or code.startswith('br'):
            todo.append(target(p))
            if code in ('jmp','rjmp'):
                continue
        if code in SKIP:
            todo.append(p+w+ins[p+w][0])
        todo.append(p+w)
    assert len(seen)==layout.irq_count and seen&(writes[HOME]|writes[AWAKE]|writes[READY])=={wake+0xb8,wake+0x70}
    print('WAKE',len(seen),'H => R => W')

    # R=0 forces H=0. All contexts leading to this test are closed.
    chain(ready,ready+0x4,ready+0x6,ready+0x3a,ready+0x3e,ready+0x40)
    assert [op(p)for p in (ready,ready+0x4,ready+0x3a,ready+0x3e)]==[
        ('lds','r24, 0x0673'),('sbrs','r24, 2'),('lds','r24, 0x0487'),('and','r24, r24')]
    assert ins[ready+0x40][1]=='breq' and target(ready+0x40)==ready+0x54
    assert not any(u[-1] for u in h if u[0] in (ready,ready+0x4,ready+0x6,ready+0x3a,ready+0x3e,ready+0x40))


def cooldown(h,mask,ins,irq):
    """If the first A disables and Timer1 re-enables it, no cooldown remains."""
    from pwm_sample_state import SKIP
    def op(p):
        return axes.operation(ins,p)
    def target(p):
        return irq['target'](ins[p][2])
    def four(p,register,addr):
        for i in range(4):
            assert op(p+4*i)==('lds',f'r{register+i}, 0x{addr+i:04x}')
    def test(p):
        assert [op(p+2*i)for i in range(3)]==[
            ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1')]

    # Rebuild A, including the loop. The disarm without a fault
    # requires zero cooldown. The fault disarm has four possible causes.
    a=nx.DiGraph()
    todo=[target(84)]
    while todo:
        p=todo.pop()
        if p in a and a.out_degree(p):
            continue
        w,code,arg=ins[p]
        if code=='reti':
            continue
        assert code not in ('jmp','ret','call','icall','rcall','ijmp','eijmp','sei')
        nxt=p+w
        children=[nxt] if code!='rjmp' else []
        if code=='rjmp' or code.startswith('br'):
            children.append(target(p))
        if code in SKIP:
            children.append(nxt+ins[nxt][0])
        a.add_edges_from((p,q) for q in children)
        todo.extend(children)
    assert op(0x25ada)==('sts','0x006e, r18') and op(0x25bf4)==('sts','0x006e, r24')
    assert op(0x25a14)==('lds','r18, 0x0a45')
    four(0x25a18,24,0x0a3a)
    for p,address in ((0x25a2c,0x0809),(0x25a34,0x0aa2)):
        assert op(p)==('lds',f'r18, 0x{address:04x}')
    for p in (0x25a28,0x25a30,0x25a38):
        assert op(p)==('cpse','r18, r1') and target(p+2)==0x25a9a
    test(0x25a3c)
    assert ins[0x25a42][1]=='breq' and target(0x25a42)==0x25aa4
    four(0x25a44,24,0x0a3e)
    test(0x25a54)
    assert ins[0x25a5a][1]=='brne' and target(0x25a5c)==0x25b14
    for p in (0x25ada,0x25bf4):
        assert not nx.has_path(nx.restricted_view(a,[0x259d0],[]),target(84),p)
    assert not nx.has_path(nx.restricted_view(a,[0x25a9a,0x25aa4],[]),target(84),0x25ada)
    assert not nx.has_path(nx.restricted_view(a,[0x25a5c],[]),target(84),0x25bf4)
    for p,q in ((0x25a14,0x25a28),(0x25a28,0x25a2c),(0x25a2c,0x25a30),
                (0x25a30,0x25a34),(0x25a34,0x25a38),(0x25a38,0x25a3c),
                (0x25a3c,0x25a42),(0x25a42,0x25a44),(0x25a44,0x25a5a)):
        while p<q:
            nxt=min(p+ins[p][0] if p not in (0x25a28,0x25a30,0x25a38) else p+4,q)
            assert set(a.pred[nxt])=={p}
            p=nxt
    assert set(a.pred[0x25a9a])=={0x25a2a,0x25a32,0x25a3a}
    assert set(a.pred[0x25aa4])=={0x25a42,0x25aa2}
    assert set(a.pred[0x25a5c])=={0x25a5a}
    # None of the variables can be changed on the way out of A.
    for cut in (0x25ada,0x25bf4):
        relevant=nx.ancestors(a,cut)|nx.descendants(a,cut)
        for pc in relevant:
            code,arg=op(pc)
            assert code not in ('st','std','lac','las','xch','lat')
            if code=='sts' and pc!=0x259fc:
                addr=int(arg.split(',')[0],0)
                assert addr not in {0x0a45,0x0809,0x0aa2,*range(0x0a3a,0x0a3e)}
                if cut==0x25bf4:
                    assert addr not in range(0x0a3e,0x0a42)
    assert 0x259fc not in nx.descendants(a,0x25a14)

    # In a pair the first selection is at 0x30d8a. queue.arms already
    # established that every enable in this prefix is before selection two.
    start,=(u for u in h if u[0]==0x30d8a)
    closed=nx.subgraph_view(h,filter_node=lambda u:u in mask or u==start)
    arms={u for u in nx.descendants(closed,start) if u[0]==axes.ARM}
    assert len(arms)==2 and {u[1][-1]for u in arms}=={0x30ebc,0x30f5c}
    span=nx.descendants(h,start)&set.union(*(nx.ancestors(h,u)for u in arms))
    assert len(span)==275 and not any(u[-1] for u in span)
    for u in span:
        code,arg=op(u[0])
        assert code not in ('st','std','lac','las','xch','lat')
        if code=='sts':
            assert int(arg.split(',')[0],0) in {0x006e,0x043a,0x0a35,0x0a36,
                                               *range(0x07de,0x07e2),*range(0x0a3e,0x0a42)}
        if u[0] in (0x1e0cc,0x1e0d0,0x1e0d4,0x1e0d8):
            # A write within startTimer necessarily leads to its enable.
            assert {v[0] for v in nx.descendants(h,u) if v in arms and v[1]==u[1]}=={axes.ARM}
    # Verify r1 on the Timer1 prefix. A saves and restores r1.
    todo=[start]
    seen=set()
    while todo:
        u=todo.pop()
        if u in seen:
            continue
        seen.add(u)
        code,arg=op(u[0])
        if (code,arg)==('eor','r1, r1'):
            continue
        assert not code.startswith(('mul','fmul')) and (not arg.startswith('r1,') or code in ('cp','cpc'))
        assert not (code=='movw' and arg.startswith('r0,')) and (code,arg)!=('pop','r1')
        assert h.pred[u]
        todo.extend(h.pred[u])
    assert len(seen)==1026
    # The enable requires the same good guards. Therefore A stopped
    # via 0x25bf4. Its cooldown was zero, and this invocation reads zero.
    four(0x1e032,20,0x0a3a)
    for p,addr in ((0x1e02a,0x0a45),(0x1e04c,0x0809),(0x1e054,0x0aa2)):
        assert op(p)==('lds',f'r18, 0x{addr:04x}') and op(p+4)==('cpse','r18, r1')
        assert ins[p+6][1]=='rjmp' and target(p+6)==0x1e0ec
    assert [op(p) for p in (0x1e042,0x1e044,0x1e046)]==[
        ('or','r20, r21'),('or','r20, r22'),('or','r20, r23')]
    assert ins[0x1e048][1]=='brne' and target(0x1e048)==0x1e04c and target(0x1e04a)==0x1e0ec
    four(0x1e092,20,0x0a3e)
    assert [op(p)for p in range(0x1e0a4,0x1e0ac,2)]==[
        ('cp','r20, r1'),('cpc','r21, r1'),('cpc','r22, r1'),('cpc','r23, r1')]
    assert ins[0x1e0ac][1]=='breq' and target(0x1e0ac)==0x1e0de
    for arm in arms:
        bypc={u[0]:u for u in h if u[1]==arm[1] and u in span|arms}
        for pc in (0x1e02a,0x1e032,0x1e04c,0x1e054,0x1e05c):
            assert not nx.has_path(nx.restricted_view(h,[bypc[pc]],[]),start,arm)
        for pc in (0x1e0cc,0x1e0d0,0x1e0d4,0x1e0d8):
            u=bypc[pc]
            while u!=arm:
                u,=h[u]
    print('COOLDOWN',len(seen),len(span))


def refine(g,entry,ins,irq,price):
    h=axes.queue.queue(g,entry,ins,irq)
    mask=irq['admission_blocked_states'](g,ins)
    link=axes.arms(h,ins,irq)
    a=axes.advance(ins,irq)
    owners(h,ins,irq)
    cooldown(h,mask,ins,irq)
    for pc,k,expect in ((0x268a4,1,789),(0x30d8a,0,902),(LAST,1,904)):
        rows=axes.profiles(h,ins,irq,mask,link,pc,COLD)
        assert max(seq[k] for arm,seq in rows)==expect
        assert axes.fits(pc,rows,price,a,1)==(pc!=LAST)
        if pc==LAST:
            assert axes.fits(pc,[(False,seq)for arm,seq in rows],price,a,1)
    # Cover all paths without re-enable above. For two A services only,
    # use the proven zero cooldown on the closed interval up to the enable.
    for p,r in zip(range(0x30edc,0x30eec,4),range(24,28)):
        assert axes.operation(ins,p)==('lds',f'r{r}, 0x{0x07da+r-24:04x}')
    assert [axes.operation(ins,p)for p in range(0x30eec,0x30ef2,2)]==[
        ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1')]
    assert ins[0x30ef2][1]=='brne' and irq['target'](ins[0x30ef2][2])==0x30ef6
    choices={'all':{},'noStep':{0x30dac:0x30db0},'noRatio':{0x30ef2:0x30ef4},
             'waiting':{0x36d1e:0x36d20},'noPulse':{0x36d34:0x36d36},
             'noExtra':{0x30f3a:0x30f3c,0x30fc4:0x30fc6}}
    assert ins[0x30f3a][1]=='brge' and irq['target'](ins[0x30f3a][2])==0x30f3e
    assert axes.operation(ins,0x30fc4)==('sbrs','r27, 7')
    for axis,condition in (('both',{}),('noX',{0x30db2:0x30db6}),('noY',{0x30dbc:0x30dbe})):
        results={}
        for name,c in choices.items():
            graph=h
            if name=='noExtra':
                graph=nx.subgraph_view(h,filter_edge=lambda u,v:c.get(u[0],v[0])==v[0])
            cases=COLD|{0x1e0ac:0x1e0de}|condition|({} if graph is not h else c)
            rows=axes.profiles(graph,ins,irq,mask,link,LAST,cases)
            bound=max((seq[2] for arm,seq in rows if arm),default=0)
            accepted=axes.fits(LAST,rows,price,a,1)
            assert accepted==(name in ('noRatio','noStep','waiting') or
                              (axis!='both' and name in ('noPulse','noExtra')))
            if not accepted:
                assert axes.fits(LAST,rows,price,a,87) and not axes.fits(LAST,rows,price,a,86)
            if axis=='both' and name=='noRatio':
                assert bound==747 and price['T']+sum(a.values())+bound+price['read']==1266
            results[name]=bound
        print('PAIR',axis,results)
    print('QUEUE_WAKE 2653 remaining=1 pc=0x30d86 first=87 releaseProof=False')


def verify(g,entry,ins,irq,name,price):
    axes.verify(g,entry,ins,irq,name,price)
    refine(g,entry,ins,irq,price)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    root,folder=(Path(x).resolve() for x in sys.argv[1:])
    initial(folder)
    axes.queue.paths.run(root,folder,follow=verify)
