"""X44 planar layers. Required time for the ECMP publication after leaving H."""
from math import isqrt
import struct
import sys
from . import planned as plan
from .deposition import load


def ceiling(x,d):
    return (x+d-1)//d


def window(n):
    v=[min(6400,isqrt(min(i,n-i)*256000)) for i in range(n+1)]
    periods=[ceiling(32000000,a+b)-4 for a,b in zip(v,v[1:])]
    # Count only complete intervals from the second Z anchor to the last Z.
    a=(n-2)*(2500-4)
    b=sum(periods[2:])
    assert a<=b
    return n,a,b,a-63*4096,b-63*4096


def check(img,source):
    seed=plan.seed(img,source)
    rows=[]
    for n in (153,154,320):
        c=plan.start(seed,(65.,40.,2.25),0,0,0,1)
        a=plan.command(c,100,'X',85,1,150)
        b=plan.command(c,101,'Z',2.25+n/1280,1,300)
        profile=lambda addr: struct.unpack_from('<I4HI',c.mem,addr+48)
        assert profile(b)==(128000,6400,0,0,0,n)
        d=plan.command(c,102,'X',105,2,150)
        assert profile(b)==(128000,6400,0,0,0,n)
        for k,N in [(a,3047),(d,3048)]:
            assert profile(k)==(228570,380,0,0,120,N)
            assert c.get(k+4,4)==N and c.get(k+16,4)==280
            bookings=[j*N//280 for j in range(280)]
            assert bookings==[j for j in range(N) if ceiling((j+1)*280,N)>ceiling(j*280,N)]
            p=16000000//380-4
            assert [bookings[j]*p for j in (1,19,20)]==[421010,8672806,9135917]
        rows.append(window(n))
    return rows


if __name__=='__main__':
    source,a,b=sys.argv[1:]
    result=check(load(a,3002),source)
    print(result,flush=True)
    assert check(load(b,1438),source)==result
