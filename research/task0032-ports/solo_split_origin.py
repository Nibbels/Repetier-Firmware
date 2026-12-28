"""X44 double. Only the TX origin 0xda94. Same arguments as solo_split_slot."""
from itertools import product
from pathlib import Path
import sys
import networkx as nx
import solo_split_slot as slot

paths = slot.paths
direct = slot.phase.direct
ACTIVE = {0xdbaa:0xdbae,0xdbd8:0xdbda,0xdbec:0xdba8,0xdc12:0xdc14,0xdc1a:0xdc1c}
OWNER = {0x1d9dc:0x1d9ea,0x1d99e:0x1d9c2}
REST = {0xdc1a:0xdc6c}
SCAN = (0x139e2,0x13f2e,0x14118,0x141e4,0x145c2)


def cases(running):
    if running:
        for guard,scan,z in product((False,True),repeat=3):
            mask = direct.GUARDED if guard else direct.NORMAL
            yield ACTIVE|direct.OWNER|OWNER|mask|{
                0x141e8:0x141ea if guard else 0x141ec,
                0x13954:0x13956 if scan else 0x13958,
                **{p:p+(2 if scan else 4) for p in SCAN},
                0x13b3c:0x13b40 if z else 0x13b3e,0x141a2:0x141a6 if z else 0x141a4}
    else:
        # Keep the open idle interval apart. Only the other path allows
        # correlation of the two dispatch tests across the active slot.
        yield REST|{0xdeb0:0xded4}
        for pause,stop,task in product((False,True),repeat=3):
            yield REST|{0xdeb0:0xdeb2,0xdbe2:0xdbe6 if pause else 0xdbe4,
                0xdfba:0xdfbc if pause else 0xdfbe,0xdbd4:0xdbd6 if stop else 0xdbd8,
                0xdfb2:0xdfb4 if stop else 0xdfb6,0xdbd8:0xdbda if task else 0xdbdc,
                0xdbaa:0xdbae if task else 0xdbac}


