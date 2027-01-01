"""X44. Signed port edges versus each corner with M221 and queue starvation."""
from collections import Counter
import json
import struct
import sys

from . import planned as plan
from .balance import prepared, ECMP
from .contour import compare
from .drain import AGAIN, EXIT, M400, PUMP, resume
from .images import hand, load

LAYERS = 8
FLOW = (75,125,50,100)
START = (72,48,3)
# X44: X PF1 inverted, Y PF7, Z PL1, E0 PA6.
DIR = {'X':(0x31,2,True), 'Y':(0x31,128,False),
       'Z':(0x10b,2,False), 'E0':(0x22,64,False)}


def monitor(c):
    edges = Counter()
    write = c.write

    def capture(addr,value):
        n = len(c.edges)
        write(addr,value)
        if len(c.edges)>n:
            assert len(c.edges)==n+1
            axis,high,_ = c.edges[n]
            if high:
                port,mask,inverted = DIR[axis]
                sign = 1 if bool(c.get(port)&mask)!=inverted else -1
                edges[axis,sign] += 1
    c.write = capture
    return edges


def multiplier(c, number, pct):
    import planner_foreground as planner
    struct.pack_into('<HHHH22xi11x',c.mem,plan.PTR,0x483,0,number,221,pct)
    c.edges.clear()
    c.setpair(24,plan.PTR)
    c.execute(c.img.symbols['Commands::executeGCode(GCode*)'])
    assert planner.fget(c,'Printer::menuExtrusionFactor')==pct/100
    report = ('FlowMultiply:%d\r\n'%pct).encode()
    assert bytes.fromhex(planner.tx_state(c)['payloadHex'])==report
    for b in report:
        assert c.mem[0xc1]&32
        c.vector(26)
        assert c.mem[0xc6]==b
    c.vector(26)
    assert not c.mem[0xc1]&32 and not planner.tx_state(c)['payloadHex'] and not c.edges


def settle(c):
    c.execute(M400, stop=(PUMP, EXIT))
    if c.pc==PUMP:
        assert abs(c.state()[0])==1 and c.state()[-2:]==(1,7)
        compare(c)
        resume(c,PUMP,AGAIN)
        resume(c,AGAIN,EXIT)
    assert c.pc==EXIT and c.popreturn()==hand.RETURN and c.sp==0x21ff
    assert c.state()[:2]==(0,0) and not c.get(plan.COUNT)
    for remaining in reversed(range(70)):
        c.edges.clear()
        c.vector(17)
        assert not c.edges and c.state()[:3]==(0,0,remaining)


def expected():
    # Coordinates in units of 1/128 mm. Material in units of 1/64 step.
    x,y,z = [mm*128 for mm in START]
    amount = 0
    out = []
    for layer in range(LAYERS):
        w,h = 8+4*(layer%2), 4+4*((layer//2)%2)
        for side,(axis,delta) in enumerate([(2,1),(0,w),(1,h),(0,-w),(1,-h)]):
            pos = [x,y,z]
            pos[axis] += delta
            x,y,z = pos
            nominal = tuple((v*7619+3200)//6400 for v in (x,y))+(10*z,)
            pct = FLOW[side-1] if side else 0
            amount += 35*(pct//25)
            out.append((axis,pos[axis]/128,(layer*4+side)/128,pct,nominal,amount))
    return out


def run(seed, paused):
    c = plan.start(seed,START,0,0,0,1)
    ref = prepared(seed,1,3840)
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    for k in (mesh,'Printer::layers'):
        x,y = seed.addr(k),seed.sizes[k]
        c.mem[x:x+y] = ref.mem[x:x+y]
    c.symput('Printer::zMotion',1,offset=42)
    edge = monitor(c)
    lines = expected()
    rows = []
    slots = []
    issued = barriers = 0
    previous = (10971,7314,3840)
    for i,(axis,_,_,pct,target,amount) in enumerate(lines):
        if not c.get(plan.COUNT) or (not paused and i%5==0):
            limit = (i+3 if i==0 else i+5) if paused else i+10
            for j in range(issued,min(limit,len(lines))):
                a,mm,e,flow,_,want = lines[j]
                if flow:
                    multiplier(c,100+2*j,flow)
                slot = plan.command(c,101+2*j,'XYZ'[a],mm,e,1200 if flow else 300)
                steps = (want+32)//64
                prev = (lines[j-1][-1]+32)//64 if j else 0
                assert c.get(slot+16,4)==steps-prev
                assert struct.unpack_from('<f',c.mem,c.img.addr('Printer::extrusionPlanner')+8)[0]==want/64-steps
                slots.append(slot)
                issued += 1
        assert c.get(plan.COUNT)>=issued-i
        before = edge.copy()
        for _ in range(100):
            c.edges.clear()
            c.vector(17)
            if c.edges:
                assert [(a,v) for a,v,_ in c.edges]==[('XYZ'[axis],1),('XYZ'[axis],0)]
            compare(c)
            if c.get(plan.COUNT)==issued-i-1:
                break
        else:
            raise AssertionError(('stalled',i,issued,c.state()))
        diff = target[axis]-previous[axis]
        for k,name in enumerate('XYZ'):
            for sign in (-1,1):
                assert edge[name,sign]-before[name,sign]==(max(sign*diff,0) if axis==k else 0)
        xy = struct.unpack_from('<4i',c.mem,c.img.addr('Printer::xyMotion'))
        z = struct.unpack_from('<2i',c.mem,c.img.addr('Printer::zMotion'))
        assert xy==target[:2]*2 and z==target[2:]*2
        previous = target
        c.execute(0x7442)
        assert c.get(ECMP,8)==0 and c.symget('Printer::zMotion',4,16)==0
        base = (amount+32)//64
        net = edge['E0',1]-edge['E0',-1]
        p,h = c.state()[:2]
        assert net+p-h==base and abs(base*64-amount)<=32
        if pct:
            rows.append((target,base,net,p,h))
        if not c.get(plan.COUNT):
            assert paused or i==len(lines)-1
            settle(c)
            barriers += 1
            assert edge['E0',1]-edge['E0',-1]==base
    assert issued==40 and any(a>b for a,b in zip(slots,slots[1:])) and barriers==(9 if paused else 1)
    return rows,dict(positive=[edge[a,1] for a in DIR],negative=[edge[a,-1] for a in DIR],
                     barriers=barriers,first=rows[:4],last=rows[-1],
                     maxLead=max(r[-1] for r in rows),pending=sorted(set(r[-2] for r in rows)))


def check(img,source):
    seed = plan.seed(img,source)
    a,full = run(seed,False)
    b,interrupted = run(seed,True)
    assert len(a)==len(b)==32 and [r[:2] for r in a]==[r[:2] for r in b]
    changes = [abs(r[2]-s[2]) for r,s in zip(a,b)]
    return dict(full=full,interrupted=interrupted,changed=sum(bool(i) for i in changes),
                maxDifference=max(changes))


if __name__=='__main__':
    source,a,n = sys.argv[1:]
    result = check(load(a,3000),source)
    assert check(load(n,1436),source)==result
    print(json.dumps(result,sort_keys=True))
