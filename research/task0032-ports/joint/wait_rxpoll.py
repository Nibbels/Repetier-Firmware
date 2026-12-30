"""X44 #2995. COMPB and warm ADC prefixes before a first late ASCII read."""
from bisect import bisect_right
from functools import partial
import json
from pathlib import Path
from struct import unpack_from
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeascii_host as host, wait_activequota as q

BASE,COUNT,BEFORE = 25463,23,6994
STEP,LIMIT,GRID,WRAP = 640,1279,4096,16384
FIRST,OLD = 3473,333
WARM,WRITE = 14*128,4032
ENDS = tuple(range(0,64*STEP,STEP))
SPAN = ENDS[-1]+LIMIT
T3 = 65536*256
# Plain, key scan, ADC publication, heater frame. No key or frame on B25472.
NORMAL = (322,508,553,433)
QUIET = (286,355,517,397)


def witness(flag,i):
    """First byte strictly after this flag. Do not spend the candidate read."""
    k = bisect_right(ENDS,flag)
    if k>=i:
        return None
    bound = ENDS[k]+LIMIT-flag
    assert 0<bound<=STEP+LIMIT<WRITE and GRID-bound>WARM
    return k,bound


def calendar(i,first=FIRST):
    """Possible services up to end[i]+1279. Times relative to byte zero."""
    if type(i) is not int or not 0<=i<len(ENDS) or type(first) is not int or not 64<first<GRID-OLD:
        raise ValueError('Expected byte 0..63, first B strictly after O and previous RETI before byte 0')
    through = ENDS[i]+LIMIT
    def rows(start,period,base):
        table = []
        for n,t in enumerate(range(start,through+1,period),base+1):
            if table:
                assert table[-1]['before'] is not None
            table.append(dict(n=n,flag=t,before=witness(t,i)))
        return table
    b = rows(first,GRID,BASE)
    o = rows(first-64,WRAP,BEFORE)
    for r in b:
        n = r['n']
        old = 2*(n-1)%256
        count = (COUNT+n-BASE-1)%32
        frame,key,pub = old==0,bool((old+2)&4),count==31
        assert n%125 not in (0,62) and frame+key+pub<=1
        cat = key+2*pub+3*frame
        r.update(old=old,count=count,frame=frame,key=key,pub=pub,
                 cycles=NORMAL[cat],quiet=QUIET[cat])
    for r in o:
        phase = ((r['n']-1)*3)%125
        assert phase<122
        r.update(fraction=phase,cycles=80)
    return dict(through=through,b=b,o=o)


def seed(d):
    """Only use B/O/publication history strictly before the first byte."""
    at,batch = d['sender'][1]
    assert at==114638895 and batch.encode()==host.before_reset()[0].batches[1]
    assert d['received'][4:68]==[[at+t,v] for t,v in zip(ENDS,batch.encode(),strict=True)]
    b = d['rows']['22'][:BASE]
    o = d['rows']['23'][:BEFORE]
    assert len(b)==BASE and len(o)==BEFORE
    assert b[0][0]==10345920 and o[0][0]==52608
    assert all(f==b[0][0]+j*GRID and f<=s<w<f+WRITE and w<e<at
               for j,(f,s,w,e) in enumerate(b))
    assert all(f==o[0][0]+j*WRAP and f<=s<e<min(f+WRAP,at) and
               e-s==80+5*(j*3%125>=122) for j,(f,s,e) in enumerate(o))
    assert b[-1]==[at-623,at-623,at-540,at-290] and b[-1][-1]-b[-1][1]==OLD
    assert b[-1][0]+GRID==at+FIRST==o[-1][0]+WRAP+64
    n = BASE-COUNT
    pubs = [x for x in d['published'] if x[1]<at]
    assert publication_history(pubs,b)==n==25440 and pubs[-1][2]==2
    gap = min(b[k][0]-b[k-1][-1] for k in range(n,BASE))
    assert gap==3247>WARM
    # A previous publication observed TOV3 and consumed it if set.
    assert d['timer3']==10331616 and d['wrap']==d['timer3']-d['timer3']%256+T3
    prev = d['wrap']+5*T3
    assert prev<b[n-1][1]<b[-1][-1]<at
    # Include the longest final service that might just begin at the cut.
    assert at+FIRST-65+SPAN+1567<prev+T3
    return dict(origin=at,previousB=BASE,lastReturn=b[-1][-1]-at,lastPublication=n,
                warmGap=gap,priorSamples=COUNT,priorO=BEFORE,wraps=[prev,prev+T3])