def facts(g,entry,ins,irq,origin):
    op = lambda p: paths.wake.axes.operation(ins,p)
    target = lambda p: irq['target'](ins[p][2])
    pred = paths.wake.predecessors(ins,irq)
    def span(h,p,q):
        return set.union(*(nx.descendants(h,u) for u in g if u[0]==p)) & set.union(
            *(nx.ancestors(h,u) for u in g if u[0]==q))

    # The running edge 0xdc1a -> 0xdc1c must lead into the already
    # proven Direct comparison. Both earlier owner tests see that same
    # 0xff and cannot fall through as if they were seeing Queued (1).
    assert pred[0xdc1c]=={0xdc1a} and pred[0xdc20]=={0xdc1c} and pred[0xdc22]=={0xdc20}
    assert [op(p) for p in (0x1d998,0x1d99c,0x1d9d6,0x1d9da)]==[
        ('lds','r24, 0x078b'),('cpi','r24, 0x01')]*2
    for p,q in OWNER.items():
        assert op(p)[0]=='brne' and target(p)==q and pred[p]=={p-2} and pred[p-2]=={p-6}
    active = direct.view(g,ACTIVE|direct.OWNER)
    assert {(u[0],u[1]) for u in nx.descendants(active,origin) if u[0] in OWNER}=={
        (0x1d99e,(0xdbb2,)),(0x1d9dc,(0xdbea,))}
    # In the other class both calls of stopBraking see the same inputs.
    locked = direct.view(g,{0xdeb0:0xdeb2})
    for a,b,n in ((0xdbe2,0xdfba,46),(0xdbd4,0xdfb2,50),(0xdbd8,0xdbaa,24)):
        s = span(locked,a,b)
        assert len(s)==n and all(not u[-1] and op(u[0])[0] not in ('st','std','sts') for u in s)
    assert op(0xdbdc)==op(0xdfb6)==('lds','r24, 0x0a6a') and op(0xdbe0)==('and','r24, r24')
    assert op(0xdbe2)[0]=='brne' and target(0xdbe2)==0xdbe6
    assert op(0xdbd0)==op(0xdfae)==('call','0x2f776')
    assert [op(p)[0] for p in range(0x2f776,0x2f790,2) if p in ins]==[
        'lds','lds','subi','cpi','brcs','subi','ldi','cpi','brcs','ldi','ret']
    assert all(op(p)==('cpse','r24, r1') for p in (0xdbd4,0xdfb2,0xdfba))

    # Scan (r11) and guard (r28) are preserved across the local calls.
    assert [op(p) for p in (0x1394a,0x1394e,0x13950,0x13952,0x13954)]==[
        ('lds','r24, 0x0817'),('mov','r18, r24'),('andi','r18, 0x08'),('mov','r11, r18'),('sbrc','r24, 3')]
    assert all(op(p)==('cpse','r11, r1') for p in SCAN) and op(0x141e8)==('cpse','r28, r1')
    for p in (*SCAN,0x141e8):
        assert ins[p+2][0]==2
    region = set.union(*(span(g,0x13952,p) for p in SCAN))
    for u in region:
        m,a = op(u[0])
        assert 'r11' not in a or (m,a)==('cpse','r11, r1')
        assert not (m=='movw' and a.startswith('r10,'))
    direct.stable(span(g,0x13948,0x141e8),op,{0x13958,0x1396c,0x139b4,0x13ade,0x14bb2})
    for start,tests in ((0x13952,SCAN),(0x13948,(0x141e8,)),(0x13b38,(0x141a2,))):
        cut = nx.subgraph_view(g,filter_node=lambda u:u[0]!=start)
        assert not any(u[0] in tests for u in nx.descendants(cut,origin))

    # The two Z tests use bit 6. The four intervening axis clears only
    # remove bit 4 or 5. Follow the input of every store back to dir.
    assert [op(p) for p in (0x13b38,0x13b3c,0x1419e,0x141a2)]==[
        ('lds','r18, 0x0819'),('sbrs','r18, 6'),('lds','r24, 0x0819'),('sbrs','r24, 6')]
    region = span(g,0x13b38,0x141a2)
    assert len(region)==1084
    assert {u[0] for u in region if op(u[0])[0] in ('st','std')}=={0x37674}
    stores = {u for u in region if op(u[0])==('sts','0x0819, r24')}
    assert {u[0] for u in stores}=={0x13d5a,0x13ecc,0x13f06,0x140f0}
    assert all(op(u[0])==('sts','0x0819, r24') for u in region if op(u[0])[0]=='sts'
               and op(u[0])[1].startswith('0x0819,'))
    assert {p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith('0x0819,')}=={
        0x13d5a,0x13ecc,0x13f06,0x140f0,0x145e0,0x1f3a8,0x1f3e2,0x1f406,0x366c2,0x36710,0x36740}
    todo,seen = list(stores),set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        m,a = op(u[0])
        if (m,a)==('lds','r24, 0x0819'):
            continue
        assert m not in ('ret','call','st','std','pop') and g.pred[u]
        if a.startswith('r24,') or a=='r24':
            assert m=='andi' and a in ('r24, 0xef','r24, 0xdf')
        todo.extend(g.pred[u])

    # The ABI zero used by the split comparisons survives all calls.
    todo = [u for u in g if u[0] in (*SCAN,0x141e8,0xdbd4,0xdfb2,0xdfba)]
    seen = set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        m,a = op(u[0])
        if (m,a)==('eor','r1, r1'):
            continue
        assert not m.startswith(('mul','fmul')) and (not a.startswith('r1,') or m in ('cp','cpc'))
        assert not (m=='movw' and a.startswith('r0,')) and (m,a)!=('pop','r1')
        assert g.pred[u]
        todo.extend(g.pred[u])
    assert len(seen)==3211


def limits(items):
    last,peak = 0,[0]*3
    for arm,seq in items:
        for indices in paths.placements(arm,seq):
            paid,r = 84,0
            for i,own in enumerate(seq):
                t = paid+own
                last = max(last,t)
                if i in indices:
                    paid += 234
                    continue
                assert t+33 < (r+2)*640
                peak[r] = max(peak[r],t+33)
                r += 1
                paid += 82
                if own+paid < r*640:
                    break
            else:
                raise AssertionError((arm,seq,indices))
    assert last-84-234-1 < 1105
    return last+1,peak


