"""Conditional COMPB costs for the X44 double image. Same CLI as solo_split_paths."""
from pathlib import Path
import sys
import networkx as nx

import solo_split_paths as paths


def graph(ins,irq,*,frame,short=False):
    from pwm_sample_state import edge_cycles, SKIP
    op = lambda p: paths.wake.axes.operation(ins,p)
    target = lambda p: irq['target'](ins[p][2])
    assert ins[88][:2]==(4,'jmp') and target(88)==0xd17e
    assert [op(p) for p in (0xd186,0xd1c4,0xd1c6,0xd1ca,0xd1cc,0xd1da,0xd1de,0xd1e0,0xd1e4,
                             0xd20a,0xd20e,0xd26e,0xd272,0xd274,0xd322,0xd326,0xd328,0xd42e,0xd432)]==[
        ('eor','r1, r1'),('in','r24, 0x18'),('lds','r25, 0x0071'),('and','r24, r25'),
        ('andi','r24, 0x06'),('lds','r24, 0x0200'),('subi','r24, 0x01'),('sts','0x0200, r24'),
        ('cpse','r24, r1'),('lds','r24, 0x04fb'),('cpse','r24, r1'),('lds','r24, 0x04fb'),
        ('subi','r24, 0xfe'),('sts','0x04fb, r24'),('lds','r24, 0x04cd'),('subi','r24, 0xff'),
        ('cpi','r24, 0x20'),('lds','r24, 0x04fb'),('sbrs','r24, 2')]
    assert ins[0xd1ce][1]=='breq' and target(0xd1ce)==0xd1d4
    assert ins[0xd32a][1]=='brcc' and target(0xd32a)==0xd32e
    # External: no masked expiry at the test, ADC count <= 30 if sampled.
    # Split on h==0. Then h+2 cannot set bit 2. Short also assumes
    # h!=0, compensationCountdown!=1 and bit 2 clear after the update.
    force = {0xd1ce:0xd1d4,0xd32a:0xd32c,0xd20e:0xd212 if frame else 0xd210}
    if short or frame:
        force[0xd432] = 0xd434
    if short:
        assert not frame
        force[0xd1e4] = 0xd1e6
    root,end = (0xd17e,()),(0xd566,())
    h,todo,seen = nx.DiGraph(),[root],set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        p,stack = u
        w,m,arg = ins[p]
        n = p+w
        if m=='reti':
            assert u==end
            continue
        if m=='ret':
            succ,stack = (stack[-1],),stack[:-1]
        elif m=='call':
            assert len(stack)<2
            succ,stack = (target(p),),stack+(n,)
        elif m.startswith('br'):
            succ = (n,target(p))
        elif m=='rjmp':
            succ = (target(p),)
        elif m in SKIP:
            succ = (n,n+ins[n][0])
        else:
            assert m not in ('jmp','icall','eicall','rcall','ijmp','eijmp','sei','bset')
            succ = (n,)
        if p in force:
            assert len(succ)==2 and force[p] in succ
            succ = (force[p],)
        for q in succ:
            v = (q,stack)
            h.add_edge(u,v,weight=edge_cycles(ins,irq['cost'],irq['target'],u,v))
            todo.append(v)
    assert nx.is_directed_acyclic_graph(h) and {u for u in h if not h[u]}=={end}
    assert set(force)<={u[0] for u in h}
    assert {p for p,_ in h if op(p)[0] in ('st','std')}==({0xce4c,0xce4e} if frame else set())
    assert {p for p,_ in h if op(p)[1].startswith('r1,') or op(p)==('pop','r1')
            or (op(p)[0]=='movw' and op(p)[1].startswith('r0,'))}=={0xd186,0xd564}
    assert [op(p) for p in (0xd182,0xd184,0xd55e,0xd560)]==[
        ('in','r0, 0x3f'),('push','r0'),('pop','r0'),('out','0x3f, r0')]
    stores = {p for p,_ in h if op(p)[0]=='out' and op(p)[1].startswith('0x3f,')}
    if not (short or frame):
        assert [op(p) for p in (0xd436,0xd524,0x23682,0x23696)]==[
            ('in','r13, 0x3f'),('out','0x3f, r13'),('in','r18, 0x3f'),('out','0x3f, r18')]
        stores -= {0xd524,0x23696}
    assert stores=={0xd560}
    if frame:
        assert [op(p) for p in (0xce48,0xce4a,0xce4c,0xce4e)]==[
            ('ldi','r30, 0xec'),('ldi','r31, 0x07'),('st','z, r1'),('std','z+1, r1')]
    assert {p for p,_ in h if op(p)[0]=='sts' and op(p)[1].startswith('0x04fb,')}=={0xd274}
    for p in (0xd186,0xd20a,0xd26e,0xd272,0xd274,0xd42e,0xd432):
        assert not nx.has_path(nx.restricted_view(h,[(p,())],[]),root,end)
    assert irq['cost']('reti')==5 and irq['cost']('jmp')==3
    return h


