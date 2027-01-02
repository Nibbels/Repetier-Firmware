"""Path-specific timer checks for the X44 N197 sweep."""
from functools import lru_cache
import networkx as nx
import reloc_light as light


def prices(tree,arduino,native,*,fan=0):
    # Reuse the official constant-tracked B graph and the image comparisons.
    records=[]
    def inspect(g,root,ins,cost,target,code,other):
        from pwm_sample_state import edge_cycles,SKIP,operands
        assert ins[0x2b80e][1]=='lds' and operands(ins[0x2b80e][2])==('r24','0x07f7')
        assert ins[0x2b812]==(2,'cpse','r24, r1') and ins[0x2b814][1]=='rjmp'
        assert ins[0x2b816][1]=='cbi'
        # Alternative B42240 envelope. Heater phase = 254, no 196/391
        # counter edge, ADC strictly interior, every valid channel on MUX5.
        # This leaves ALL fan branches enabled, including kickstart.
        omit={0x2b7e6,0x2b7f8,0x2b878,0x2bb52,0x2b8ec,0x2b99a}
        assert 2*(42240-1)%256==254 and 42240%391==12
        assert code[0x1db6:0x1db9]==other[0x1db6:0x1db9]==bytes([13,15,12])
        for site in omit:
            assert any(u[0]==site for u in g)
        for pc,op in [(0x2b7e2,'cpi'),(0x2b7f4,'cpi'),(0x2b870,'cpi'),
                      (0x2bb4a,'cpi'),(0x2b8ea,'brcs'),(0x2b998,'sbrs')]:
            assert ins[pc][1]==op
        def bound(off,phase=False):
            paths={root:8};end=0
            for u in nx.topological_sort(g):
                if u not in paths:continue
                val=paths.pop(u)
                if light.MARKS.get(u[0]) in set('FHWKAR'):continue
                if off and u[0]==0x2b814:continue
                if phase and u[0] in omit:continue
                if not g[u]:
                    assert ins[u[0]][1]=='reti'
                    end=max(end,val+cost('reti'))
                for v in g[u]:
                    paths[v]=max(paths.get(v,0),val+edge_cycles(ins,cost,target,u,v))
            assert not paths
            return end
        assert (bound(False),bound(True))==(553,517)
        assert (bound(False,True),bound(True,True))==(534,498)
        @lru_cache(None)
        def checked(pcs):
            # Entry to vector costs five clocks. JMP and RETI are in the trace.
            vector=pcs[0]
            assert vector in (84,88) and pcs[1]==(0x2b144 if vector==84 else 0x2b70a)
            assert ins[pcs[-1]][1]=='reti'
            total=5+cost('reti')
            stack=[]
            for pc,nxt in zip(pcs,pcs[1:]):
                size,op,arg=ins[pc]
                assert code[pc:pc+size]==other[pc:pc+size]
                if op in ('rjmp','jmp','call','rcall'):
                    if op in ('call','rcall'):stack.append(pc+size)
                    assert target(arg)==nxt
                elif op=='ret':
                    assert stack.pop()==nxt
                elif not (op.startswith('br') or op in SKIP):
                    assert pc+size==nxt
                total+=edge_cycles(ins,cost,target,(pc,),(nxt,))
            last=pcs[-1]
            assert not stack and code[last:last+2]==other[last:last+2]
            if vector==88:
                assert set(light.MARKS).intersection(pcs)=={0x2b97a}
                j=pcs.index(0x2b80e)
                assert pcs[j:j+3]==(0x2b80e,0x2b812,0x2b814 if fan else 0x2b816)
                assert not omit.intersection(pcs)
                assert total<=(534 if fan else 498)
            elif 0x2b36a in pcs:
                assert 0x2b176 not in pcs and 0x2b290 in pcs and 0x2b29c in pcs
                assert total==145
            else:
                assert total==231
            return total
        records.append(checked)
    light.graph(tree,arduino,native,observer=inspect)
    checked,=records
    return checked


def schedule(d,wrap):
    # Publication 42208 completed after the preceding TOV3. No new wrap
    # can occur through B42240, even at the coarse B bound.
    f=183340544
    assert (42240%125,42240%4)==(115,0)
    n,t,i,_=d['published'][-1]
    prev=d['rows']['22'][n-1]
    assert (n,i)==(42208,1) and prev[0]==f-32*4096 and prev[1]<t<prev[-1]
    assert wrap==27101440 and (prev[0]-wrap)%light.WRAP
    assert (prev[0]-wrap)//light.WRAP==(f+3834+1567-wrap)//light.WRAP


def verify(whole,tail,checked,*,fan=0):
    assert tail['fan']==[fan]
    rows=whole['rows']
    (b,)=([f,s,r] for f,s,_,r in rows['22'] if f==183340544)
    assert b[2]-b[1]==checked(tuple(tail['bp']))
    for (f,s,r),seq in zip(rows['21'],tail['ap'],strict=True):
        assert r-s==checked(tuple(seq))
        assert (0x2b36a in seq)==(r-s==145)
