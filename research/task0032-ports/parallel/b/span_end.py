"""Continue the actual three-line X44 crossing past the Z move and M400."""
from collections import Counter
import struct
from . import planned as plan, revised_span
from .balance import ECMP
from .contour import NEXT, compare
from .contour_edges import settle, monitor


def finish(c, motor, rest):
    assert struct.unpack_from('<4i',c.mem,c.img.addr('Printer::layers'))==NEXT
    assert c.get(plan.COUNT)==2 and not c.get(plan.ACTIVE,2)
    assert c.state()[:2]==(0,0) and c.get(ECMP+4,4)==rest
    edges=monitor(c)

    def update():
        c.edges.clear()
        c.execute(c.img.find('recalculateZCompensation('))
        assert not c.edges and c.get(ECMP,8)==rest<<32
        assert c.symget('Printer::zMotion',8,12)==0

    update()
    for i,(axis,n) in enumerate((('Z',320),('X',3048))):
        assert not c.get(plan.ACTIVE,2)
        c.edges.clear()
        c.vector(17)
        assert not c.edges and c.get(plan.ACTIVE,2)
        for j in range(1,n+1):
            for _ in range(8):
                c.edges.clear()
                c.vector(17)
                if c.edges:
                    break
            assert [(u,v) for u,v,_ in c.edges]==[(axis,1),(axis,0)], (axis,j,c.edges,c.get(plan.COUNT),c.get(plan.ACTIVE,2),c.state())
            compare(c)
            p,h=c.state()[:2]
            expected=(j*280+n-1)//n if i else 0
            assert edges['E0',1]-edges['E0',-1]+p-h==expected
            assert c.get(ECMP,8)==rest<<32
            if j%160==0:
                update()
        assert c.get(plan.COUNT)==1-i
        update()

    assert struct.unpack_from('<4i',c.mem,c.img.addr('Printer::xyMotion'))==(16000,6095)*2
    assert struct.unpack_from('<2i',c.mem,c.img.addr('Printer::zMotion'))==(3200,3200)
    settle(c)
    assert edges==Counter({('Z',1):320,('X',1):3048,('E0',1):280})
    assert c.state()[:2]==(0,0) and c.get(ECMP,8)==rest<<32
    return motor+edges['E0',1]


def check(img,source):
    seed=plan.seed(img,source)
    rows=[revised_span.run(seed,early,finish=finish) for early in (True,False)]
    assert [r['end'] for r in rows]==[560,573]
    return rows


if __name__=='__main__':
    import sys
    from .deposition import load
    source,a,b=sys.argv[1:]
    result=check(load(a,3002),source)
    print(result,flush=True)
    assert check(load(b,1438),source)==result
