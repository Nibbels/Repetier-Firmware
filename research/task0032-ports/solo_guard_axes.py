"""Linked TX queue cases in the local four-guard build. Same inputs as solo_guard_queue."""
from functools import cache
from pathlib import Path
import sys
import networkx as nx
import solo_guard_queue as queue

ARM = 0x1e0e8
NULL = {0x36f5c:0x36f60}
CASES = {
    'X': {0x30db2:0x30db4,0x30ffa:0x30ffe,0x31016:0x3101a},
    'Y': {0x30dbc:0x30dc0,0x30df0:0x30df4,0x30e0c:0x30e10},
    'Z': {0x31260:0x31264},
    'E': {0x316ec:0x316f0},
    'pure': {0x30db2:0x30db6,0x30dbc:0x30dbe,0x31260:0x31262,0x31658:0x3165a},
    'stable': {0x36c94:0x36c98},
    'noPulse': {0x36d34:0x36d36},
    'cadence': {0x36c8c:0x36c98,0x36d1e:0x36d20},
}
# A skipped test imposes no restriction. Each of these variants rules
# out one expensive path independently of the motion's primary axis.
for key,choice in (('noX',{0x30db2:0x30db6}),('noY',{0x30dbc:0x30dbe}),
                   ('oneStart',{0x30f56:0x30f5c})):
    CASES[key+'Quiet']={**choice,**CASES['stable'],**CASES['noPulse']}
    CASES[key+'Early']={**choice,0x36d1e:0x36d20}

EXPECTED={
    0x268a4: (260, set(CASES)),
    0x30d86: (87, {'X','Y','Z','pure','cadence','noXQuiet','noYQuiet','oneStartQuiet'}),
    0x30d8a: (1388, set(CASES)-{'E','noPulse'}),
}


def operation(ins,p):
    return ins[p][1],ins[p][2].split(';')[0].strip().lower()


def nested(ins,irq):
    from pwm_sample_state import SKIP
    todo=[vector*4 for vector in (21,22,23,25,26,32)]
    seen=set()
    assert all(ins[p][1]=='jmp' for p in todo)
    while todo:
        p=todo.pop()
        if p in seen:
            continue
        seen.add(p)
        w,op,arg=ins[p]
        if op in ('ret','reti'):
            continue
        if op in ('call','rcall','jmp','rjmp') or op.startswith('br'):
            todo.append(irq['target'](arg))
            if op in ('jmp','rjmp'):
                continue
        if op in SKIP:
            todo.append(p+w+ins[p+w][0])
        assert op not in ('icall','eicall','ijmp','eijmp','xch','lac','las','lat')
        if op=='sts':
            assert not arg.lower().startswith(('0x168b,','0x168c,'))
        todo.append(p+w)
    stores={p for p in seen if ins[p][1] in ('st','std')}
    # As in solo_adc_z, assume valid objects, indices, interrupt state
    # and stack. Pin every reachable indirect store in this image.
    assert len(seen)==1218
    assert stores=={0x25b42,0x25b44,0x25c5c,0x25c5e,0x25f5e,0x25f60,0x25f7c,
                    0x25f7e,0x26162,0x26174,0x261ce,0x261d0,0x261e4,0x261e6,
                    0x261e8,0x261ea,0x261f4,0x2641a,0x2641c,0x2642e,0x2ab66}
    print('NESTED',len(seen),len(stores))


def slot(h,entry,ins,irq):
    def node(pc):
        u,=(u for u in h if u[0]==pc)
        return u
    load,empty,later=map(node,(0x26cb6,0x26ce4,0x36f5c))
    for p,data in ((0x26cb6,('lds','r24, 0x168b')),(0x26cba,('lds','r25, 0x168c')),
                   (0x26cbe,('or','r24, r25')),(0x36f52,('lds','r28, 0x168b')),
                   (0x36f56,('lds','r29, 0x168c')),(0x36f5a,('sbiw','r28, 0x00'))):
        assert operation(ins,p)==data
        assert set(h.pred[node(p+ins[p][0])])=={node(p)}
    assert set(h.pred[empty])=={node(0x26cc0)}
    for pc,dst in ((0x26cc0,0x26ce4),(0x36f5c,0x36f60)):
        assert ins[pc][1]=='breq' and irq['target'](ins[pc][2])==dst
    for site in map(node,(0x26cfa,0x26cfc)):
        assert not nx.has_path(nx.restricted_view(h,[empty],[]),entry,site)
        assert not nx.has_path(h,later,site) and nx.has_path(h,site,later)
    region=nx.descendants(h,load)&nx.ancestors(h,later)
    assert len(region)==674
    for u in region:
        op,arg=operation(ins,u[0])
        assert op not in ('st','std','xch','lac','las','lat')
        if op=='sts':
            assert not arg.startswith(('0x168b,','0x168c,'))