def verify(ins,irq):
    h = graph(ins,irq,frame=False,short=True)
    t = 8+nx.dag_longest_path_length(h)+5
    assert len(h)==216 and t==322
    return t


def broad(ins,irq):
    op = lambda p: paths.wake.axes.operation(ins,p)
    frame = graph(ins,irq,frame=True)
    h = graph(ins,irq,frame=False)
    assert (len(frame),len(h))==(361,461)
    assert [op(p) for p in (0xd43e,0xd442,0xd490,0xd662,0xd664)]==[
        ('ldi','r24, 0x00'),('ldi','r16, 0x00'),('cpi','r24, 0x02'),
        ('cp','r16, r1'),('cpc','r17, r1')]
    assert ins[0xd492][1]=='brcs' and ins[0xd666][1]=='brne'
    def node(p):
        return p,()
    def between(g,a,b):
        return (nx.descendants(g,node(a))|{node(a)}) & nx.ancestors(g,node(b))
    def cut(hidden,p):
        edge = node(p),node(p+2)
        assert h.has_edge(*edge)
        return nx.restricted_view(h,hidden,[edge])
    # Any path reaching the release test with a nonzero low key byte
    # must take BRNE. Check the possible writes, including the millis call.
    for pc in (0xd492,0xd666):
        assert not nx.has_path(nx.restricted_view(h,[node(0xd43a)],[]),node(0xd17e),node(pc))
    region = between(h,0xd43a,0xd666)
    keys = set()
    for u in region:
        p = u[0]
        m,a = op(p)
        assert m in ('sbis','sbic','sbrc','rjmp','brcs','brcc','breq','brne','call','ret',
                     'cli','in','out','lds','ldi','subi','movw','cp','cpc','cpi')
        if a.startswith(('r1,','r0,','r16,')) and m!='cp':
            assert m=='ldi' and a.startswith('r16,')
            if p!=0xd442:
                assert a!='r16, 0x00'
                keys.add(u)
    assert len(keys)==12 and not any(nx.has_path(h,u,node(0xd442)) for u in keys)
    for p,q in ((0xd662,0xd664),(0xd664,0xd666),(0xd490,0xd492)):
        assert set(h.pred[node(q)])=={node(p)}
    # If none of these loads occurs, the preceding multi-key test sees
    # zero. Its longer fallthrough cannot be combined with the release.
    none = nx.restricted_view(h,keys,[])
    prefix = between(none,0xd43a,0xd492)
    assert {p for p,_ in prefix if op(p)[1].startswith('r24,')}=={0xd43e,0xd490}
    assert not nx.has_path(nx.restricted_view(none,[node(0xd43e)],[]),node(0xd43a),node(0xd492))
    durations = [8+nx.dag_longest_path_length(g)+5 for g in
                 (frame,cut(keys,0xd492),cut([],0xd666),h)]
    assert durations==[554,604,601,628]
    return max(durations[:3])


def check(g,entry,ins,irq,mask,bypass,busy):
    for test,p,a in ((verify,0xd328,'r24, 0x1f'),(verify,0xd432,'r24, 3'),
                     (broad,0xd272,'r24, 0xfc'),(broad,0xd44a,'r16, 0x00')):
        try:
            test(ins|{p:(*ins[p][:2],a)},irq)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    print('SPLIT_PWM',verify(ins,irq),broad(ins,irq),'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=check)
