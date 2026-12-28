"""X44 double. TX in the two final idle-slot openings. Same CLI as solo_split_phase."""
from functools import cache
from pathlib import Path
import sys
import networkx as nx

import solo_split_phase as phase
import solo_split_pwm as pwm

paths = phase.paths
PCS = (0xdeea,0xdeec)
EMPTY = {0x1d996:0x1d9c2,0x1deee:0x1def2}
FEED = EMPTY|{0xdeb6:0xdeb8,0xdfb2:0xdfb6,0xdfba:0xdfbe,0x1def6:0x1def8}
MOVE = FEED|{0x1df2c:0x1df2e,0x1df30:0x1df32,0x1df32:0x1df36}
FREE = MOVE|{0x1df38:0x1df3a}
GO = FREE|{0xdf9c:0xdf9e}
FULL = (1<<16384)-1


def slot(g,entry,ins,irq):
    from pwm_sample_state import SKIP
    op = lambda p: paths.wake.axes.operation(ins,p)
    target = lambda p: irq['target'](ins[p][2])
    pred = paths.wake.predecessors(ins,irq)
    def single(nodes,p):
        u, = (u for u in nodes if u[0]==p)
        return u
    null = single(g,0xded4)
    first,second = (single(g,p) for p in PCS)
    assert op(PCS[0])==('nop','') and op(PCS[1])==('cli','') and set(g[first])=={second}
    assert pred[0xded4]=={0xdeb0} and not nx.has_path(nx.restricted_view(g,[null],[]),entry,first)
    assert pred[PCS[1]]=={PCS[0]}
    for p,r,mode,dst in ((0xdea6,24,'or',0xded4),(0x1d98c,24,'or',0x1d9c2),
                         (0x1dee4,28,'sbiw',0x1def2)):
        assert op(p)==('lds',f'r{r}, 0x168b') and op(p+4)==('lds',f'r{r+1}, 0x168c')
        assert op(p+8)==(mode,'r24, r25' if mode=='or' else 'r28, 0x00')
        assert op(p+10)[0]=='breq' and target(p+10)==dst
        assert pred[p+4]=={p} and pred[p+8]=={p+4} and pred[p+10]=={p+8}

    # Nothing can replace the active pointer before either use or change
    # queue.count() between the dispatch and its second nonzero test.
    after = nx.descendants(g,second)
    for p,n in ((0x1d996,669),(0x1deee,670),(0x1def6,672)):
        test = single(after,p)
        span = nx.descendants(g,null) & nx.ancestors(g,test)
        assert len(span)==n
        for u in span:
            m,a = op(u[0])
            assert m not in ('st','std','lac','las','xch','lat')
            assert m!='sts' or not a.startswith(('0x168b,','0x168c,','0x168f,'))
    blocked = nx.subgraph_view(g,filter_edge=lambda u,v:(u[0],v[0])!=(0xdeb6,0xdeb8))
    assert not nx.has_path(blocked,second,single(after,0x1def6))
    # No earlier selection before an ARM at index zero from the CLI.
    # This includes possible but uncertain SREG openings.
    arm, = (u for u in after if u[0]==paths.ARM and u[1]==(0xdfd4,))
    before = after & nx.ancestors(g,arm)
    assert len(before)==291 and all(not u[-1] for u in before|{arm})
    cut = nx.subgraph_view(g,filter_node=lambda u:not u[-1] or u==second)
    assert {u for u in nx.descendants(cut,second) if u[0]==paths.ARM}=={arm}

    # The phase proof only admits A, B, O and RX besides the initial TX.
    # Cover all nested vectors here, under the same valid-object rule.
    todo = [4*v for v in (21,22,23,25,26,32)]
    seen = set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        w,m,arg = ins[p]
        assert m not in ('ijmp','eijmp','icall','eicall','lac','las','xch','lat')
        assert m!='sts' or not op(p)[1].startswith(('0x168b,','0x168c,','0x168f,'))
        if m in ('ret','reti'):
            continue
        if m in ('call','rcall','jmp','rjmp') or m.startswith('br'):
            todo.append(target(p))
            if m in ('jmp','rjmp'):
                continue
        if m in SKIP:
            todo.append(p+w+ins[p+w][0])
        todo.append(p+w)
    assert len(seen)==1218
    assert {p for p in seen if op(p)[0] in ('st','std')}=={
        0xcd32,0xcd34,0xce4c,0xce4e,0xd14e,0xd150,0xd16c,0xd16e,0xd352,0xd364,0xd3be,
        0xd3c0,0xd3d4,0xd3d6,0xd3d8,0xd3da,0xd3e4,0xd60a,0xd60c,0xd61e,0x1512a}

    for p in (0xdeb2,0x1def2):
        assert op(p)==('lds','r24, 0x168f') and pred[p+4]=={p}
    assert all(op(p)==('cpse','r24, r1') for p in (0xdeb6,0xdfb2,0xdfba,0x1def6,0x1df32,0xdf9c))
    assert [op(p) for p in (0xdfae,0xdfb6,0x1df28,0x1df2a,0x1df2e,0x1df36,0x1df38,0xdf98)]==[
        ('call','0x2f776'),('lds','r24, 0x0a6a'),('ld','r24, z'),('cpi','r24, 0x04'),
        ('cpi','r24, 0x05'),('ldd','r24, y+1'),('sbrs','r24, 7'),('call','0x33366')]
    assert op(0x1df2c)[0]==op(0x1df30)[0]=='breq'
    for p,q in GO.items():
        assert any(u[0]==p and v[0]==q for u in after for v in g[u])
    return first,second


