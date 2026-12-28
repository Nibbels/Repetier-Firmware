"""Timer0 entry conditions in X44 double. Same arguments as solo_split_direct."""
from collections import defaultdict
from pathlib import Path
import sys
import networkx as nx

import solo_split_direct as direct
import solo_split_paths as paths


def geometry(g,ins,irq):
    op = lambda pc: paths.wake.axes.operation(ins,pc)
    target = lambda pc: irq['target'](ins[pc][2])
    def stores(m,addr):
        return {p for p in ins if ins[p][1]==m and int(op(p)[1].split(',')[0],0)==addr}
    # Normal mode, 64 clocks per tick. B starts at 64 and adds 64 mod 256.
    # Exclude startup and shutdown from the observed interval.
    ports = {0x24:{0x35a68,0x361b2,0x361c2},0x25:{0x35a66,0x35b28,0x361b6},
             0x26:{0x35a6a},0x27:{0xcc82,0x2f84e},0x28:{0x35a6e,0xd1d8},
             0x15:{0xcc86,0x2f7f4,0x2f852,0x35a72,0x361c8}}
    for addr,pcs in ports.items():
        assert stores('out',addr)==pcs and not stores('sts',addr+32)
        assert not stores('sbi',addr) and not stores('cbi',addr)
    assert [op(p) for p in (0x35a68,0x35a6a,0x35a6c,0x35a6e,0x35a90,0x35a96,
                             0x35b28,0x35b2a,0x361b2,0x361b4,0x361b6,0x361c2)]==[
        ('out','0x24, r1'),('out','0x26, r1'),('ldi','r24, 0x40'),('out','0x28, r24'),
        ('ldi','r24, 0x01'),('ldi','r25, 0x03'),('out','0x25, r25'),('sts','0x006e, r24'),
        ('out','0x24, r1'),('ldi','r24, 0x03'),('out','0x25, r24'),('out','0x24, r1')]
    assert all(op(p)[0] in ('sts','out','ldi') and not op(p)[1].startswith(('r24,','r25,'))
               for p in range(0x35a98,0x35b28,2) if p in ins)
    assert [op(p) for p in (0x361ca,0x361ce,0x361d0,0xd1d4,0xd1d6,0xd1d8)]==[
        ('lds','r24, 0x006e'),('ori','r24, 0x04'),('sts','0x006e, r24'),
        ('in','r24, 0x28'),('subi','r24, 0xc0'),('out','0x28, r24')]
    assert stores('sts',0x6e)=={0xccca,0xcde4,0x2f856,0x321da,0x35a62,0x35b2a,0x361be,0x361d0,0x36f04}
    for p,r in ((0xccca,18),(0xcde4,24),(0x321da,18),(0x361be,24)):
        assert [op(q) for q in (p-6,p-2,p)]==[
            ('lds',f'r{r}, 0x006e'),('andi',f'r{r}, 0xfd'),('sts',f'0x006e, r{r}')]
    # Timer1 reprogramming cannot occur without the accounted mask write.
    assert op(0x2f790)==('mov','r19, r22') and paths.ARM==0x2f856
    assert [op(p) for p in (0x2f84e,0x2f850,0x2f852,0x2f854,0x2f856)]==[
        ('out','0x27, r24'),('ldi','r24, 0x02'),('out','0x15, r24'),
        ('ori','r19, 0x02'),('sts','0x006e, r19')]
    guards = {0x13db6,0x2de38,0x2ded8,0x2f888}
    for p in guards:
        assert op(p)==('lds','r22, 0x006e') and op(p+4)==('sbrs','r22, 1')
        assert ins[p+6][1] in ('call','jmp') and target(p+6)==0x2f790
    todo,seen = [u for u in g if u[0]==paths.ARM],set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        assert not u[-1]
        if u[0] not in guards:
            assert g.pred[u]
            todo.extend(g.pred[u])
    assert len(seen)==1520 and {u[0] for u in seen} & guards==guards
    assert {u[0] for u in seen if op(u[0])[1].startswith('r19,')}=={0x2f790,0x2f854}
    ocr = {u for u in g if u[0]==0x2f84e}
    assert len(ocr)==19 and ocr<=seen
    for u in ocr:
        for p in (0x2f850,0x2f852,0x2f854,0x2f856):
            u, = g[u]
            assert u[0]==p and not u[-1]
    # Even just this fixed B prefix already consumes the margin of one
    # late first read. This is a lower bound, never charged as a B cap.
    assert ins[88][1]=='jmp' and target(88)==0xd17e
    assert all(op(p)[0] in ('in','push','eor') for p in range(0xd17e,0xd1c4,2))
    prefix = 8+sum(irq['cost'](ins[p][1]) for p in range(0xd17e,0xd1c4,2))
    assert prefix==73
    return prefix