def disabled(items,price):
    good = slot.FULL
    for arm,seq in items:
        assert arm is None
        def visit(i,b,o,r,bits):
            nonlocal good
            if not bits:
                return
            if i>=len(seq):
                good &= ~bits
                return
            t = 84+seq[i]+price*b+85*o+82*r
            assert t<4096
            if t+33>=(r+2)*640:
                good &= ~bits
                return
            if t+82>=(r+1)*640:
                visit(i+1,b,o,r+1,bits)
            if not b:
                visit(i+1,1,o,r,bits & slot.due('B',t))
            if not o:
                visit(i+1,b,1,r,bits & slot.due('O',t))
        visit(0,0,0,0,slot.FULL)
    return good


def verify(g,entry,ins,irq,mask,bypass,busy):
    slot.verify(g,entry,ins,irq,mask,bypass,busy)
    origin, = (u for u in g if u[0]==0xda94)
    facts(g,entry,ins,irq,origin)
    def rows(rule):
        return paths.profiles(direct.view(g,rule),ins,irq,mask,bypass,[origin])[origin]
    old = ACTIVE|direct.OWNER|direct.GUARDED
    assert (None,(9,370,877,878,879,881)) in rows(old)
    assert (None,(9,321,828,829,830,832)) in rows(old|OWNER)
    assert 84+234+73+828+33==1252 and max(s[2] for a,s in rows(REST))==836
    active = {it for rule in cases(True) for it in rows(rule)}
    other = {it for rule in cases(False) for it in rows(rule)}
    assert (len(active),len(other))==(31,42)
    assert limits(active)==(1197,[1145,1229,0])
    assert limits(other)==(1284,[1140,1233,1316])
    assert max(s[2] for a,s in active)==796 and max(s[2] for a,s in other)==800
    assert max(s[2] for a,s in other if s[0]==9)==791
    assert (None,(9,321,796,797,798,800)) in active
    assert (None,(175,789,800,801,803,805)) in other
    # In the previous A,B,R example the required admission is the E
    # recheck. An A already pending at TX would have outranked it.
    op = lambda p: paths.wake.axes.operation(ins,p)
    assert [op(p) for p in (0xda8c,0xda8e,0xda90,0xda92,0xda94)]==[
        ('sei',''),('nop',''),('nop',''),('nop',''),('cli','')]
    assert all(any(v[0]==p for v in g if v not in mask) for p in (0xda90,0xda92,0xda94,0xdaa6))
    assert irq['target'](ins[104][2])==0x15050
    for p in range(0x15050,0x150c4,2):
        if p not in ins:
            continue
        m,a = op(p)
        assert m not in ('st','std','call','icall','sei','sbi','cbi')
        if m=='sts':
            assert int(a.split(',')[0],0) in (0xc1,0xc6,0x66b,0x629)
        if m=='out':
            assert a.startswith(('0x3f,','0x3b,'))
    assert 1+((4033+63)%4096)==1
    assert [t for t in range(1,84+9+1) if t%64==1]==[1,65]
    # The original 73 clocks were a prefix. Even the shortest structural
    # route of the short PWM graph exceeds the budget of this envelope.
    b = slot.pwm.graph(ins,irq,frame=False,short=True)
    low = 13+nx.dijkstra_path_length(b,(0xd17e,()),(0xd566,()))
    assert low==232 and 84+234+low+796+33==1379
    # Initial OCIE0A=0 suppresses the extra opening. The running Direct
    # profiles have no rearm before the last modeled selection.
    off = {it for rule in cases(True) for it in rows(rule|{0xda9a:0xda9c})}
    assert len(off)==19 and all(arm is None for arm,seq in off)
    short = disabled(off,slot.pwm.verify(ins,irq))
    broad = disabled(off,slot.pwm.broad(ins,irq))
    assert short==slot.FULL ^ ((1<<401)-1)
    assert broad.bit_count()==13483 and not broad & (1<<4032)
    assert 84+792+322+33==1231 and max(seq[1] for arm,seq in off)==792
    print('SPLIT_ORIGIN',hex(origin[0]),limits(active),limits(other),short.bit_count(),
          broad.bit_count(),'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