def publication_history(pubs,b):
    assert [r[0] for r in pubs]==list(range(32,len(b)+1,32))
    assert all(b[n-1][2]<t<b[n-1][-1] and ch==j%3 for j,(n,t,ch,_) in enumerate(pubs))
    return pubs[-1][0]


def countdown(ins,target):
    """After B25463 another 37 services are needed for compensation."""
    op = partial(q.steady.op,ins)
    assert [op(p) for p in (0x50ce,0x50d0,0x50d2,0x50d4,0x50d6,0x50d8,0x50da,0x50de,0x50e0)]==[
        ('ldi','r17, 0x04'),('ldi','r26, 0x00'),('ldi','r27, 0x02'),('ldi','r30, 0x14'),
        ('ldi','r31, 0xc6'),('ldi','r16, 0x03'),('out','0x3b, r16'),('elpm','r0, z+'),('st','x+, r0')]
    assert [op(p) for p in (0xdefc,0xdf00,0xdf02,0xdf04,0xdf08,0xdf0e,0xdf10,0xdfa2)]==[
        ('lds','r24, 0x04fd'),('ldi','r25, 0x01'),('eor','r24, r25'),('sts','0x04fd, r24'),
        ('and','r24, r24'),('ldi','r24, 0x3f'),('sts','0x0200, r24'),('ldi','r24, 0x3e')]
    for pc,name,dest in [(0x50dc,'rjmp',0x50e2),(0x50e6,'brne',0x50de),
                         (0xdefa,'rjmp',0xdf1e),(0xdf0a,'brne',0xdf0e),
                         (0xdf0c,'rjmp',0xdfa2),(0xdfa4,'rjmp',0xdf10)]:
        assert ins[pc][1]==name and target(ins[pc][2])==dest
    left,long = 62,0
    for n in range(1,BASE+1):
        left -= 1
        assert (left==0)==(n%125 in (0,62))
        if not left:
            long ^= 1
            left = 62+long
    assert (left,long)==(37,1) and SPAN//GRID+1<left


