"""X44 #3002/#1438. Last pickup openings through the heater grant."""
from functools import lru_cache
import json
import sys
from unittest.mock import patch

import networkx as nx
from parallel.d import arm_current as arm, follow_arm as follow, first_e, phase

FRESH = {0xe602:0xe608,0xe610:0xe61e,0xe638:0xe63a,0xe71c:0xe720,
         0xe724:0xe728,0xe72e:0xe780,0xe888:0xe88a,0xe8b2:0xe8b6,
         0xe8b6:0xe8ba,0xe8c0:0xe8c2,0xebf0:0xebf2,0xecec:0xecf0,
         0xecf4:0xecf8,0xebea:0xebec,0x31372:0x31374}


def linked(g,blocked,price):
    start, = (u for u in g if u[0]==0xec26 and u not in blocked)
    sub = nx.subgraph_view(arm.select(g,follow.NORMAL),filter_node=lambda u:u[0]!=0x2cf08)
    h = nx.DiGraph(sub.subgraph(nx.descendants(sub,start)|{start}))
    end, = (u for u in h if u[0]==0xe6a2)
    high = {}
    seen = {}
    todo = [(end,0,None,5)]
    while todo:
        u,k,last,t = todo.pop()
        assert t<600 and u!=start
        if seen.get((u,k,last),0)>=t:
            continue
        seen[u,k,last] = t
        if u not in blocked:
            if k==0:
                last = u[0]
            line = high.setdefault(hex(last),[0]*7)
            line[k] = max(line[k],t)
            if k==6:
                continue
            k += 1
        assert h.pred[u]
        todo.extend((v,k,last,t+price(v,u)) for v in h.pred[u])
    assert high=={'0xe802':[501,503,504,505,506,507,508],
                  '0xe8f8':[107,109,110,111,112,113,114]}
    # Regular new entry, same occupied line. Ignore an optional gate.
    p = arm.select(g,FRESH)
    @lru_cache(None)
    def slot(u,k):
        assert u[0] not in (arm.ARM,arm.SAMPLE,0x2d450) and p[u]
        if u not in blocked and u[0]!=0xe7ba:
            if k==1:
                return 0
            k -= 1
        return max(price(u,v)+slot(v,k) for v in p[u])
    fresh = [8+slot(next(iter(g)),k) for k in range(1,5)]
    assert fresh==[202,203,204,407],fresh
    return dict(last=high,fresh=fresh)


def check_graph(source,*archives):
    saved = follow.widths
    rows = []
    def inspect(*args):
        rows.append(linked(*args))
        return saved(*args)
    with patch.object(follow,'widths',inspect):
        follow.run(source,*archives)
    assert rows[0]==rows[1]
    return rows[0]


def limits(tail,grant,empty,tx=84):
    # q=0 also works after the return of a previous RX: measure from
    # P + actual RX cost, preserving x >= 1 in the shifted frame.
    room = 1280-33-tx-tail-grant-147*empty
    return dict(room=room, b=room-2, bWithO=room-2-87)


def grid(tail,grant,empty,prices):
    # T1 is excluded through P+1531. Count only phases admitting a
    # strict gap before the next possible completion, not probabilities.
    n = 0
    base = 84+tail+grant+147*empty
    for o,b,i in first_e.geometry():
        picks = tuple(phase.choices(base,o,b,prices[i]))
        assert picks[-1]+82<4096
        n += phase.required(picks,1532)==1
    return n


def immediate(fresh,empty):
    # No B/O. New Timer1 may preempt at any post-grant opening or
    # never. Pre-grant slots also fit in the two-cycle allowance.
    picks = []
    for k in range(3):
        n = k+empty
        delay = max([2*n]+[2*i+fresh[n-i] for i in range(n+1)])
        picks.append(84+501+392+145*empty+82*k+delay)
    assert picks[-1]+82<1920 and picks[1]+33<1920
    return dict(picks=picks,read=picks[0]+33,strictFrom=max(1,picks[0]+33-1279),
                thirdReturn=picks[-1]+82)


def windows(proof):
    direct = proof['last']['0xe802'][0]
    assert all(t<=r[0]+2*i for r in proof['last'].values() for i,t in enumerate(r))
    fast = (264,333,333,333)
    result = {}
    for g in (392,516,537):
        for a in range(2):
            result[f'{g}/{145*a}'] = dict(
                withTX=limits(direct,g,a),withoutTX=limits(direct,g,a,0),
                warm=grid(direct,g,a,first_e.PWM),paired=grid(direct,g,a,fast))
    early = [immediate(proof['fresh'],a) for a in range(2)]
    assert [r['picks'] for r in early]==[[1179,1263,1347],[1326,1410,1693]]
    return dict(late=result,immediate=early)


def run(*args):
    graph = check_graph(*args)
    return dict(sha=arm.current.CURRENT,graph=graph,conditional=windows(graph),
                runHistory=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