def arms(h,ins,irq):
    # Every enable requires reading a cleared OCIE0A. No old Timer1
    # disable can precede such an enable in this queue graph.
    starts={u for u in h if u[0]==ARM}
    assert len(starts)==13
    assert not any(v[0]==0x39ada for u in starts for v in nx.ancestors(h,u))
    guards={0x30eb2,0x30f52,0x1e11a}
    todo=list(starts)
    seen=set()
    while todo:
        u=todo.pop()
        if u in seen:
            continue
        seen.add(u)
        assert not u[-1]
        if u[0] not in guards:
            assert h.pred[u]
            todo.extend(h.pred[u])
    assert nx.is_directed_acyclic_graph(h.subgraph(seen))
    assert {v[0] for u in seen if u[0]==0x1e022 for v in h.pred[u]}=={p+6 for p in guards}
    for p in guards:
        assert operation(ins,p)==('lds','r22, 0x006e')
        assert operation(ins,p+4)==('sbrs','r22, 1')
        assert ins[p+6][1] in ('call','jmp') and irq['target'](ins[p+6][2])==0x1e022
        for to,src in ((p+6,p+4),(p+4,p)):
            assert {v[0] for u in seen if u[0]==to for v in h.pred[u]}=={src}
    # The single possible pair is in queue.arms. Its intervening region
    # is closed. Successful first enable forces the second test to skip.
    first,=(u for u in starts if u[1][-1]==0x30ebc)
    test,=(u for u in h if u[0]==0x30f56)
    region=nx.descendants(h,first)&nx.ancestors(h,test)
    assert len(region)==65 and not nx.has_path(h,test,first)
    assert operation(ins,ARM)==('sts','0x006e, r19')
    assert operation(ins,ARM-2)==('ori','r19, 0x02')
    for u in region:
        op,arg=operation(ins,u[0])
        assert not u[-1] and op in ('adc add breq brge brne cpc cpi cpse ldi lds ret '
                                    'rjmp sbc sbci sbiw sbrs sts sub subi').split()
        if op=='sts':
            assert int(arg.split(',')[0],0)>=0x200
    assert len(seen)==1040
    print('ARM',len(seen),len(region))
    return first,test


def advance(ins,irq):
    """Maximum COMPA cost with the local heater-failure latch, by disable."""
    from pwm_sample_state import edge_cycles, SKIP
    start=irq['target'](ins[84][2])
    assert start==0x259c8
    for p,data in ((0x259d0,('eor','r1, r1')),(0x259fa,('ldi','r24, 0x01')),
                   (0x259fc,('sts','0x0809, r24')),(0x25a2c,('lds','r18, 0x0809')),
                   (0x25a30,('cpse','r18, r1'))):
        assert operation(ins,p)==data

    @cache
    def walk(pc,link,latch=False):
        width,opcode,arg=ins[pc]
        nxt=pc+width
        if opcode=='reti':
            return {False:5}
        if pc==0x25b46:  # eight iterations verified by solo_guard_vectors
            return {k:t+24 for k,t in walk(pc+6,link,latch).items()}
        if opcode=='rjmp':
            opts=(irq['target'](arg),)
        elif opcode.startswith('br'):
            opts=nxt,irq['target'](arg)
        elif opcode in SKIP:
            opts=(nxt,) if link and latch and pc==0x25a30 else (nxt,nxt+ins[nxt][0])
        else:
            assert opcode not in ('jmp','ret','call','icall','rcall','ijmp','eijmp','sei')
            opts=(nxt,)
        disable=opcode=='sts' and arg.lower().startswith('0x006e,')
        if disable:
            assert pc in (0x25ada,0x25bf4)
        if 0x259d0<pc<0x25a30:
            op,params=operation(ins,pc)
            assert op in 'in push ldi lds and andi cbi sts cpse rjmp brne breq'.split(),hex(pc)
            assert not params.startswith('r1,')
            if op=='sts' and pc!=0x259fc:
                assert int(params.split(',')[0],0) not in (1,0x0809)
        out={}
        for v in opts:
            if v in (0x259fc,0x25a30):
                assert pc=={0x259fc:0x259fa,0x25a30:0x25a2c}[v]
            assert not (pc<0x259d0<v)
            cost=edge_cycles(ins,irq['cost'],irq['target'],(pc,),(v,))
            for cut,t in walk(v,link,latch or pc==0x259fc).items():
                key=cut or disable
                out[key]=max(out.get(key,0),t+cost)
        return out
    assert {k:t+8 for k,t in walk(start,False).items()}=={False:248,True:182}
    linked={k:t+8 for k,t in walk(start,True).items()}
    assert linked=={False:234,True:168}
    print('COMPA',linked[False],linked[True])
    return linked


