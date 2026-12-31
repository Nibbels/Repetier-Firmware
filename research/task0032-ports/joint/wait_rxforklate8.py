"""X44 #2995. Bound the last eight waiting starts across all 640 UART phases."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkwide as wide

m,tr,v=wide.m,wide.tr,wide.v
FIRST=wide.FIRST
B3,B4=80613,84709
# Offsets from the nominal first byte except for REL8.
RETI6,LOW8,REL8,HIGH8=75260,81498,81261,83463
TURNS=('turnOld','turnNew')


def witness(groups,op):
    """Minimum linked suffixes for the two possible TOP updates in X8107."""
    w=m.h.w
    for kind in TURNS:
        dag,path=groups[kind]
        anchor=m.h.p.one(dag,0x2d694)
        arm=m.h.p.one(dag,0x2ee12)
        assert nx.has_path(dag,anchor,arm)
        probes=[u for u in dag if u[0] in (0xe83c,0xe8fa)]
        assert not nx.has_path(nx.restricted_view(dag,probes,[]),w.START,w.END)
        assert all(op(u[0])==('lds','r24, 0x0084') for u in probes)
        # path() checked the lower cost of every conditional edge.
        def remaining(node):
            return nx.shortest_path_length(dag,node,w.END,weight='weight')+w.RETI
        assert {u[0]:remaining(u) for u in probes}=={0xe83c:106,0xe8fa:92}
        assert remaining(anchor)>=2991 and path['minFull']>=3563
    assert wide.opening(groups['cancel'][0],op,'cancel')==609
    return dict(afterAnchor=2991,afterProbe=92,open8=609)


def linked(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    with redirect_stdout(sys.stderr):
        _,g,cuts,op,cost=m.h.r.prepare(root,archive,root)
        m.h.x.prior.division(op)
        groups={kind:m.path(g,cuts,op,cost,kind) for kind in (*TURNS,'cancel')}
        return witness(groups,op)


def bounds(paths,single):
    """Exclude the costly pair only when A and the specified B both intervene."""
    until=tr.prev.rank(0)-v.READ
    if (tr.s.TX,v.RX,v.FRAME,v.READ,until)!=(84,82,640,33,1246):
        raise ValueError('Different wire or deadlines')
    if v.FRAME+until+231>=wide.f.edge.rx.GAP:
        raise ValueError('Two A services possible from the earlier flag')
    # From min(t,B3) until RETI of a returning X8107. The earlier
    # pending B or RX prevents new UART admissions in this interval.
    tail=max(max(paths[q]['ret'][:3]) for q in TURNS)
    if min(paths[q]['minFull'] for q in TURNS)<=v.FRAME+until:
        raise ValueError('X8107 could start after the earlier flag')
    reti=B3+tr.s.TX+270+231+tail
    # DIR is inside X8107, strictly after the Timer1 counter anchor.
    delay=max(m.period(8107)+5-2991-wide.f.mt.COST['turn'],160+5-92)
    if reti+delay>=LOW8:
        raise ValueError('B33633 could overlap returning X8107 and fresh X8108')
    # For B33634 the only possible old timer is X8108. Count both
    # earlier UART services before its anchor even at the shortest RX.
    short=66
    if not (REL8<127*v.FRAME<REL8+609 and 128*v.FRAME<REL8+609+short and
            2*61>=short and 4*61>=2*short):
        raise ValueError('Missing mandatory RX before the X8108 anchor')
    low8=paths['cancel']['anchor'][0]+m.period(8108)-4
    next9=REL8+low8+2*short
    # Upper bound to the new selection *before* adding any fresh price.
    fresh=131*v.FRAME+tr.s.TX+339+231+single[2]
    if (HIGH8>B4-until or LOW8>HIGH8 or REL8+319>HIGH8 or
            next9<=fresh or next9<=127*v.FRAME+until):
        raise ValueError('Timer1 pair not excluded near the last byte')
    return dict(reti7=reti,flag8=reti+delay,earliest9=next9,latestFresh=fresh)


def reads(delta,calendar,clock,classes,paths,single):
    """All ranks beginning at index 124 or later. Times in calendar/classes are absolute."""
    if type(delta) is not int or not -320<=delta<=319 or wide.COUNT!=132:
        raise ValueError('Expected a phase of the 132-byte stream')
    proof=bounds(paths,single)
    first=FIRST+delta
    start=first+124*v.FRAME
    through=first+131*v.FRAME+tr.prev.rank(0)-v.READ
    svc=clock['service']
    active=[[tuple(r) for r in seq if r[1]+lag>=start and r[1]<=through]
            for seq,lag in zip(calendar,(svc['compb'],svc['overflow']),strict=True)]
    if (active!=[[(33633,FIRST+B3,270),(33634,FIRST+B4,339)],[]] or
            RETI6>=start-FIRST-v.FRAME or svc['compb']>1566 or svc['overflow']>1652):
        raise ValueError('Unexpected late calendar')
    maxima={name:[0]*3 for name in classes}
    tight=[]
    for i in range(124,132):
        t=first+i*v.FRAME
        for k in range(min(3,132-i)):
            limit=tr.prev.rank(k)
            end=t+limit-v.READ
            flags=calendar if k else tuple([r for r in seq if r[1]>=t-v.FRAME] for seq in calendar)
            jobs=tr.eligible(t,end,flags,svc)
            for name,(early,before,fee,curve) in classes.items():
                if early>end or before<=t:
                    continue
                j=k+int(bool(fee))+len(jobs)
                fixed=tr.s.TX+k*v.RX+v.READ+fee+sum(p for _,p in jobs)
                price=fixed+curve[j]
                if price>limit:
                    if (k or name!='after' or fee!=231 or j!=2 or
                            jobs not in ([(33633,270)],[(33634,339)])):
                        raise ValueError('Uncovered late read',i,k,name,jobs)
                    # Without B or A, even the full pair price suffices.
                    absent=tr.s.TX+v.READ+max(fee,jobs[0][1])+curve[1]
                    price=max(absent,fixed+single[2])
                    tight.append([i,k,name])
                if price>limit:
                    raise ValueError('Late deadline',i,k,name,price)
                maxima[name][k]=max(maxima[name][k],price)
    return dict(byRun=list(map(max,zip(*maxima.values()))),classes=maxima,
                singleNeeded=tight,bounds=proof)


if __name__=='__main__':
    print('WAIT_RXFORKLATE8',json.dumps(linked(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
