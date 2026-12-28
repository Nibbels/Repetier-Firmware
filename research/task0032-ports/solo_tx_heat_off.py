"""X44 #2995, COMPB after a masked revoke of both heaters.
Use the solo_tx_heat_shared inputs and hypotheses.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_fg_terminal as terminal
import solo_tx_heat_shared as prior

chain,dms,grid = prior.chain,prior.dms,prior.grid
THERMAL = {p:n for p,n in terminal.LEVEL.items() if not 0x27740<=p<=0x27744}
PLAIN = {0xdc9c:0,0xdc9a:1,0xdc98:2,0xf08a:1,0xf08c:0,0x2b4f6:1,0x2b4f8:0}


def proof(ins,labels,contexts,closed,sites,cost,target,cumulative):
    import networkx as nx
    import solo_tx_fg_terminal as terminal
    op=lambda p:terminal.dms.axes.op(ins,p)
    for p,r,addr in [(0xd158,24,0x7ec),(0xd180,24,0x7ed),(0xdbd2,25,0x7ec),(0xdbf4,25,0x7ed)]:
        assert op(p)==('lds',f'r{r}, 0x{addr:04x}') and op(p+4)==('and',f'r{r}, r{r}')
    assert [(ins[p][1],target(ins[p][2])) for p in (0xd15e,0xd186,0xdbd8,0xdbfa)]==[
        ('breq',0xd180),('brne',0xd18a),('breq',0xdbf4),('breq',0xdc1c)]
    # The only positive heater writer in HAL.cpp cannot run within
    # seven selections after either channel was revoked.
    assert op(0xe56a)==('st','x, r11') and op(0xdc7c)==('st','z, r1')
    assert (0xe3de,0) not in contexts
    grant=contexts[0xe3de,1]
    h=grant['graph']
    u=grant['entry']
    for _ in range(8):
        assert u[1] and ins[u[0][0]][1]=='push'
        u,=h[u]
    assert [op(p) for p in (0xdc98,0xdc9a,0xdc9c)]==[
        ('push','r28'),('in','r28, 0x3f'),('cli','')]
    assert target(ins[0x2b44e][2])==0xdc98
    for p in (0xf098,0x2b504):
        assert target(ins[p][2])==0x2b444
    assert {u[0][0] for c in contexts.values() for u,v in c['calls'].items()
            if v==(0xdc98,1)}=={0x277e4,0x27de6}
    # KILL in these four contexts always follows revokeAllHeaters.
    for p,q in ((0x116a8,0x116a4),(0x246fa,0x246f6),(0x2783c,0x27838),(0x3308c,0x33082)):
        assert p in terminal.KILL
        seen=0
        for c in contexts.values():
            for u in c['calls']:
                if u[0][0]!=p:
                    continue
                h=c['graph']
                v,=(v for v in c['calls'] if v[0][0]==q)
                assert c['calls'][v]==(0xdc98 if p==0x3308c else 0x2b444,0)
                assert not nx.has_path(nx.restricted_view(h,[v],[]),c['entry'],u)
                assert not any(w[1] for w in ({u,v}|(nx.descendants(h,v)&nx.ancestors(h,u))))
                seen+=1
        assert seen
    print('HEAT_OFF_SITES',4,flush=True)


def hook():
    old = grid.pair.adc_phase.prices
    def probe(analyze,*args):
        def mark(*a,stream,profile):
            def tags(*values):
                t = stream['sites'](*values)
                assert {0xd160,0xd18a,0xdbda,0xdbfc}.isdisjoint(t)
                return t|dict.fromkeys((0xd160,0xd18a,0xdbda,0xdbfc),8192)
            return analyze(*a,stream={'sites':tags},profile=profile)
        return old(mark,*args)
    return patch.object(grid.pair.adc_phase,'prices',probe)


def charges(extra):
    exclude = grid.pair.FAN|grid.pair.LOW_MUX|grid.pair.KEYS|8192
    result = tuple(max(t for (m,n),t in extra.items() if not m&exclude and m&9==r and n<=1)
                   for r in (0,1,8,8))
    assert result==(656,742,725,725)
    assert result[0]<=result[1]
    print('HEAT_OFF_CHARGE',result,flush=True)
    return result


def before(row,active,returns,pending,gap,*,first_zero_gap=None):
    """A fresh Timer1 starting on the second open instruction before CLI."""
    assert first_zero_gap is None and row[1]<gap
    yield (row[0],)+tuple(row[1]+x for x in active[:6])
    for j,t in returns.items():
        assert j in (4,5)
        yield ((row[0],)+tuple(row[1]+x for x in active[:j])+
               tuple(t+x for x in row[2:8-j]))


def qualify(data,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,follow=None):
    no_cut,off = data
    profile = THERMAL|PLAIN
    assert adjusted.keys().isdisjoint(profile)
    # No extra foreground slots before CLI, no early COMPB or overflow
    # inside the old Timer1 or a pending comparison in the first slots.
    assert gap==13 and max(pending)==227 and not (chain.COMMON & chain.phase.visible(2,1531))
    assert tx+626+3+227+233+3*82+87<=1506<1532
    rest = {k:b for k,b in remaining.items() if k[1] not in profile}
    for empty,entry in ((False,fresh),(True,(short,{}))):
        for thermal in (False,True):
            for level in range(3):
                group = {k:b for k,b in remaining.items() if (k[0] in dms.NULL)==empty
                         and (THERMAL if thermal else PLAIN).get(k[1])==level}
                if not group or (not thermal and level==2 and not empty):
                    # An ordinary, nonterminal foreground can enter a second
                    # Timer1 after CLI. Keep this rare two-opening case intact.
                    rest.update(group)
                    continue
                for p,q in group:
                    assert max(costs[p])<=2 and max(costs[p].values())<=626
                    assert max(table[q][:level],default=0)<=3
                def check(keys,curves,b,walks):
                    with patch.object(chain,'walks',walks):
                        r=chain.check(keys,rows,b,curves,*entry,costs,gap,pending,
                            allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
                    for k,v in r.items():
                        if v&group[k]:
                            rest[k]=rest.get(k,0)|(v&group[k])
                if thermal:
                    check(group,no_cut,prices,chain.walks)
                check(group,table,off,partial(terminal.limited,limit=level) if thermal else chain.walks)
                if level==2:
                    # After a terminal write a regular new Timer1 is
                    # excluded. For the other case the early T1 cannot
                    # return within seven selections.
                    assert thermal or not entry[1]
                    check(group,table,prices,before)
    print('HEAT_OFF',name,tx,first,chain.counts(rest),sum(b.bit_count() for b in rest.values()),
          [(hex(p),hex(q)) for p,q in sorted(remaining.keys()-rest.keys())],'releaseProof=False',flush=True)
    if follow:
        follow(name,tx,first,rest,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending)
    return rest


def run(root,observer,archive,*,follow=None):
    fg,profile = terminal.foreground,grid.profile
    caps,prices = [],[]
    def capture(*args):
        result = fg(*args)
        proof(*args)
        caps.append(result[1])
        return result
    def watch(*args):
        extra = profile(*args)
        prices.append(charges(extra))
        return extra
    def check(*args):
        c, = caps
        b, = prices
        qualify((c,b),*args,follow=follow)
    with hook(),patch.object(terminal,'foreground',capture),patch.object(grid,'profile',watch):
        prior.run(root,observer,archive,follow=check)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