def advance(ins,irq):
    from pwm_sample_state import edge_cycles, SKIP
    op = lambda pc: paths.wake.axes.operation(ins,pc)
    target = lambda pc: irq['target'](ins[pc][2])
    root = target(84)
    assert root==0xcbb8 and op(0xcd36)==('ldi','r18, 0x08')
    assert op(0xcd38)==('dec','r18') and op(0xcd3a)[0]=='brne' and target(0xcd3a)==0xcd38
    h,todo,seen = nx.DiGraph(),[root],set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        w,m,arg = ins[p]
        n = p+w
        if m=='reti':
            continue
        if p==0xcd36:
            succ = (p+6,)
        elif m.startswith('br'):
            succ = (n,target(p))
        elif m=='rjmp':
            succ = (target(p),)
        elif m in SKIP:
            succ = (n,n+ins[n][0])
        else:
            assert m not in ('jmp','ret','call','icall','rcall','ijmp','eijmp','sei')
            succ = (n,)
        for q in succ:
            t = 24 if p==0xcd36 else edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
            h.add_edge(p,q,weight=t)
            todo.append(q)
    end = 0xcd02
    assert len(h)==222 and nx.is_directed_acyclic_graph(h) and {p for p in h if not h[p]}=={end}
    # Once set in this masked A, heaterLeaseFailed forces resetClock.
    assert [op(p) for p in (0xcbc0,0xcbea,0xcbec,0xcc1c,0xcc20)]==[
        ('eor','r1, r1'),('ldi','r24, 0x01'),('sts','0x0809, r24'),
        ('lds','r18, 0x0809'),('cpse','r18, r1')]
    assert op(0xcc22)[0]=='rjmp' and target(0xcc22)==0xcc8a
    assert set(h.pred[0xcbec])=={0xcbea} and set(h.pred[0xcc20])=={0xcc1c}
    assert not nx.has_path(nx.restricted_view(h,[0xcbc0],[]),root,0xcc20)
    for p in nx.descendants(h,0xcbec) & nx.ancestors(h,0xcc20):
        m,a = op(p)
        assert m in ('sts','cbi','lds','cpse') and not a.startswith(('0x0809,','r1,'))
    best = {root:{False:8}}
    for p in nx.topological_sort(h):
        for latch,t in best[p].items():
            for q in h[p]:
                if latch and p==0xcc20 and q!=0xcc22:
                    continue
                state = latch or p==0xcbec
                item = best.setdefault(q,{})
                item[state] = max(item.get(state,0),t+h[p][q]['weight'])
    assert {k:t+5 for k,t in best[end].items()}=={False:234,True:162}
    assert nx.dag_longest_path_length(h)+8+5==248

    # Every A either disarms or samples TCNT0, writes OCR0A and clears
    # OCF0A. Measure both sides of the sample to avoid charging A twice.
    samples = (0xcc7c,0xcd6c,0xcdd4)
    assert {p for p in h if op(p)[0]=='in' and op(p)[1].endswith(', 0x26')}==set(samples)
    assert not nx.has_path(nx.restricted_view(h,[*samples,0xccca,0xcde4],[]),root,end)
    assert [op(p) for p in (0xcc7c,0xcc7e,0xcc80,0xcc82,0xcc84,0xcc86,0xcd6c,0xcd6e,0xcdd4,0xcdd6)]==[
        ('in','r24, 0x26'),('subi','r24, 0xff'),('add','r24, r20'),
        ('out','0x27, r24'),('ldi','r24, 0x02'),('out','0x15, r24'),
        ('in','r25, 0x26'),('add','r24, r25'),('in','r24, 0x26'),('subi','r24, 0xd7')]
    assert [nx.dijkstra_path_length(h,root,p) for p in samples]==[101,160,119]
    for p,tail in zip(samples,(47,48,48),strict=True):
        t = 0
        cleared = False
        while p!=end:
            if p==0xcc86:
                assert t+1 < 64
                cleared = True
            q, = h[p]
            t += h[p][q]['weight']
            p = q
        assert cleared and t+5==tail
    return 234


