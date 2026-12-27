"""Small input changes at the same endpoint, through the real host planner."""
from pathlib import Path
import sys
from solo_rise_host import command
from solo_space_host import build, exchange, run, validate


def shifted(pairs):
    assert 0<=pairs<=3
    words=command(73000).split()
    for i in (1200,1202,1204)[:pairs]:
        words[10+5*(i-1)]=str((4*i-1)/152.38)
    return ' '.join(words)+'\n'


def start_e():
    words=command(73000,extrude=True).split()
    for i in range(1,5001):
        words[12+5*(i-1)]=str(max(0,i-1199)*4/152.38/16)
    return ' '.join(words)+'\n'


def check(binary,expected):
    for k,(ticks,age,vmax,back,expired) in enumerate(expected):
        job=shifted(k) if k<4 else start_e()
        rows,total=run(binary,job)
        validate(rows,job)
        lengths=[w[1] for _,w in rows]
        pairs=k if k<4 else 0
        assert lengths==[4]*1199+[3,5]*pairs+[4]*(3801-2*pairs)
        assert total==(20000,1746 if k==4 else 0,back,9,14 if k==4 else 13,1699905,ticks)
        expiry=[(i,w[6]) for i,(_,w) in enumerate(rows,1) if w[5] and w[6]>1000]
        assert expiry==([(expired,1037)] if expired else [])
        assert rows[1208][1][2:4]==(vmax,39)
        last=1209
        slots,repeats,joins,full,blocked,offered,measured=exchange(rows,last)
        assert slots==repeats==full==(4+k)
        assert offered==128000 and measured==age
        print(k,total,'end',last,'paired',repeats,'blocked',blocked,'age',age,'limit at 1209',vmax)


REFERENCE=((6002833157,593,54,0,0),(5770833930,741,54,0,0),(5497016245,889,54,0,0),
           (1568458362,1037,14939,0,1209),(1669288494,148,14939,3,1208))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    with build(*(Path(x).resolve() for x in sys.argv[1:])) as binary:
        check(binary,REFERENCE)
