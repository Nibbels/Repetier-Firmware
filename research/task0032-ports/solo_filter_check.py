"""Cross-check isolated filter inputs against the running AVR with interrupts."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import solo_pacing
from solo_wait_check import history,check
from solo_filter_linked import linked,state,execute,STATE,SUPPLY,QUEUE,CAP,DONE,START,STOP


def trace(make,d,rows,level,clock,confirmed,report=True):
    grouped=defaultdict(dict)
    last=0
    for row in rows:
        number,t,pc,q,ms=row[:5]
        assert 15<=number<=270 and last<t and pc not in grouped[number]
        assert level(t)==q and clock(t)==ms
        grouped[number][pc]=row
        last=t
    assert list(grouped)==list(confirmed)
    cpu=make()
    changes=Counter()
    for number,points in grouped.items():
        rec=confirmed[number]
        p=points[CAP]
        pcaps=bool(p[16])
        reads=number>15
        assert list(points)==[CAP]+[0x21844]*pcaps+[DONE,START,0x23092]+[0x232b8]*reads+[STOP]
        finish=points[DONE]
        r=points[START]
        after=points[STOP]
        assert state(cpu)==tuple(p[15:])==tuple(r[15:])==tuple(finish[15:])
        planned=d['rateTrace']['pre'][number-15]
        assert planned[0]<p[1]<r[1]==rec['record'] and p[11]==planned[3]
        assert p[5]==r[5]==QUEUE+65*planned[2] and p[6]==r[6] and p[9:11]==r[9:11]
        assert r[3]==points[0x23092][12]==rec['recordDepth']
        assert not (p[10]&64) and p[9]==0
        assert p[4]<=finish[4]<=r[4]<=after[4]
        t1=points[0x21844][13] if pcaps else p[4]
        t2=points[0x232b8][13] if reads else r[4]
        assert p[4]<=t1<=finish[4] and r[4]<=t2<=after[4]
        if reads:
            assert t2==rec['now']
        def step(machine,depth,t):
            return execute(machine,t1,r[6],r[7],depth,planned[2],*r[8:11],t-t1,p[11])
        measured=step(cpu,r[3],t2)
        assert measured==(finish[14],*after[15:]),(number,measured,finish[14],after[15:])
        def substitute(depth,t):
            alt=make()
            STATE.pack_into(alt.mem,SUPPLY,*p[15:])
            return step(alt,depth,t)
        if p[11]!=r[3]:
            changes['depth']+=1
            if substitute(p[11],t2)!=measured:
                changes['depth affects state']+=1
        if pcaps and reads:
            assert (t2==t1)==(d['ms']==500 and number==245)
            changes[t2-t1]+=1
            if t1!=t2:
                alt=substitute(r[3],t1)
                changes['clock affects state']+=int(alt!=measured)
                if number==30:
                    assert (t1,t2,r[6],p[15:])==(7584,7585,31,[7555,10142,183,0,7])
                    assert measured==(10142,7585,9390,0,0,1) and alt==(10142,7584,9452,0,0,1)
                if alt[2]!=measured[2]:
                    changes['clock affects rate']+=1

    if report:
        print(d['ms'],changes)
    return changes


def controls(make,d,rows,*args):
    edits=((CAP,4),(CAP,11),(0x21844,13),(DONE,14),(START,5),(START,6),
           (0x23092,12),(0x232b8,13),(STOP,16),(STOP,17))
    for pc,field in edits:
        row=next(row for row in rows if row[2]==pc and row[0]>=25)
        row[field]^=8
        try:
            trace(make,d,rows,*args,report=False)
        except AssertionError:
            pass
        else:
            raise AssertionError(('undetected edit',pc,field))
        finally:
            row[field]^=8


def main(root,archive,folder):
    solo_pacing.verify(root,archive)
    make=linked(root,archive)
    digest=sha256()
    raw=sha256()
    for pause in (0,200,275,500):
        f=folder/('wet.json' if not pause else f'pause{pause}.json')
        payload=f.read_bytes()
        raw.update(sha256(payload).digest())
        d=json.loads(payload)
        assert d['ms']==pause
        rows=d.pop('decisions')
        digest.update(sha256((json.dumps(d,separators=(',',':'))+'\n').encode()).digest())
        args=history(d)
        ready=(*args[:2],check(d,*args))
        counts=trace(make,d,rows,*ready)
        assert sum(counts[i] for i in range(9))==247 and counts[8]==1
        assert counts['clock affects state']==35 and not counts['depth affects state']
        assert (counts[2],counts['depth'],counts['clock affects rate'])=={
            0:(165,36,16),200:(160,45,21),275:(150,44,21),500:(149,39,20)}[pause]
        controls(make,d,rows,*ready)
    assert digest.hexdigest()=='b4b69a4ac604706ea9af6fabdd4482833422e083521b82b413865f9294493ace'
    assert raw.hexdigest()=='b084f061ecdf3ebe748206e162435d7c6940766e9e67eae3bf625b48b70837d5'
    print('1024 G1, 988 pairs, 40 negative controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip new-trace-dir')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
