"""X44 #2995, transfer the first TX cap from an earlier STS UDR0.
Use after joint/late.py, with the same first two arguments.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_irq_preserve as raw
from joint import late


def interrupts(code):
    # All admitted competitors commit at least six PUSHes at entry.
    # The model uses the awake three-byte PC, 5 for acceptance, 3 for JMP.
    assert set(raw.VECTORS)=={17,21,22,23,25,26,32,33}
    for v,start in raw.VECTORS.items():
        assert raw.word(code,4*v)&0xfe0e==0x940c and raw.direct(code,4*v)==start
        if v in (17,26):
            continue
        pushes = 0
        for p in range(start,start+24,2):
            w = raw.word(code,p)
            if w&0xfe0f==0x920f:
                pushes+=1
                if pushes==6:
                    break
            else:
                assert w in (0xb60f,0xb60b,0x2411)
        assert pushes==6
    return 5+3+6*2


def timer3(ins,irq):
    assert raw.VECTORS[32]==raw.VECTORS[33]==0xdb6a
    assert ins[0xdb90][1]=='call' and irq['target'](ins[0xdb90][2])==0xdb4e
    assert ins[0xdb68][1]=='ret' and ins[0xdbb8][1]=='reti'
    # Both vectors execute this entire straight sequence, including
    # the call to the adjacent block. Preserve the ten-clock allowance.
    p,total = 0xdb4e,10
    while p<0xdbba:
        width,name,_ = ins[p]
        assert name in ('push','pop','in','out','eor','ldi','sts','st','std','cbi') or (
            p in (0xdb90,0xdb68,0xdbb8))
        total += irq['cost'](name)
        p += width
    assert p==0xdbba and total==111
    return total


def clean(lower):
    # Rebase at the LAST lower-priority selection if any. At that
    # selection there was neither a pending B/O nor a completed RX.
    # No later lower-priority service can delay this suffix.
    for p in range(1,16385):
        b = 1+((p+63)%4096)
        k = (b-p-64)//4096 % 4
        if max(p,b)<=2531:
            assert k==0
    assert max(739+87,850,808)==850
    # At most six seniors, of which at least three must be R for all
    # six slots to be used. The required NEXT RX cannot then end in TX.
    six = lower+27+233+850+3*82
    assert six<min(2470,1+3*640) and six+84<1+3*640 and 1+2+3==6
    # For 8 and 10 slots in late.handoff the previous Timer3 delays
    # the first A by its entire cost. The autonomous gap starts only
    # with that first A. Count R from the Timer3 selection instead.
    eight = 988+233+850+4*82
    assert eight<2470 and lower+eight<min(2531,1+4*640) and 1+2+4==7
    ten = 1124+2*233+850+87+5*82
    assert lower+ten<min(2*2470,4096,1+5*640) and 2+2+5==9
    return six+84,lower+eight,lower+ten


def history(g,start,ins,irq,service):
    from pwm_sample_state import edge_cycles
    _,after = late.transmitter(ins,irq)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:late.ready.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    first, = (u for u in h if u[0]==late.ready.ENTRY)
    for u,v in h.edges:
        h[u][v].update(lo=late.cycles(ins,irq,u,v),
                       hi=edge_cycles(ins,irq['cost'],irq['target'],u,v))
    early = nx.shortest_path_length(h,start,first,weight='lo')
    # Previous TX was outside this Timer1. Even a nested earlier TX
    # must return and resume one instruction before this new dispatch.
    offer = 640-after-1-(5+3)-early
    assert (early,after,offer)==(118,32,481)
    removed,zeros = late.short_returns(h,ins,irq)
    branch = nx.restricted_view(h,removed|zeros,[])
    low = nx.single_source_dijkstra_path_length(branch,first,weight='lo')
    ends = [u for u in branch if u[0]==late.BRANCH and u[-1]]
    def window(n):
        return late.preceding(branch,blocked,low,ends,n)
    assert window(6)==(481,6) and window(7)==(480,7)
    assert window(15)==(462,25) and window(16)==(460,27)
    # Either the 16th prior opening spent a whole competing ISR or
    # all higher-priority requests were absent at that opening.
    assert offer-service<=462 and offer-18>462
    assert late.congestion(25)==3021
    assert clean(0)==(1440,2399,2937)
    charges = clean(timer3(ins,irq))
    assert charges==(1551,2510,3048)
    print('LATE_STS',after,early,offer,service,charges,'releaseProof=False',flush=True)


def run(root,archive):
    late.prices.linked(archive)
    with ZipFile(archive) as z:
        code = z.read(raw.BOARD+'/build/Repetier.ino.elf')[148:247464]
    service = interrupts(code)
    def inspect(g,start,ins,irq,*_):
        history(g,start,ins,irq,service)
    late.ready.phase.run(root,archive,follow=inspect)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
