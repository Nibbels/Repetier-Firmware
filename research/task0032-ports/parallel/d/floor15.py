"""X44 #3002/#1438. Short Timer0 gaps with one possible ADC-heavy A,B,A.

python3 -B -m parallel.d.floor15 SOURCE 3002.zip 1438.zip
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import networkx as nx
import solo_irq_preserve as raw
from parallel.d import b_once, timer_floor as f
from parallel.d.timer_floor import b,e

w = e.w
FIRST, LATER, AFTER = 1126,1200,977
PRIOR, WRAP = 8063,15263


def check_stores(code,listing,*,loc=lambda x:x,wait=0xa3e):
    """Check all four bytes of cooldownRemaining_ in both pinned images."""
    groups = {0xd980:24,0xd9e2:24,0xda6e:1,0xdaa4:20,0xdad8:1,
              0x1ec72:24,0x2edf0:20}
    groups = {loc(pc):reg for pc,reg in groups.items()}
    pattern = r'^\s*([0-9a-fA-F]+):[^\n]*?\bsts\s+(0x[0-9a-fA-F]+),'
    stores = {int(m[1],16) for m in re.finditer(pattern,listing,re.M)
              if wait<=int(m[2],16)<=wait+3}
    assert stores=={pc+4*i for pc in groups for i in range(4)}
    for pc,reg in groups.items():
        for i in range(4):
            value = reg if reg==1 else reg+i
            assert raw.word(code,pc+4*i)==0x9200+(value<<4)
            assert raw.word(code,pc+4*i+2)==wait+i
    # TIMSK0 &= ~OCIE0A precedes each full reset. The old-target
    # branch jumps over consumption. Positive waits <=254 use SUB/SBC
    # with a copy of the complete amount at all three subtraction sites.
    compare = 'db01ca014f3f51056105710520f0'
    sub = '481b590b6a0b7b0b'
    stop = '20916e002d7f20936e00'
    for pc,text in {0xd9d8:stop,0x1ec68:stop,0x2edac:'26b587b5821b823050f1',
                    0x2ee0a:'326030936e00',0xd962:'ac01bd018f3f9105a105b10520f0',
                    0xd978:'841b950ba60bb70b',0xda86:compare,0xda9c:sub,
                    0x2edd2:compare,0x2ede8:sub,0xda4a:'28e02a95f1f7',
                    0xda64:'411551056105710561f4',0xdae8:'86b5875d54cf'}.items():
        pc=loc(pc)
        assert code[pc:pc+len(text)//2].hex()==text


def minimums(code):
    """Lower costs only. Relax control flow except the step loop and chunk guards."""
    edges = {}
    _,sites,_,ends,_ = raw.audit(code,21,edges=edges)
    root = raw.VECTORS[21]
    end, = ends
    assert raw.direct(code,4*21)==root==0xd8cc and raw.word(code,end)==0x9518
    reads = sorted(p for p in sites if raw.word(code,p)&0xfe0f==0xb406)
    assert reads==[0xd990,0xda80,0xdae8]

    def low(p,q):
        word = raw.word(code,p)
        if word&0xfe0f in (0x920f,0x900f,0x9000,0x9200) or word>>12==12:
            return 2
        if word&0xd000==0x8000 or word&0xff00 in (0x9600,0x9700,0x9800,0x9a00):
            return 2
        if word&0xf800==0xf000 or word&0xfc00==0x1000 or word&0xfc08==0xfc00:
            return 1+int(q!=p+2)
        return 1

    graph = nx.DiGraph()
    for (p,stack),out in edges.items():
        assert not stack
        for q,child in out:
            assert not child
            graph.add_edge(p,q,weight=low(p,q))
    assert len(graph)==224
    # Include RETI, omit the vector admission time and the vector JMP.
    body = nx.shortest_path_length(graph,root,end,weight='weight')+5
    assert body==113
    assert set(graph.pred[0xda4c])=={0xda4a,0xda4e} and set(graph.pred[0xda4e])=={0xda4c}
    assert set(graph[0xda4e])=={0xda4c,0xda50}
    assert set(graph.pred[0xda80])=={0xda7e,0xdab6}
    choices = {0xda4e:0xda50,0xda6c:0xda86,0xda92:0xda9c,0xd96e:0xd978}
    for pc,taken in choices.items():
        assert taken in graph[pc]
        graph.remove_edges_from([(pc,q) for q in graph[pc] if q!=taken])
    graph[0xda4c][0xda4e]['weight'] += 7*(1+2)
    assert nx.is_directed_acyclic_graph(graph)
    dist = nx.single_source_dijkstra_path_length(graph,root,weight='weight')
    samples = [dist[pc] for pc in reads]
    assert samples==[101,175,119]
    return dict(samples=samples,body=body)


def archives(arduino,native):
    w.current.bind((arduino,native))
    with ZipFile(arduino) as a, ZipFile(native) as n:
        for name,pin in {
            'HAL.cpp':'854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5',
            'ExtrusionOutput.h':'ee2a36b444032f5aa1cc4af5dbad35a6d1ab37272508bcabc2e96cb26cda2cae',
            'PhysicalEClock.h':'f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1'
        }.items():
            data = a.read(w.ROOT+'sketch/'+name).split(b'\n',1)[1]
            assert sha256(data).hexdigest()==pin
        rows = []
        for z in (a,n):
            code = z.read(w.ROOT+'Repetier.ino.elf')[148:]
            check_stores(code,z.read(w.BOARD+'/disassembly.txt').decode())
            rows.append(minimums(code))
        assert rows[0]==rows[1]
        return rows[0]


def gaps(costs):
    wait,step,direction = costs['samples']
    # The first unpaid A can see a retained wait. Every reset disarms.
    # After an arm, charge its first selection even if the old target
    # was retained. No positive amount survives such a service enabled.
    for ticks in range(15,255):
        remaining = ticks-min(254,ticks)
        assert remaining==0
    flag = 16*64+1
    first = wait+flag
    later = min(step+flag,direction+41*64+1,costs['body']+first)
    after = flag-b.AFTER
    if first<FIRST or later<LATER or after<AFTER:
        raise ValueError('autonomous spacing not established')
    return first,later,after


def count(h,carry=w.A):
    return 2+(h+carry-FIRST)//LATER


def aba(proof,a,heavy,carry):
    """The unique rival B crosses the fresh gate. The target is pending at A2."""
    raw_fg,switched,fg,fragment,prefix,suffix = proof
    if max(fragment[3],prefix[5])>=2*AFTER:
        raise ValueError('old or fresh Timer1 segment not limited')
    j = e.hold.bounded_returns(raw_fg,0)
    assert j==2
    kf,ks = a+6,a+3+j  # b=m=1
    assert max(kf,ks,1+a+1+1+2+1)<=w.LIMIT
    start = 6+heavy+carry+w.wrap.PREFIX-w.GRID+a*b.SERVICE
    core = start+suffix[4]+b.GATE+prefix[5]
    regular = core+fg[kf]+b.FINAL
    new = core+switched[ks]+j*e.EARLY
    return dict(a=a,carry=carry,kF=kf,kSwitch=ks,regular=regular,switched=new,
                bound=max(regular,new))


def check_horizon(bound,shift,h):
    if bound+shift>=h:
        raise ValueError('internal horizon not closed')
    return h-shift-bound


def compute(proof,one,costs):
    # The 16-tick proof supplies prices and the arithmetic for cases with
    # the same free-A counts and no one-B gate. Recheck those counts here.
    base = f.compute(proof,one)['once']
    heavy,ordinary = base['prices']
    assert gaps(costs)==(FIRST,LATER,AFTER)
    if not ordinary+2<AFTER<=heavy+2:
        raise ValueError('unexpected one-B gate regime')
    fourth = f.direct(proof,FIRST,AFTER)
    assert (count(PRIOR),count(PRIOR+1),count(WRAP),count(WRAP+1))==(7,8,13,14)
    direct,prior,ack = (base[k] for k in ('direct','prior','ack'))
    assert (direct['a'],prior['a'],ack['a'])==(3,7,13)
    # The one rival must publish an ADC value for A,B,A. An older
    # carry and its own predecessor cannot publish in that same cluster.
    # Hence the older B itself was either direct or a no-pass prior.
    no_pass = prior['bound']
    selected = max(direct['bound'],no_pass)-w.wrap.PREFIX
    paid = w.GRID-selected
    assert paid==262
    special = aba(proof,7,heavy,max(b.LOWER,ordinary-paid))
    prior_max = max(no_pass,special['bound'])
    prior_slack = check_horizon(prior_max,w.GRID,PRIOR)

    # Independent first-missed-selection check. An older B in progress
    # excludes a simultaneous A carry. With no older B, allow eight A.
    h = b.DIRECT+w.GRID
    paid_min = w.GRID-(b.DIRECT-w.wrap.PREFIX)
    assert (paid_min,count(h,0),count(h))==(176,7,8)
    alt = [aba(proof,count(h,0),heavy,ordinary-paid_min),aba(proof,count(h),heavy,b.LOWER)]
    assert max(r['bound'] for r in alt)<b.DIRECT

    # Only one full gate can consume a single rival. With four B this
    # still permits only two complete gates. Reprice the remaining B
    # for the first mechanical switch after each possible m.
    raw_fg,switched,fg,_,_,_ = proof
    branches = []
    for row in ack['branches']:
        m = row['m']
        left = 4-max(0,2*m-1)
        j = e.hold.bounded_returns(raw_fg,left)
        ks = ack['a']+3+4-m+j
        assert max(ks,row['kT'],row['kF'])<=w.LIMIT
        core = row['regular']-fg[row['kF']]-b.FINAL
        branches.append(dict(m=m,left=left,j=j,kSwitch=ks,regular=row['regular'],
                             switched=core+switched[ks]+j*e.EARLY))
    assert [r['m'] for r in branches]==[0,1,2]
    ack_max = max(ack['active'],ack['staying'],
                  *(max(r['regular'],r['switched']) for r in branches))
    ack_slack = check_horizon(ack_max,0,WRAP)
    assert (direct['bound'],prior_max,ack_max)==(3946,3935,15063)
    return dict(prices=[heavy,ordinary],gap=FIRST,later=LATER,after=AFTER,fourth=fourth,
                direct=direct['bound'],prior=prior_max,hPrior=PRIOR,priorSlack=prior_slack,
                priorNoPass=no_pass,paid=paid,oneGate=special,alternative=alt,
                ack=ack_max,hAck=WRAP,ackSlack=ack_slack,branches=branches)


def run(source,arduino,native):
    costs = archives(arduino,native)
    proof,normal = e.linked(source,arduino,native)
    one = b_once.run(source,arduino,native)
    assert normal['sha']==one['sha']==w.current.CURRENT
    return dict(sha=normal['sha'],board=w.BOARD,conditional=True,releaseProof=False,
                curvesSha256=e.CURVES,compa=costs,limits=compute(proof,one,costs))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
