"""Two independent necessary conditions for an early COMPB on Solo V1.

CPython with assertions. No arguments run integer checks only. Otherwise
pass groups of (ELF or archive, SHA256 of ELF, trace, SHA256 of trace).
Reads existing traces only. Each pair has to belong to the same run.
"""
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

FRAME, BPERIOD, TPERIOD = 640, 4096, 3001
ENTRY, SELECT, GATE = 18, 1262, 13265+440
XMAX = 595+392+333+2+33-2*FRAME
LEAD = [GATE+x-(j+1)*FRAME for j in range(19) for x in range(1,XMAX+1)]


def bounds(rx, remaining, prefix=0, first=170, count=16):
    """After N58 dispatch. Find exact thresholds for the stated budget only.

    At the last open boundary s the current Timer1 has already consumed
    prefix. No earlier RX, B or further Timer1 may be pending. The optional
    previous-Timer1 credit requires continuous, separately serviced TOPs.
    """
    assert 0<rx<FRAME and 1<=first<=FRAME and 1<=remaining<=count
    need=0
    per=0
    for j in range(count-remaining+1):
        for x in range(1,XMAX+1):
            s=first+j*FRAME-x
            if s<=0:
                continue
            b=(s-1)//BPERIOD
            older=max(0,(s-1)//TPERIOD-1)   # do not count the active vector
            short=s+1-(6698+prefix+rx*j+232*b)
            need=max(need,short)
            if short>0:
                if not older:
                    per=None
                elif per is not None:
                    per=max(per,(short+older-1)//older)
    return need,per


def witness(rx,remaining,extra=0,per=0):
    """Cross-check by scanning s directly and counting strictly earlier flags."""
    for s in range(1,9770):
        j=max(0,(s-170)//FRAME+1)
        if j>16-remaining or not 1<=170+FRAME*j-s<=XMAX:
            continue
        b=sum(t<s for t in (4096,8192))
        older=max(0,sum(t<s for t in (3001,6002,9003))-1)
        if 6698+rx*j+232*b+extra+per*older<=s:
            return s
    return None


def translations(entries, starts, lo, hi):
    """Overapproximate the union of possible CALL intervals, even with holes."""
    possible=[t-ENTRY for t in entries if lo-max(LEAD)<=t-ENTRY<=hi-min(LEAD)]
    assert min(LEAD)>SELECT>ENTRY
    matches=[c for c in possible if c+SELECT in starts]
    return possible,matches


def controls():
    assert (XMAX,min(LEAD),max(LEAD))==(75,1546,13140)
    assert bounds(82,4)[0]==0 and bounds(66,4)[0]==128
    for rx,third,any_end,cost in ((82,262,1378,469),(66,470,1618,589)):
        for n,limit in ((3,third),(1,any_end)):
            assert bounds(rx,n)[0]==limit and witness(rx,n,limit) is None
            assert witness(rx,n,limit-1)==170+(16-n)*FRAME-1
        assert bounds(rx,1,440)==(any_end-440,cost)
        assert witness(rx,1,440,cost) is None
        assert witness(rx,1,440,cost-1) is not None
    for wire in (1546,13140):
        assert translations([18],{1262},wire,wire)==([0],[0])
        assert translations([18],{1261,1263},wire,wire)==([0],[])
    for wire in (1545,13141):
        assert translations([18],{1262},wire,wire)==([],[])


def verify_entry(image,pin):
    if image.suffix=='.zip':
        with ZipFile(image) as archive:
            image=archive.read('RF2000-X44/build/Repetier.ino.elf')
    else:
        image=image.read_bytes()
    assert sha256(image).hexdigest()==pin
    assert image[:7]==b'\x7fELF\x01\x01\x01' and image[18:20]==b'S\x00'
    kind,offset,va,pa,size,*_=unpack_from('<8I',image,unpack_from('<I',image,28)[0])
    assert (kind,va,pa)==(1,0,0)
    flash=image[offset:offset+size]
    assert flash[0x9ed4:0x9ed8]==bytes.fromhex('0e94 6938') # CALL 0x70d2
    assert flash[0x70d2:0x70e2]==bytes.fromhex('cf93 c091 d004 cc23 21f0 1092 d004 0f94')
    target=0x20000+2*unpack_from('<H',flash,0x70e2)[0]
    assert target in (0x2b740,0x2b742)
    # CALL, PUSH, LDS, AND, BREQ (not taken), STS, CALL, no interrupts.
    assert ENTRY==5+2+2+1+1+2+5
    return hex(target)


def before(d):
    lo=d['hold']
    n,hi,end=d['packets'][43]
    assert d['focus'] in ('aligned','pause')
    assert (n,end-hi)==(58,7*FRAME) and d['acks'][38]==[53,lo-FRAME]
    assert d['packets'][42][0]==57 and d['packets'][42][2]<lo<hi
    assert max(t for due,t,_ in d['reads'] if due<lo)<lo
    assert min(u for u,_,_ in d['reads'] if u>=lo)==hi+FRAME
    assert min(u for u,_,_ in d['rows']['25'] if u>=lo)==hi+FRAME
    drained,=[t for t,q,*_ in d['retired'][:-1] if q==0]
    assert lo<drained<hi
    entries=[t for t,n in d['controllers']]
    starts={row[1] for row in d['rows']['17']}
    assert entries[0]<lo-max(LEAD) and hi<entries[-1]
    assert min(starts)<lo-max(LEAD) and hi<max(starts)
    candidates,matches=translations(entries,starts,lo,hi)
    assert not matches, ('possible translation, inspect separately',matches)
    # Additional diagnostics only. Use previous COMPB, never a post-cut event.
    prev={due for due,*_ in d['rows']['22']}
    phase=[c for c in candidates if c+1618-BPERIOD in prev]
    ordered=sorted(starts)
    def nearest(call):
        i=bisect_left(ordered,call+SELECT)
        return min((ordered[k]-call-SELECT for k in (i-1,i)),key=abs)
    return dict(first=lo,last=hi,positions=hi-lo+1,candidates=len(candidates),
                afterDrain=sum(c>=drained for c in candidates),
                nearest=min((abs(nearest(c)) for c in candidates),default=None),
                warmPhase=[(c,nearest(c)) for c in phase],matches=matches)


def after(d):
    """Inspect only the observed first grant pair bracketed by N58 and N59."""
    start,stop=d['commands'][50:52]
    controllers=[t for t,_ in d['controllers'] if start<t<stop]
    if not controllers:
        return None
    t,=controllers
    hot,bed=[a for a,*_ in d['temperatures'] if t<a<stop]
    assert all([a,0,6,0,5] in d['temperatures'] for a in (hot,bed))
    head=next(e[0] for e in d['txevents'] if t<e[0] and e[2]==0x66a)
    wire=d['packets'][43:50]
    assert [n for n,_,_ in wire]==list(range(58,65))
    assert all(a[2]==b[1] for a,b in zip(wire[:5],wire[1:6]))
    assert d['acks'][43][0]==58 and d['acks'][43][1]<t<hot<bed<head<stop
    assert d['acks'][44]==[59,wire[6][1]-FRAME] and wire[6][1]>=head+7*FRAME
    assert wire[5][1]<=t<wire[5][2]
    last=wire[5][2]-t
    rows=d['rows']
    assert not any(due<t<b for due,a,b in rows['25'])
    rx=[(due-t,a,b) for due,a,b in rows['25'] if t<=due<head]
    assert [u for u,_,_ in rx]==list(reversed(range(last,0,-FRAME)))
    assert all(b-a==82 and b<hot for u,a,b in rx)
    # Merge nested intervals. Both limits are executed foreground boundaries.
    assert set(rows)=={'17','21','22','23','25','26'}
    busy=0
    cursor=t
    for a,b in sorted((row[1],row[-1]) for group in rows.values() for row in group
                      if row[1]<hot and row[-1]>t):
        assert t<=a<b<=hot
        busy+=max(0,b-max(cursor,a))
        cursor=max(cursor,b)
    own=hot-t-busy
    assert own>last
    return dict(entry=t,hot=hot,bed=bed,nextHead=head,first=rx[0][0],
                last=last,remaining=len(rx),foreground=own,excess=own-last)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)%4!=1:
        raise SystemExit(__doc__)
    controls()
    for i in range(1,len(sys.argv),4):
        image,pin,trace,digest=sys.argv[i:i+4]
        pc=verify_entry(Path(image),pin)
        raw=Path(trace).read_bytes()
        assert sha256(raw).hexdigest()==digest
        d=json.loads(raw)
        print(json.dumps(dict(profile=d['focus'],controller=pc,before=before(d),
                              after=after(d),releaseProof=False)))
