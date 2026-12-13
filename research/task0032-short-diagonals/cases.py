"""Absolute XY endpoints. Strict staircase and genuine turn have identical motor words."""
import math
import struct

S=152.38
def f(x):
    return struct.unpack('f',struct.pack('f',x))[0]

def motor(x):
    return math.floor(.5+f(f(x)*f(S)))

def line(kind='line',count=500,feed=60,level=20,pressure=0,sign=0,phase=0,
         half=5.5,extrude=True,carry=0,offset=None):
    sx,sy=((1,1),(1,-1),(-1,1),(-1,-1))[sign]
    # Keep both coordinates within one binary32 binade. A phase shift
    # of 430 ULPs corresponds to ~half a motor step at this calibration.
    x0=85.+phase/131072.
    y0=x0+(430/131072. if offset is None else offset)
    points=[]
    for i in range(count+1):
        a,b=i*half,i*half
        if kind=='turn':
            b=half*(i if i<=count//2 else count-i)
        if kind=='back':
            a=b=half*(i if i<=count//2 else count-i)
        if kind.startswith('arc'):
            r=float(kind[3:])
            angle=math.pi/4-count*.025/r
            a=r*S*(math.sin(angle+i*.05/r)-math.sin(angle))
            b=r*S*(math.cos(angle)-math.cos(angle+i*.05/r))
        x,y=f(x0+sx*a/S),f(y0+sy*b/S)
        if kind=='zig':
            x,y=motor(x)/S,motor(y)/S
        if kind=='decimal':
            x,y=round(x,3),round(y,3)
        if not i:
            start=[count,carry,level,x,y,0,0,50,0]
        else:
            points.extend((x,y,i*.002 if extrude else 0,feed*60))
    return ' '.join(map(str,start+points)),pressure

def request(index,row,mode):
    text,pressure=row
    toks=text.split(' ',6)
    return ' '.join(map(str,[index,*toks[:6],mode,pressure,toks[6]]))+'\n'


def short(n,level,zig=False):
    """Three decimals, identical physical endpoints, no epsilon or fitted doubles."""
    assert 1<=n<=5
    points=[]
    for i in range(n+1):
        skew=3*(i%2) if zig else 0
        x=(10001+i*36-skew)/1000
        y=(10003+i*36+skew)/1000
        assert (motor(x),motor(y))==(1524+11*(i//2)+5*(i%2),1524+11*(i//2)+6*(i%2))
        if i:
            points.extend([x,y,.002*i,3600])
    return ' '.join(map(str,[n,0,level,10.001,10.003,0,0,50,0,*points])),0
