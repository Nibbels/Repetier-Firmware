"""X44 #2995, signed E tracking delays. Arguments: CHECKOUT CI2995_ZIP."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import edge_floor
import solo_e_inputs as inputs

density, book = inputs.density, inputs.book
UNIT = book.UNIT
WRITES = (0x2d450,0x2d4f0)


def split(g,start,ins,choices):
    # Observe the low-byte store of the base or the additional ECMP step.
    # Charge no interrupt entry, nested work, waiting time or final RETI.
    def cost(u,v,_):
        return edge_floor.clocks(ins,u[0],v[0])
    view = nx.subgraph_view(g,filter_edge=lambda u,v: choices.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    marks = [u for u in h if u[0] in WRITES]
    assert sorted(u[0] for u in marks)==list(WRITES) and all(not u[-1] for u in marks)
    assert all(ins[p][:2]==(4,'sts') for p in WRITES)
    rises = [u for u in h if u[0]==0x2d65e]
    ends = [u for u in h if ins[u[0]][1]=='reti']
    head = nx.single_source_dijkstra_path_length(h,start,weight=cost)
    tail = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),ends,
                                                 weight=lambda a,b,d:cost(b,a,d))
    assert len(rises)==3 and not set(rises).intersection(marks)
    full = min(head[r]+tail[r] for r in rises)
    def suffix(u):
        # The booking precedes the X rise in the same invocation.
        middle = nx.single_source_dijkstra_path_length(h,u,weight=cost)
        return min(middle[r]+tail[r] for r in rises if r in middle)
    return full,sorted((u[0],head[u],suffix(u)) for u in marks)


def slot_costs(root,archive):
    assert sha256(Path(edge_floor.__file__).read_bytes()).hexdigest()==(
        '84ff31260477fa4d7951bf80dd65b72523a6e7adb8960dc76fbe83266e01e828')
    original = density.minimum
    rows = []
    def checked(*args):
        value = original(*args)
        rows.append(split(*args))
        return value
    with patch.object(density,'minimum',checked):
        density.run(root,archive)
    assert rows==[(986,[(0x2d450,437,595),(0x2d4f0,506,606)]),
                  (1040,[(0x2d450,437,649),(0x2d4f0,506,660)])]
    print('AGE_SLOT',rows)
    (last,ends),(middle,inside) = rows
    return min(a for p,a,b in ends)+min(b for p,a,b in inside),last,middle


def cutoff(root):
    # Every active line must have n >= spacing * ceil(requested E).
    # At smaller DigitFlow amounts the ceiling cannot increase.
    jobs = list(inputs.inputs())
    raw = inputs.probe(root,jobs)
    for name,_,_,lines in jobs:
        widths = []
        for m in range(33,301):
            rows = [tuple(map(int,next(raw).split())) for _ in lines]
            assert all(n==line[0] and 0<=e<=upper<n and upper>0
                       for (n,upper,e,*_),line in zip(rows,lines,strict=True))
            widths.append(min(n//upper for n,upper,*_ in rows))
        assert all(a>=b for a,b in zip(widths,widths[1:]))
        maxima = [max((m for m,w in enumerate(widths,33) if w>=s),default=0)
                  for s in (7,13)]
        print('AGE_FLOW',name,maxima)
        assert maxima=={'short':[114,57],'mixed':[114,0],'long':[194,104]}[name]
        assert max(int(next(raw)) for _ in range(476))<=31250
    assert next(raw,None) is None


def service(spacing,divisor,gap,B,F):
    # Every k consecutive transactions contribute at most
    # 1+extra + (k-1)*gap/B oriented units, including the ECMP carry.
    extra = int(divisor>0)
    ratio = UNIT//divisor if extra else 0
    assert ratio<=UNIT and (not extra or divisor*ratio<=UNIT)
    if extra:
        assert gap*divisor >= B*(divisor+1)
    else:
        assert gap>=B
    U = 2+extra+F//B
    # Integer cross-check: worst ECMP remainder, latest first pulse,
    # and releases coincident with an as yet uncredited pulse.
    def ceiling(a,b):
        return -(-a//b)
    delay = F+extra*B
    peak = lag = 0
    for k in range(1,100001):
        elapsed = (k-1)*gap
        a = k+ceiling(k*ratio,UNIT)
        assert a*B <= (1+extra)*B+elapsed
        assert not extra or a<=k+1+(k-1)//divisor
        peak = max(peak,1+a-max(0,ceiling(elapsed-F,B)))
        lag = max(lag,F+(a-1)*B-elapsed)
    assert peak<=U and lag==delay
    assert (1+extra)*B > B+delay-1-F
    if divisor==11:
        # A 12-booking window needs all 11 inter-booking gaps for
        # this simple envelope, even without preceding negative steps.
        assert ceiling(12*ratio,UNIT)==2
        assert 12*B==11*gap and 12*B>11*(gap-1)
    print('AGE_SERVICE',spacing,gap,ratio,U,delay,'full L=34',delay+34*B)


def run(root,archive):
    inputs.pacing.verify(root,archive)
    cuts,last,middle = slot_costs(root,archive)
    with ZipFile(archive) as z:
        _,t = book.timing(z)
    B,F = t['block'],t['first']
    assert (B,F)==(6666,19585)
    assert book.AUTO<=UNIT//11
    for n in (7,13):
        gap = cuts+last+(n-2)*middle
        assert gap=={7:7272,13:13512}[n]
        for divisor in ((0,11) if n==7 else (1,)):
            service(n,divisor,gap,B,F)
    cutoff(root)
    print('AGE_DONE',book.ELF,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
