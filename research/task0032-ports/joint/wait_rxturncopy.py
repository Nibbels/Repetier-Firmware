"""X44 #2995. Conditional N107 split in the 48-byte foreground copy after X3202."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxmorespan as prev, wait_rxturngrid as grid, wait_rxbraketx as tx

s,v,rx = prev.s,prev.v,prev.rx
PIN = 'df332c223fb8521a5e2b7b0625996b6897c2fb2aabe0c631b4918296eced4f21'
TEXT = 'a69f29cb84c19eaafae2ffcfef81fc9288afd8e14cf1d705b13ce4eb76c8079a'
MEMORY = 'a46c63a3882be35b23d4546a9c3d1e01d83f006c1ec8c6356199876b150aa67f'
PC,Y = 0x34560,0x21a4
LOOP = bytes.fromhex('80e3 eeec f6e0 de01 1196 0190 0d92 8a95 e1f7')
FIRST,AT = 10053470,10060164
COUNT = 11


def copy(code,y,delay):
    """LDI x3, MOVW, ADIW. LD Z+, ST X+, DEC, BRNE for r24=48."""
    if code!=LOOP or y!=Y or type(delay) is not int or delay<=0:
        raise ValueError('Different copy or flag')
    if not 0x6ce+48<=y<y+48<0x2200:
        raise ValueError('Expected disjoint SRAM ranges')
    t = 0
    bounds = []
    for cost in [1,1,1,1,2]+[2,2,1,2]*47+[2,2,1,1]:
        t+=cost
        bounds.append(t)
    if delay>=t:
        raise ValueError('Overflow not strictly inside copy')
    return dict(duration=t,opening=next(q for q in bounds if q>delay),delay=delay)


def point(first,at,nxt,calendar,code,y):
    b,o=calendar
    count,step,end,t,due=nxt
    if (first,at,count,step,end,t,due)!=(FIRST,AT,COUNT,3202,6692,7080,7740):
        raise ValueError('Different interior Timer1 exit')
    if not b or not o or b[0]!=(29344,first+7036,495) or o[0]!=(7965,first+6972,80):
        raise ValueError('Different competing pair')
    stamp=copy(code,y,o[0][1]-at)
    entered=at+stamp['opening']
    byte=first+count*v.FRAME
    done=entered+o[0][2]
    if not (first+end<at<o[0][1]<=entered<min(b[0][1],byte,first+t,first+due)
            and done-byte<=s.TX and o[0][2]<=s.TX):
        raise ValueError('Overflow may be newly selected during RX')
    return dict(packet=107,count=count,step=step,at=at,pc=PC,y=y,memory=MEMORY,
                nextT=first+t,nextB=b[0][1],nextO=o[0][1],nextA=first+due,
                copy=stamp,selectedBy=entered,doneBy=done,byte=byte)


def saved(raw):
    if len(raw)!=8736 or sha256(raw).hexdigest()!=MEMORY or raw[0xc1]!=0x98:
        raise ValueError('Different interior memory or UART')
    return int.from_bytes(raw[-4:-2],'little')


def run(archive,traces,cal,snapshot):
    if not __debug__:
        raise ValueError('Assertions required')
    clock=s.load('TURNGRID',cal.read_bytes(),PIN)
    assert clock['first'][0]==FIRST and clock['windows'][0]==[495,29344,575]
    image=tx.fault.builds.inspect(archive)
    code=image.flash[:image.text_size]
    if sha256(code).hexdigest()!=TEXT:
        raise ValueError('Expected X44 #2995 .text')
    calendar=grid.calendar(AT,FIRST+21*v.FRAME+rx.p.TAIL)
    p=point(FIRST,AT,(COUNT,3202,6692,7080,7740),calendar,code[PC:PC+len(LOOP)],saved(snapshot.read_bytes()))
    checks=[]
    for ms,(pin,_) in v.host.actual.PINS.items():
        data=v.host.actual.load(traces/f'pause-{ms}.json',pin)
        stamp=prev.empty.separate(data,p)
        start,selected,ret=(q-v.C for q in data['rows']['23'][7965-1])
        assert start==p['nextO']<=selected<=p['selectedBy'] and ret<=p['doneBy']
        assert all(q[-1]<v.C+AT or q[1]>v.C+selected for q in data['rows']['26'])
        checks.append([*stamp,start,selected,ret])
    assert checks==[[FIRST+6482,AT,p['byte'],FIRST+6972,FIRST+6973,FIRST+7053]]*4
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                point=p,checked=checks[0],grid=PIN)


if __name__=='__main__':
    print('WAIT_RXTURNCOPY',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
