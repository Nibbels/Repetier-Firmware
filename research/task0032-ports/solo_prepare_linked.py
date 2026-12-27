"""Linked tests. Feed explicitly set to 98 mm/s. No interrupts or real hardware."""
import sys,io,zipfile,math,struct,itertools
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
if not __debug__ or len(sys.argv)!=4:
    raise SystemExit('Supply clean-source-at-1b16d032, reference and pgd build directories')
src=Path(sys.argv[1])
sys.path.insert(0,str(src/'tools/avr-motion-diagnostics'))
from linked_motion import Image,CPU
B='RF2000-X44'
def load(root):
    root=Path(root)
    with io.BytesIO() as data:
        with zipfile.ZipFile(data,'w') as archive:
            for fn in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
                archive.write(root/B/fn,B+'/'+fn)
        img=Image(data,B)
    img.dst=img.find('Printer::prepareDestinationSteps(')
    img.geometry=img.find('PrintLine::setSegmentGeometry(')
    img.prepare=img.find('MotionPlanner::prepareCheckedMove(')
    print(root,hex(img.dst),hex(img.geometry),hex(img.prepare))
    return img
def raw(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def fl(v):return struct.unpack('<f',struct.pack('<I',v))[0]
def f(v):return fl(raw(v))
def init(img):
    c=CPU(img)
    c.sreg=128
    return c
def done(c):
    assert c.r[1]==0 and c.sreg&128 and not c.edges
    return c.cy,0x21ff-c.minsp,c.maxirq
T=0x1c00
W=0x1d00
R=0x1e00
M=0x1f00
PER=(f(152.38),f(152.38),1280,280)
SCALE=[f(1/s) for s in PER]
STOP=tuple(int(a*b) for a,b in zip(PER,(230,245,200)))
def destination(img,a,x,scale=None,stop=None,jog=0,wobble=0,ref=False,rem=0,per=None):
    c=init(img)
    c.symput('Printer::axisMMPerSteps_',raw(SCALE[a] if scale is None else scale),4,4*a)
    c.symput('Printer::axisStepsPerMM_',raw(PER[a] if per is None else per),4,4*a)
    c.symput('Printer::maxSoftEndstopSteps_' if a<2 else 'Printer::zMotion',STOP[a] if stop is None else stop,4,4*a if a<2 else 32)
    c.symput('Printer::xyMotion' if a<2 else 'Printer::zMotion',jog,4,20+8*a if a<2 else 24)
    c.put(T+4*a,raw(x),4)
    c.put(T+16+4*a,raw(rem),4)
    c.put(T+44+a,int(ref))
    if a<2:c.put(W+7+4*a,raw(wobble),4)
    c.r[24]=a;c.setpair(22,T);c.setpair(20,W);c.setpair(18,R)
    c.run(img.dst)
    return (c.r[24],c.get(R,4,True),bytes(c.mem[T:T+48]),bytes(c.mem[W:W+16])),done(c)
def geometry(img,deltas,distances,upper):
    c=init(img)
    c.put(M+3,15|sum((16<<a) for a,n in enumerate(deltas) if n))
    for a,n in enumerate(deltas):
        c.put(M+4+4*a,n,4)
        c.put(T+4*a,raw(distances[a]),4)
    c.setpair(24,M);c.setpair(22,T);c.r[20]=int(upper)
    c.run(img.geometry)
    return bytes(c.mem[M:M+65]),done(c)
def prepare(img,mv,distances,requested,q,feed=98):
    c=init(img)
    c.mem[M:M+65]=mv
    for a,d in enumerate(distances):
        c.put(T+4*a,raw(d),4)
        c.symput('Printer::maxFeedrate_',raw((150,150,9,25)[a]),4,4*a)
        c.symput('Printer::maxPrintAccelerationStepsPerSquareSecond_', (228570,228570,128000,1680000)[a],4,4*a)
    for symbol,value in (('Printer::maxXYJerk_',10),('Printer::maxZJerk_',1),('Extruder::motionJerk_',12)):
        c.symput(symbol,raw(value),4)
    c.symput('Extruder::current',img.addr('extruder'),2)
    c.symput('extruder',raw(20),4,25)
    c.symput('(anonymous namespace)::supply',5405,2,4)
    c.symput('(anonymous namespace)::supply',5,1,9)
    c.put(R,raw(requested),4)
    c.setpair(24,M);c.setpair(22,T);c.r[18:22]=struct.pack('<f',feed)
    c.r[16]=q;c.r[14]=1;c.setpair(12,0);c.setpair(10,R);c.setpair(8,W)
    c.run(img.prepare)
    return (c.r[24],bytes(c.mem[M:M+65])),done(c)
@lru_cache(None)
def extrusion(i):
    remainder=0.
    for j in range(1,i+1):
        requested=f(f(f(j/80)-f((j-1)/80))*PER[3])
        e=math.floor(requested+.5)
        remainder=f(f(requested-e)+remainder)
        if remainder>=.5:
            e+=1;remainder=f(remainder-1)
        elif remainder<-.5:
            e-=1;remainder=f(remainder+1)
        assert -.5<=remainder<.5
    return requested,e
def row(img,i,q=3,feed=98):
    xyz=[destination(img,a,x) for a,x in enumerate((i/5,0,.2))]
    assert all(r[0][0] for r in xyz)
    steps=xyz[0][0][1]-destination(img,0,(i-1)/5)[0][1]
    requested,e=extrusion(i)
    delta=(steps,0,0,e)
    dist=[f(v*s) for v,s in zip(delta,SCALE)]
    g,tg=geometry(img,delta,dist,q>=10)
    (ok,out),tp=prepare(img,g,dist,requested,q,feed)
    assert ok
    timing=[x[1] for x in xyz]+[tg,tp]
    return (g,out),timing,(delta,requested,struct.unpack_from('<HHHH',out,52))
if __name__=='__main__':
    pins=('20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d',
          '7a9d02696a55f50abfe040d712b0446b4497cd450dc7d81c16e3a25cc7baccfd')
    for root,digest in zip(sys.argv[2:],pins,strict=True):
        assert sha256((Path(root)/B/'build/Repetier.ino.hex').read_bytes()).hexdigest()==digest
    old,new=(load(s) for s in sys.argv[2:4])
    for n in (238,239):
        for img in old,new:
            data,timing,res=row(img,n-14)
            print(n,res,timing,'sum',sum(v[0] for v in timing))
            assert res[0]==({238:(31,0,0,4),239:(30,0,0,4)})[n]
            assert res[2]==({238:(2533,0,0,147),239:(2455,0,0,152)})[n]
            expected=((11918,8663) if n==238 else (11944,8688))
            assert sum(v[0] for v in timing)==expected[int(img is new)]
            if img is old:prev=data
            else:assert prev==data
    # Boundary controls for the lower bound. Keep all draft and correction
    # bytes, returned validity and integer outputs under comparison.
    count=0
    controls=[]
    for a in range(3):
        for v in (0,-0.,.2,45,77,230,301,-10,1e30,math.inf,-math.inf,math.nan):
            for args in ({},{'jog':1},{'jog':-7},{'ref':True},{'wobble':.2},{'wobble':-0.},{'rem':math.nan},{'per':0},{'per':math.inf}):
                controls.append((a,v,args))
        for stop in (16383,16384,16385,2**31-1,-1):
            for m in (0,0x7fffff,0x800000,0x3bd70a95,0x6f7fffff,0x6f800000,0x7f7fffff,0x7f800000):
                for v in [0,.2]+([fl(m+14*2**23 + d) for d in (-1,0,1)] if 0x800000<=m<0x6f800000 else []):
                    controls.append((a,v,dict(scale=fl(m),stop=stop)))
    for a,v,args in controls:
        x,t=destination(old,a,v,**args)
        y,u=destination(new,a,v,**args)
        assert x==y,(a,v,args,x,y)
        count+=1
    print(count,'destination controls passed',flush=True)
    count=0
    for bitpattern in (0,0x1fffffff,0x20000000,0x20000001,0x5f7ffffe,0x5f7fffff,0x5f800000,0x7f800000,0x7fc00000):
        for a,b,up in itertools.product((0,1,2),(0,1),(False,True)):
            delta=[0,0,0,3]
            delta[a]=31
            if b:delta[1 if a==0 else 0]=19
            d=[0.1 if n else 0 for n in delta]
            d[a]=fl(bitpattern)
            x,t=geometry(old,delta,d,up);y,u=geometry(new,delta,d,up)
            assert x==y,(hex(bitpattern),a,b,up,x,y)
            count+=1
    print(count,'geometry controls passed',flush=True)
    count=0
    for i,depth,feed in itertools.product((224,225),range(40),(.2,12.,13.,14.,98.,1000.)):
        x=row(old,i,depth,feed);y=row(new,i,depth,feed)
        assert x[0]==y[0],(i,depth,feed,x,y)
        count+=1
    print(count,'prepared slot controls passed')
