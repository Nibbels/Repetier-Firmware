"""X44 #2995, one missing forward base step with Advance. Run after bookings.py."""
from fractions import Fraction
from hashlib import file_digest
from itertools import product
from math import ceil
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import bookings as b

a = b.interval


def lower(job):
    """Minimum effective requests after allowing for binary32 carry addition."""
    f = b.profiles.f
    multiplier = f(f(.33)*f(.30))
    last = 0.
    result = []
    for (_,e),(n,_,_) in zip(job[2],job[3],strict=True):
        w = f(f(f(e-last)*multiplier)*280)
        floor = Fraction(w)-Fraction(1,1<<24)
        if not 0<floor<n:
            raise ValueError('Positive forward F5880 lines required')
        result.append((n,floor))
        last = e
    return result


def distance(first,second):
    """Bound a booking gap starting in first and possibly ending in second."""
    if not first or not second or any(sum(q for _,q in part)<1 for part in (first,second)):
        raise ValueError('Each complete profile must force a booking')
    rows = first+second
    longest = 0
    for i,(n,q) in enumerate(first):
        # If this line contains a booking, at least max(1,floor(q))
        # occur. Bresenham gives the same upper bound for an internal
        # gap and the suffix from the last booking through the final X.
        span = ceil(Fraction(n,max(1,int(q))))
        total = 0
        for width,amount in rows[i+1:]:
            total += amount
            if total>=1:
                break  # first booking on a productive line is at slot zero
            span += width
        else:
            raise AssertionError('No following booking')
        longest = max(longest,span)
    return longest


def bounds():
    jobs,_,windows = b.bounds()
    profiles = {job[0]:lower(job) for job in jobs}
    assert [len(row) for row in profiles.values()]==[256,256,1]
    result = {key:[distance(first,second) for second in profiles.values()]
              for key,first in profiles.items()}
    assert result==dict(short=[1464,1463,1463],mixed=[1463,151,151],long=[1572,139,139])
    gap = max(max(row) for row in result.values())
    assert (b.EMPTY,b.profiles.FIRST)==(672,19585)
    # At most the first and last X invocations can be partial.
    after = 2+b.profiles.FIRST//b.EMPTY
    aligned = 2+max(row[1] for row in windows.values())//b.EMPTY
    assert (after,gap+after,aligned)==(31,1603,134)
    return result,gap+after,aligned


def next_base(c,carry):
    """Run the same linked slot, allowing consumption of a masked cooldown."""
    wait,mask = c.state()[3],c.state()[-1]
    delta = (c.mem[0x47]-c.mem[0x46])%256
    c.put(a.ss.RATIO,a.AUTO,4)
    c.setpair(28,0x1e00)
    c.mem[0x1e03] = 0x98
    sp = c.sp
    c.execute(a.BASE,masked=True,fragment=True,stop=(a.AFTER,))
    assert c.trace[-1][0]==a.AFTER and c.sp==sp and not any(i for _,_,i in c.trace)
    assert c.get(a.ss.REM,4)==a.AUTO-carry
    if mask==5 and delta>1:
        delta,wait = (wait+1 if wait else 2),0
    assert (c.mem[0x47]-c.mem[0x46])%256==delta and c.state()[3]==wait
    assert not any(addr==0x22 for _,addr,_,_ in c.events)


def probe(archive):
    """A second forward booking must wake DIR, even after lead cancellation."""
    with archive.open('rb') as stream:
        if file_digest(stream,'sha256').hexdigest()!=b.profiles.book.DIGEST:
            raise ValueError('Expected original Arduino #2995 ZIP')
    img = b.hand.cold_boot.linked.Image(archive,b.profiles.book.BOARD)
    assert img.addr(a.book.OUTPUT)==b.hand.E and img.find('__vector_21')==0xd8cc
    examples = compares = 0
    # The one-step oracle defaults to #2994. Use the #2995 cuts of interval.py.
    with patch.object(a.ss,'BOOK',a.BASE),patch.object(a.ss,'NEXT',a.AFTER):
        for i in a.INTERVALS:
            for d,delta,w,carry,lead in product((-1,0),(0,1,2,255),
                                                sorted(a.wait_words(i)),(0,1),(0,2)):
                c = b.hand.Cpu(img,q=0,direction=d,delta=delta)
                c.put(b.hand.E+5,i,4)
                c.put(b.hand.E+9,w,4)
                c.put(a.ss.REM,a.UNIT-1 if carry else 0,4)
                assert a.ss.book(c,1,0)==1 and c.state()[-1]==5
                a.set_lead(c,lead)
                a.set_lead(c,0)
                assert c.state()[:2]==(1,0) and c.state()[-1]==(7 if lead else 5)
                next_base(c,carry)
                assert c.state()[:2]==(2+carry,0) and c.state()[-1]==7
                # The lead may rise and fall again while the old
                # threshold is still missing. It cannot change q.
                for k in range(3):
                    a.set_lead(c,lead)
                    a.set_lead(c,0)
                    pulse = a.compare(c,i)
                    compares += 1
                    if pulse:
                        assert pulse==1 and c.state()[0]==1+carry
                        break
                    assert c.state()[0]==2+carry and c.state()[-1]==7
                else:
                    raise AssertionError('Old base threshold still missing')
                examples += 1
    return examples,compares


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('singleton.py ARDUINO_2995_ZIP with assertions')
    print('SINGLETON',bounds(),probe(Path(sys.argv[1]).resolve()),'releaseProof=False')