@cache
def due(kind,t):
    assert 0<t<4096
    if kind=='O':
        return (1<<t)-1
    # B occurs 64 cycles after O modulo 4096.
    return sum(1<<(p-1) for p in range(1,16385) if 1+((p+63)%4096)<=t)


def coverage(items,price):
    good = FULL
    peaks = [0]*4
    for arm,seq in items:
        assert arm in (None,0,1)
        def visit(i,a,b,o,r,bits):
            nonlocal good
            if not bits:
                return
            if i>=len(seq):
                good &= ~bits
                return
            t = 84+seq[i]+234*a+price*b+85*o+82*r
            # Recheck the autonomous A horizon after adding B and O.
            if t+33>=(r+2)*640 or (a and t-84-234-1>=1105):
                good &= ~bits
                return
            peaks[r] = max(peaks[r],t+33)
            if t+82>=(r+1)*640:
                visit(i+1,a,b,o,r+1,bits)
            if not a or (a==1 and arm==1 and i>=1):
                visit(i+1,a+1,b,o,r,bits)
            if not b:
                visit(i+1,a,1,o,r,bits & due('B',t))
            if not o:
                visit(i+1,a,b,1,r,bits & due('O',t))
        visit(0,0,0,0,0,FULL)
    return good,tuple(peaks[:3])


def verify(g,entry,ins,irq,mask,bypass,busy):
    phase.verify(g,entry,ins,irq,mask,bypass,busy)
    starts = slot(g,entry,ins,irq)
    prices = pwm.verify(ins,irq),pwm.broad(ins,irq)
    assert prices==(322,604)
    def rows(rule):
        h = phase.direct.view(g,rule)
        return paths.profiles(h,ins,irq,mask,bypass,starts)
    raw = rows({})
    assert (None,(1,257,871,882,883,885)) in raw[starts[0]]
    assert (None,(256,870,881,882,884,886)) in raw[starts[1]]
    # Keep a separate adverse prefix even with the active Direct dispatch
    # decisions. This is a model countercheck, not a hardware trace.
    case, = (u for u in g if u[0]==0xda94)
    active = {0xdbaa:0xdbae,0xdbd8:0xdbda,0xdbec:0xdba8,0xdc12:0xdc14,0xdc1a:0xdc1c}
    h = phase.direct.view(g,active|phase.direct.GUARDED|phase.direct.OWNER)
    seq = (9,370,877,878,879,881)
    assert (None,seq) in paths.profiles(h,ins,irq,mask,bypass,[case])[case]
    assert 84+234+73+seq[2]+33==1301
    for name,rule,counts in (
        ('any',EMPTY,((12260,12260),(15554,13000))),
        ('idle',EMPTY|{0xdeb6:0xdeba},((12380,12380),(15634,13320))),
        ('feed',FEED,((15560,13024),(15554,13000))),
        ('move',MOVE,((16384,15718),(15712,13632))),
        ('free',FREE,((16384,15910),(15904,15904))),
        ('go',GO,((16384,16384),(16384,16384)))):
        profile = rows(rule)
        for u,expected in zip(starts,counts,strict=True):
            items = profile[u]
            assert all(i is None or i==int(u[0]==0xdeea) for i,seq in items)
            answers = [coverage(items,b)[0] for b in prices]
            assert tuple(bits.bit_count() for bits in answers)==expected
            assert not answers[1] & ~answers[0]
            if name=='any':
                assert all(seq[2]<870 for arm,seq in items)
            print('SPLIT_SLOT',name,hex(u[0]),expected,tuple(bool(bits & (1<<4032)) for bits in answers))
            if name=='go':
                assert all(i is None and len(seq)==6 for i,seq in items)
                cap = 608 if u[0]==0xdeea else 607
                assert coverage(items,cap)[0]==FULL and coverage(items,cap+1)[0]!=FULL
                # With A,B,O before the first RX the fourth guaranteed
                # admission must still meet the strict 1280-clock limit.
                assert 84+234+cap+85+max(seq[3] for i,seq in items)+33==1279
                assert all(bits & (1<<4032) for bits in answers)
                peak = coverage(items,604)[1]
                assert peak==((1275,1359,1444) if u[0]==0xdeea else (1276,1361,1445))
                print('SPLIT_GO',hex(u[0]),cap,peak,max(peak)+49,'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