def waits(g,ins,irq):
    # A conditional invariant at TX selection. I and each positive
    # remaining wait are single chunks from 17 through 254 inclusive.
    op = lambda pc: paths.wake.axes.operation(ins,pc)
    target = lambda pc: irq['target'](ins[pc][2])
    def four(p,m,r,addr):
        for i in range(4):
            args = [f'r{r+i}',f'0x{addr+i:04x}']
            assert op(p+4*i)==(m,', '.join(args if m=='lds' else args[::-1]))
    def choice(p,m,q):
        assert op(p)[0]==m and target(p)==q
    for i in range(4):
        for addr,sites in ((0xa3a,{0x575e}),(0xa3e,{0xcc6c,0xccce,0xcd5a,0xcd90,0xcdc4,0x2f83a,0x321de})):
            assert {p for p in ins if ins[p][1]=='sts' and op(p)[1].startswith(f'0x{addr+i:04x},')}=={
                p+4*i for p in sites}
    assert not any(u[0] in range(0x575e,0x576b) for u in g)
    assert not any(u[-1] for u in g if 0x3218a<=u[0]<=0x321ee or 0x2f790<=u[0]<=0x2f85a)
    # Both resets publish I or 40 and disable A. The direction change
    # publishes zero and schedules 40+1. A retained target consumes no wait.
    for load,k,store in ((0xcc08,0xccbc,0xccce),(0x3218a,0x321cc,0x321de)):
        four(load,'lds',24,0xa3a)
        four(store,'sts',24,0xa3e)
        assert [op(k+2*i) for i in range(4)]==[
            ('ldi',f'r{i+24}, 0x{v:02x}') for i,v in enumerate((40,0,0,0))]
    assert [op(0xcdc4+4*i) for i in range(4)]==[('sts',f'0x{0xa3e+i:04x}, r1') for i in range(4)]
    choice(0x2f7fe,'brcs',0x2f854)
    # The nonzero cooldown path copies C to the subtrahend. The pulse
    # copies I. Both perform a full 32-bit test against 255 before use.
    for load,cmp,sub,store,r,s in ((0xcc34,0xcc52,0xcc64,0xcc6c,24,20),
                                  (0xcd40,0xcd76,0xcd88,0xcd90,20,24),
                                  (0x2f800,0x2f820,0x2f832,0x2f83a,20,24)):
        four(load,'lds',r,0xa3a if load==0xcd40 else 0xa3e)
        four(store,'sts',r,0xa3e)
        copy = [op(cmp-4),op(cmp-2)]
        assert set(copy)=={('movw',f'r{s+i}, r{r+i}') for i in (0,2)}
        assert op(cmp)==('cpi',f'r{r}, 0xff')
        assert [op(cmp+2*i) for i in (1,2,3)]==[('cpc',f'r{r+i}, r1') for i in (1,2,3)]
        choice(cmp+8,'brcs',sub)
        for i in range(4):
            assert op(sub+2*i)==('sbc' if i else 'sub',f'r{r+i}, r{s+i}')
    assert [op(p) for p in (0xcc44,0xcc46,0xcc48)]==[
        ('sbiw','r24, 0x00'),('cpc','r26, r1'),('cpc','r27, r1')]
    choice(0xcc4a,'brne',0xcc4e)
    for p in (0xcd50,0x2f812):
        assert [op(p+2*i) for i in range(4)]==[('cpc' if i else 'cp',f'r{i+20}, r1') for i in range(4)]
    choice(0xcd58,'brne',0xcd72)
    choice(0x2f81a,'breq',0x2f84c)
    assert op(0xcda0)==('subi','r24, 0xff')
    choice(0xcda2,'rjmp',0xcd6c)
    assert all({(((c+n+1)&255)-c)&255 for c in range(256)}=={n+1} for n in range(1,255))