def paths(g,start,ins,cost,target):
    """Bind each poll, condition, increment/reset and restart to its B."""
    from pwm_sample_state import edge_cycles
    op = partial(q.steady.op,ins)
    countdown(ins,target)
    assert [op(p) for p in (0xe016,0xe01a,0xe01c,0xe01e,0xe138,0xe13c,0xe13e)]==[
        ('lds','r24, 0x007a'),('andi','r24, 0xd0'),('cpi','r24, 0x90'),
        ('breq','.+2'),('lds','r24, 0x007a'),('ori','r24, 0x50'),('sts','0x007a, r24')]
    assert target(ins[0xe01e][2])==0xe022
    for a,b in [(0xe016,0xe01a),(0xe01a,0xe01c),(0xe01c,0xe01e),(0xe01e,0xe022),
                (0xe138,0xe13c),(0xe13c,0xe13e),(0xde66,0xde68),(0xdef8,0xdefc)]:
        assert {v[0] for u in g if u[0]==b for v in g.pred[u]}=={a}
    assert [op(p) for p in (0xde66,0xdeee,0xdef2,0xdef4,0xdef8)]==[
        ('sbic','0x18, 0'),('lds','r24, 0x0200'),('subi','r24, 0x01'),
        ('sts','0x0200, r24'),('cpse','r24, r1')]
    stores = lambda addr:{p for p in ins if op(p)[0]=='sts' and op(p)[1].startswith(addr+',')}
    assert stores('0x007a')=={0xe13e,0x35a9e,0x35f24,0x35f66}
    assert stores('0x0200')=={0xdef4,0xdf10} and stores('0x04a8')=={0xa6d6}
    assert stores('0x04fd')=={0xdf04}
    assert all(dict(u[4]).get(1)==0 for u in g if u[0]==0xdef8)
    marks = {0xdeec,0xdef4,0xe016,0xe01e,0xe022,0xe026,0xe036,0xe102,0xe34a,0xe13e}
    seen,ends = {start:{()}},set()
    for u in nx.topological_sort(g):
        rows = seen.pop(u)
        if u[0] in marks:
            rows = {r+(u[0],) for r in rows}
        if not g[u]:
            assert ins[u[0]][1]=='reti'
            ends.update(rows)
        for v in g[u]:
            seen.setdefault(v,set()).update(rows)
    prefix = (0xdeec,0xdef4,0xe016,0xe01e)
    assert not seen and ends=={prefix,*(prefix+(0xe022,0xe026,0xe036,p,0xe13e)
                                        for p in (0xe102,0xe34a))}

    # No sync/retry, compensation event, failed lease or jog stop.
    blocked = q.STOP|q.SYNC|{0xde68,0xdefc}
    # Optional: quiet keys and no X24 request, as in adc_phase.prices.
    tests = [0xe14e,0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
    assert [ins[p][1] for p in tests]==['sbis','sbic','sbrc','sbic']+['sbrc']*7
    quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,tests[0]+2,*(p+4 for p in tests[1:])}
    assert [ins[p][1] for p in (0xdf9a,0xe1a6,0xe1f0,0xe22c)]==['cpse','brcs','breq','breq']
    assert blocked|quiet<={u[0] for u in g}
    # Retain exact event labels through all joins. A filtered successor
    # never turns a partial path into a completed return.
    events = (0xdf26,0xe14a,0xe102,0xe022)
    pending,totals = {start:{(0,False):8}},{}
    for u in nx.topological_sort(g):
        rows = pending.pop(u,{})
        p = u[0]
        if p in blocked:
            continue
        bit = 1<<events.index(p) if p in events else 0
        for (m,outside),t in rows.items():
            state = m|bit,outside or p in quiet
            if not g[u]:
                totals[state] = max(totals.get(state,0),t+cost('reti'))
            for v in g[u]:
                dest = pending.setdefault(v,{})
                dest[state] = max(dest.get(state,0),t+edge_cycles(ins,cost,target,u,v))
    assert not pending
    def column(keys):
        return tuple(max(t for (m,other),t in totals.items() if m==event and (keys or not other))
                     for event in (8,10,12,9))
    return column(True),column(False)


def linked(root,archive):
    with ZipFile(archive) as z:
        elf = z.read(q.steady.BOARD+'/build/Repetier.ino.elf')
        offset,ram,flash = unpack_from('<III',elf,88)
        assert (ram,flash,elf[offset])==(0x800200,0x3c614,62)
    original = q.prices
    checks = []
    def inspect(*args):
        checks.append(paths(*args))
        return original(*args)
    with patch.object(q,'prices',inspect):
        report = q.check(root,archive)
    assert checks==[(NORMAL,QUIET)],checks
    assert report['period']==(2470,GRID,WRAP,STEP)
    assert q.grid.carry.WRITE_BY==WRITE and q.grid.carry.B==1567
    return report['archive']


def check(root,archive,folder):
    if not __debug__:
        raise ValueError('Active assertions required')
    source = linked(root,archive)
    host.methods()
    inputs = []
    for ms,(pin,_) in host.actual.PINS.items():
        data = host.actual.load(Path(folder)/f'pause-{ms}.json',pin)
        assert data['ms']==ms
        inputs.append(seed(data))
    assert len(inputs)==4 and all(s==inputs[0] for s in inputs)
    prefixes = [calendar(i) for i in range(len(ENDS))]
    full = prefixes[-1]
    assert [r['n'] for r in full['b'] if r['pub']]==[25472]
    assert [r['n'] for r in full['b'] if r['frame']]==[25473]
    assert [r['flag'] for r in full['o']]==[3409,19793,36177]
    return dict(build=2995,archive=source,traces=4,seed=inputs[0],candidates=len(prefixes),
                previousReturnBy=STEP+LIMIT,minimumGap=GRID-STEP-LIMIT,warm=WARM,
                calendar=full,conditional=True,physicalAcceptance=False,
                firstLateExcluded=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('wait_rxpoll.py SOURCE 2995.zip RUN')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
