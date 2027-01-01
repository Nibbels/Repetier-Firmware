"""X44. Prove what is needed to reopen both sides of the physical E capacity fence."""
from itertools import product
import sys
from . import planned as plan
from .density import UNIT, AUTO, FIRST
from .deposition import load
from .balance import ECMP
from .images import hand


def limits():
    # q starts in [-32767,16384]. Denial preserves h; only a pulse changes q.
    counts = [0]*3
    for h in range(16384):
        for deg in (0,1,2):
            for d,cap in ((1,16384),(-1,32767)):
                q=d*(cap-deg)
                p=q+h
                assert -32767<=p<=32767
                assert -32767<=q<=16384 and d*p>1
                assert (d*q<=cap-2)==(deg==2)
                assert q-d*(2-deg)==d*(cap-2)
                counts[2-deg]+=1
    assert counts==[32768]*3
    assert FIRST+6922==26507
    return counts


def frozen(c,line):
    return (c.state(),bytes(c.mem[line:line+65]),bytes(c.mem[0x678:0x698]),
            c.symget('StepExecutor::queuedRate',2),c.get(ECMP+4,4),
            c.symget('Printer::xyMotion',4),c.symget('Printer::xyMotion',4,8))


def trial(img,adv,d,h,need):
    c=plan.start(img,(50,50,5),0,0,1,-d)
    if not adv:
        c.symput('extruder',0,4,25)
        c.put(hand.E+15,0)
    line=plan.command(c,20,'X',50+20/152.38,d*20/280,300)
    assert c.get(line+4,4)==c.get(line+16,4)==c.get(line+60,4)==20
    plan.activate(c,False)
    cap=(16384 if d>0 else 32767) if adv else 2
    q=d*(cap-2+need)
    c.put(hand.E,q+h,2)
    c.put(hand.E+2,h,2)
    c.put(0x6e,7)
    c.put(ECMP,AUTO,4)
    c.put(ECMP+4,UNIT-1,4)
    def denied():
        before=frozen(c,line)
        c.edges.clear()
        c.vector(17)
        assert not c.edges and frozen(c,line)==before
        assert c.get(0x88,2)==512
    denied()
    c.vector(21)
    assert not c.edges and c.state()[4]==d and c.state()[0]==q+h
    assert (c.get(0x47)-c.get(0x46))%256==41
    for i in range(need):
        denied()
        c.vector(21)
        assert [(a,v) for a,v,t in c.edges]==[('E0',1),('E0',0)]
        assert c.state()[0]==q+h-d*(i+1)
    c.edges.clear()
    c.vector(17)
    assert c.get(line+60,4)==19
    assert [(a,v) for a,v,t in c.edges]==[('X',1),('X',0)]
    p,lead=c.state()[:2]
    assert p-lead==q-need*d+d+int(d>0)
    assert c.get(ECMP+4,4)==(AUTO-1 if d>0 else UNIT-1)
    assert adv or not lead
    return p-lead


def join(img):
    from .contour import compare
    c=plan.start(img,(50,50,5),0,0,0,1)
    c.symput('extruder',0,4,25)
    c.put(hand.E+15,0)
    paths=[plan.command(c,20+i,'X',50+n/152.38,n/280,5880) for i,n in enumerate((20,40))]
    a,b=paths
    assert c.get(a+56,2)==c.get(b+54,2)>0
    assert all(c.get(x+4,4)==c.get(x+16,4)==20 for x in paths)
    plan.activate(c,True)
    c.put(ECMP,AUTO,4)
    for j in range(19):
        plan.perform(c)
        assert compare(c)==1
    assert plan.perform(c)==1000 and c.state()[:2]==(2,0)
    assert c.get(ECMP+4,4)==12
    for debt in (2,1):
        before=frozen(c,a)
        assert c.get(plan.ACTIVE,2)==a and c.get(plan.COUNT)==2 and not c.get(a+60,4)
        assert c.state()[0]==debt and plan.perform(c)==1280 and not c.edges
        assert frozen(c,a)==before
        c.vector(21)
        assert [(axis,v) for axis,v,t in c.edges]==[('E0',1),('E0',0)]
    plan.perform(c)
    assert c.get(plan.COUNT)==1 and c.get(plan.ACTIVE,2)==b
    assert not c.edges and c.state()[:2]==(0,0) and c.get(b+60,4)==20
    return c.get(b+54,2)


def check(img,source):
    seed=plan.seed(img,source)
    assert seed.addr('StepExecutor::stepErrors')==0x678 and seed.sizes['StepExecutor::stepErrors']==32
    return join(seed),[trial(seed,a,d,h,n) for a,d,h,n in product((False,True),(-1,1),(0,16383),(1,2))
            if a or not h]


if __name__=='__main__':
    source,a,b=sys.argv[1:]
    print(limits())
    result=check(load(a,3002),source)
    print(result,flush=True)
    assert check(load(b,1438),source)==result