def profiles(g,ins,irq,mask,bypass,busy):
    starts = paths.origins(g,ins,busy)
    cases = {u for u in starts if u[0] in (0xda92,0xda94)}
    rows = paths.profiles(g,ins,irq,mask,bypass,starts-cases)
    for mode in (direct.NORMAL,direct.GUARDED):
        h = direct.view(g,direct.OWNER|mode)
        for u,items in paths.profiles(h,ins,irq,mask,bypass,cases).items():
            rows.setdefault(u,[]).extend(items)
    unique = defaultdict(set)
    for u,items in rows.items():
        for arg in items:
            unique[arg].add(u[0])
    assert len(unique)==795 and set(rows)==starts
    return unique


def thresholds(unique,price,prefix):
    # Every placement up to the first gap. No external timer paid. The
    # cost until the last selection excludes the final RX service itself.
    last = defaultdict(int)
    peak = [0,0,0]
    tail = orders = 0
    for (arm,seq),pcs in unique.items():
        for indices in paths.placements(arm,seq):
            orders += 1
            r,paid = 0,84
            for i,own in enumerate(seq):
                t = own+paid
                if any(j<i for j in indices):
                    # From the latest previous A-RETI to this selection,
                    # remove its full charged cost, TX and one Timer1 cycle.
                    tail = max(tail,t-84-price-1)
                for pc in pcs:
                    last[pc] = max(last[pc],t)
                if i in indices:
                    paid += price
                    continue
                assert t+33 < (r+2)*640
                peak[r] = max(peak[r],t+33)
                if t+82 < (r+1)*640:
                    break
                r += 1
                paid += 82
            else:
                raise AssertionError((arm,seq,indices))
    assert len(last)==4030 and orders==5893
    deadline = max(last.values())+1
    assert {p for p,t in last.items() if t==deadline-1}=={0xdeea,0xdeec,0xda94}
    assert tail==1045 and 1+64*(16+1)-48 <= tail < 1+64*(17+1)-48
    assert (deadline,peak)=={248:(1379,[1244,1328,1411]),234:(1365,[1230,1314,1397])}[price]
    # The maximal interval is needed even with the actual one-cycle
    # first slot in the upper envelope at 0xdeea. A, RX, RX, RX.
    seq = (1,257,871,882,883,885)
    assert 0xdeea in unique[None,seq] and 84+seq[3]+price+2*82==deadline-1
    assert 84+seq[1]+price+82>=640 and 84+seq[2]+price+2*82>=1280
    assert 84+seq[3]+price+3*82<1920
    assert seq[3]-seq[0]+2*82==tail
    # With p=4033, B can be pending from t=1. A then B is not
    # excluded. Even a B reduced to its fixed prefix fails the budget.
    assert 1+((4033+63)%4096)==1 and 84+seq[2]+price+prefix+33>=1280
    def allowed(d):
        return {p for p in range(1,16385) if min(p,1+((p+63)%4096))>=d}
    phases = allowed(deadline)
    assert phases==set().union(*(set(range(k*4096+(deadline if not k else deadline-64),k*4096+4033))
                                 for k in range(4)))
    assert len(allowed(1532))==10196 and len(phases)=={248:10808,234:10864}[price]
    assert deadline-1 not in phases and deadline in phases
    print('SPLIT_PHASE',price,deadline,len(phases),peak,max(peak)+49,tail,
          'releaseProof=False',flush=True)


def verify(g,entry,ins,irq,mask,bypass,busy):
    direct.verify(g,entry,ins,irq,mask,bypass,busy)
    prefix = geometry(g,ins,irq)
    price = advance(ins,irq)
    waits(g,ins,irq)
    for pc,a,test in ((0xd1d6,'r24, 0xc1',geometry),(0x2f850,'r24, 0x01',geometry),
                      (0xcbea,'r24, 0x00',advance),(0xcdd6,'r24, 0xd8',advance),
                      (0xcc52,'r24, 0xfe',waits)):
        w,m,_ = ins[pc]
        changed = ins|{pc:(w,m,a)}
        try:
            if test is advance:
                test(changed,irq)
            else:
                test(g,changed,irq)
        except AssertionError:
            continue
        raise AssertionError(hex(pc))
    unique = profiles(g,ins,irq,mask,bypass,busy)
    for n in (248,price):
        thresholds(unique,n,prefix)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