def profiles(h,ins,irq,mask,link,site,condition):
    from pwm_sample_state import edge_cycles
    first,test=link
    drop={0x2690a+i*14 for i in range(4)}
    for pc,dest in condition.items():
        assert ins[pc][1] in ('sbrc','sbrs','brne','breq','brcc','cpse')
        assert dest in {v[0] for u in h if u[0]==pc for v in h[u]}

    @cache
    def path(u,left,started):
        if not h[u]:
            assert ins[u[0]][1]=='reti'
            return {(0,False):[()]}
        data={}
        for v in h[u]:
            if v[0] in drop or condition.get(u[0],v[0])!=v[0]:
                continue
            if started and u==test and v[0]!=0x30f5c:
                continue
            t=edge_cycles(ins,irq['cost'],irq['target'],u,v)
            pre=(t,) if v not in mask else ()
            suffixes=({(0,False):[()]} if len(pre)==left else
                      path(v,left-len(pre),started or u==first))
            for (j,a),rows in suffixes.items():
                slot=j+len(pre)
                record=a or u[0]==ARM
                choices=data.setdefault((slot,record),[])
                for row in rows:
                    s=pre+tuple(t+x for x in row)
                    if any(all(m<=n for m,n in zip(s,item)) for item in choices):
                        continue
                    choices[:]=[item for item in choices if not all(m>=n for m,n in zip(s,item))]
                    choices.append(s)
        return data
    u,=(u for u in h if u[0]==site and u[-1])
    out=path(u,5,False)
    assert out
    return [(a,s) for (j,a),rows in out.items() for s in rows]


def fixed(site,rows,price,a,first):
    # queue.arms also counts optional admissions. Thus an enable at
    # 0x30d8a precedes all admissions. At 0x30d86 a pair must start at
    # index zero. At 0x30d7e/82 two selections always precede an enable.
    for arm,seq in rows:
        if site in (0x30d7e,0x30d82):
            assert seq[:2]==(2,4)
            seq=seq[:2]
        if site not in (0x30d7e,0x30d82,0x30d86,0x30d8a):
            assert not arm
        for positions in ([()] + [(i,) for i in range(len(seq))] +
                          ([(0,i) for i in range(1,len(seq))] if arm and site==0x30d86 else [])):
            reads=0
            paid=price['T']
            for i,slot in enumerate(seq):
                tick=slot+paid
                if tick>=1532:
                    return False
                if i in positions:
                    if tick<first:
                        break
                    paid+=a[len(positions)==2 and i==0]
                else:
                    if tick+price['read']>=(reads+2)*640:
                        return False
                    paid+=price['R']
                    reads+=1
                    if slot+paid<reads*640:
                        break
            else:
                return False
    return True


def fits(site,rows,price,a,first):
    # Independently branch at each opportunity. A single A may start
    # anywhere, a pair only in slot one with a disabling first service.
    def check(arm,seq):
        if site in (0x30d7e,0x30d82):
            seq=seq[:2]

        def visit(i,r,paid,available):
            if i>=len(seq):
                return False
            t=price['T']+seq[i]+price['R']*r+paid
            if t>=1532 or t+price['read']>=(r+2)*640:
                return False
            if t>=first and available:
                if not visit(i+1,r,paid+a[False],False):
                    return False
                if i==0 and arm and site==0x30d86 and not visit(1,0,a[True],True):
                    return False
            return t+price['R']<(r+1)*640 or visit(i+1,r+1,paid,available)
        return visit(0,0,0,True)

    result=all(check(arm,seq) for arm,seq in rows)
    assert result==fixed(site,rows,price,a,first)
    return result


def refine(g,entry,ins,irq,price):
    h=queue.queue(g,entry,ins,irq)
    nested(ins,irq)
    slot(h,entry,ins,irq)
    link=arms(h,ins,irq)
    a=advance(ins,irq)
    mask=irq['admission_blocked_states'](g,ins)
    for pc in queue.LIMITS:
        def rows(c):
            return profiles(h,ins,irq,mask,link,pc,c)
        allrows=rows(NULL if pc in (0x26cfa,0x26cfc) else {})
        delay,expected=EXPECTED.get(pc,(1,set()))
        assert fits(pc,allrows,price,a,delay)
        if delay>1:
            assert not fits(pc,allrows,price,a,delay-1)
            ok=set()
            for name,c in CASES.items():
                group=rows(c)
                if fits(pc,group,price,a,1):
                    ok.add(name)
            print('CASES',hex(pc),sorted(ok))
            assert ok==expected
        print('FIRST_A',hex(pc),delay,'byte=0')
    print('QUEUE_AXES 2653 remaining=3 conditional=0 releaseProof=False')


def verify(g,entry,ins,irq,name,price):
    queue.verify(g,entry,ins,irq,name,price)
    refine(g,entry,ins,irq,price)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    queue.paths.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
