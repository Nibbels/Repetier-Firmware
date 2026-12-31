"""X44 #2995. E service after stationary release and first settled AllOutputs test.

Run after advance/terminal.py with the same source and archive.
"""
from hashlib import file_digest
from itertools import product
import json
from math import isqrt
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import terminal

book = terminal.bookings
interval,hand = book.interval,book.hand
R = terminal.wait_end.RESPONSE
OLD = 42*64+R
FRESH = 3*64+R
STOP = OLD+1
ACTIVE = 2*OLD+1
RESTART = FRESH+OLD+1
ENTER = 323
SETTLED = 91
ANY_Z = 150


def deadline(count,lead,block,constant):
    """Eligible debt only, at the end of the masked lead publication."""
    if count!=lead+1 or count<2 or constant<=STOP or not FRESH<block<=OLD:
        raise ValueError('Need a full old compare and a negative prior balance at the maximum')
    # A prior STEP makes the wait word zero for negative q. With one
    # fewer STEP owed even the full old timer beats a fresh restart.
    smaller = ACTIVE+(count-2)*block
    aligned = STOP+(count-1)*block
    restart = RESTART+(count-1)*block
    positive = terminal.DRAIN-ENTER
    return max(positive,smaller,aligned,restart)


def finish(limit,delay,prior_step):
    """Last STEP by release + result, if drain starts at release + delay."""
    if type(delay) is not int or delay<0 or limit<STOP+ENTER+ACTIVE:
        raise ValueError('Invalid delay or short release limit')
    # In the first STOP cycles an armed singleton may still inherit
    # the full old deadline. That case fits entirely inside limit.
    return max(limit,delay+(ENTER+RESTART if prior_step else terminal.DRAIN))


def bounds():
    assert R==3963+262+9 and terminal.DRAIN==ENTER+2*64+R+ACTIVE
    assert (STOP,ACTIVE,RESTART)==(6923,13845,11349)
    assert terminal.debit(2)==0
    constant = terminal.LAST-terminal.PUBLICATION
    result = {}
    for i,row in terminal.bounds().items():
        block = row['block']
        profiles = {}
        for name,p in row['profiles'].items():
            low,high = p['pending']
            assert high==1
            lead = terminal.ceil(isqrt(terminal.old.G)*p['gain'],terminal.old.Q)
            limit = deadline(-low,lead,block,constant)
            assert limit==RESTART+lead*block and finish(limit,0,True)==limit
            profiles[name] = dict(eligible=limit,drainBy=limit-terminal.DRAIN,
                                  drainByAfterStep=limit-ENTER-RESTART)
        result[i] = profiles
    return result


def gate(img):
    """From the outer CLI to the callee entry, or to SREG restoration."""
    assert img.find('Commands::waitForMotion(')==0x9f90
    assert img.code[0x9fe0][1]=='cli' and img.code[0xa046][1:3]==('call',('0x2eeb0',))
    hits = {d:set() for d in (-1,0,1)}
    calls = skips = 0
    for ready,home,sign,pos,pin in product((0,4),(0,1),hits,(-1664,0,256000),(0,1)):
        c = hand.Cpu(img)
        c.setpair(14,1)
        for a,v in ((0x673,ready),(0x487,home),(0x26,pin<<6),(0x100,pin<<1)):
            c.put(a,v)
        c.put(0x46a,1+sign,4)
        c.put(0x46e,1,4)
        c.put(0x45e,pos & 0xffffffff,4)
        c.execute(0x9fe0,stop=(interval.DRAIN,0xa00a))
        assert not any(f for _,_,f in c.trace[1:])
        limited = (pos>=256000 or not pin) if sign>0 else (pos<=-1664 if home else not pin)
        wait = (ready or home) and sign and not limited
        if wait:
            assert c.trace[-1][0]==0xa00a
            skips += 1
        else:
            assert c.trace[-1][0]==interval.DRAIN and c.trace[-2][0]==0xa046
            hits[sign].add(c.cy)
            calls += 1
    assert hits=={-1:{60,129,148,150},0:{60,89,91},1:{60,139,141,148,150}}
    assert max(hits[0])==SETTLED and max(map(max,hits.values()))==ANY_Z
    # Queue nonempty, paused, direct motion, QueueAndZ instead of AllOutputs.
    for a in (0x168f,0xa6a,0x856,None):
        c = hand.Cpu(img)
        c.setpair(14,int(a is not None))
        if a is not None:
            c.put(a,1)
        c.execute(0x9fe0,stop=(interval.DRAIN,0xa00a))
        assert c.trace[-1][0]==0xa00a
    assert (calls,skips)==(55,17)
    return dict(calls=calls,skips=skips,controls=4,cycles={d:sorted(v) for d,v in hits.items()})


def drain(c):
    p,h,_,w,d,_,mask = c.state()
    assert h==0
    c.execute(interval.DRAIN,masked=True)
    assert c.cy<=ENTER and c.state()[5:]==(int(p!=0),7 if p else mask)
    if mask==7:
        assert c.state()[3:5]==(w,d)
        assert not c.samples and not any(a in (0x35,0x47,0x6e) for _,a,_,_ in c.events)


def series(img,i,q,h,d,w,armed,delta,early):
    """Interpose drain before each service, or wait until COMPA stops."""
    c = hand.Cpu(img,q=q,lead=h,direction=d,delta=delta,armed=armed)
    c.put(hand.E+5,i,4)
    c.put(hand.E+9,w,4)
    c.setpair(24,0xc63)
    c.setpair(22,0)
    c.execute(0x312a8)
    assert (0x31318,0) in {(pc,f) for pc,_,f in c.trace}
    assert c.state()[:2]==(q,0)
    eligible = interval.ss.eligible(q,d)
    assert c.state()[-1]==(7 if armed or eligible else 5)
    if armed:
        assert not c.samples and c.mem[0x47]==(158+delta)%256
    elif eligible:
        assert w==0 and (c.mem[0x47]-158)%256==min(delta,2)
    held = q and not eligible
    if early:
        drain(c)
    steps = count = 0
    while c.state()[-1]==7:
        pulse = interval.compare(c,i)
        assert pulse in (0,(q>0)-(q<0))
        count += 1
        steps += abs(pulse)
        assert count<=abs(q)+3
        if early and c.state()[-1]==7:
            drain(c)
    if held and not early:
        assert c.state()[0]==q and not steps
        drain(c)
        while c.state()[-1]==7:
            assert count<6
            count += 1
            steps += abs(interval.compare(c,i))
    assert steps==abs(q) and c.state()[0]==0
    return int(held),steps


def probes(img):
    assert img.addr('PrintLine::queue')==0xc63 and img.addr(book.profiles.book.OUTPUT)==hand.E
    assert img.find('StepExecutor::updateAdvanceSteps(')==0x312a8
    assert img.code[0x31318][1]=='sei' and img.find('ExtrusionOutput::drain(')==interval.DRAIN
    # With negative old pending and forward DIR the next comparison
    # either disables A or switches DIR, never issuing a STEP first.
    for q in range(-7,0):
        c = hand.Cpu(img,q=q,direction=1,armed=True)
        assert interval.compare(c,36)==0
        assert c.state()[4:]==((1,0,5) if q==-1 else (-1,0,7))
    chains = held = pulses = 0
    for i,q,h,d,armed,early in product(interval.INTERVALS,range(-7,2),(0,1,3,5,6),
                                       (-1,0,1),(False,True),(False,True)):
        if (q<0 and not d) or (not armed and interval.ss.eligible(q+h,d)):
            continue
        if q<0 and d==1 and q+h<0 and (armed or q+h!=-1):
            continue
        for w in ([0] if q<0 else sorted(interval.wait_words(i))):
            for delta in ((0,1) if armed else (0,1,2,255)):
                one,steps = series(img,i,q,h,d,w,armed,delta,early)
                chains += 1
                held += one
                pulses += steps
    # Include every old target phase for a fresh restart at the largest debt.
    for delta in range(256):
        assert series(img,40,-7,6,1,0,False,delta,False)==(0,7)
    assert (chains,held,pulses)==(4104,944,7164)
    return dict(chains=chains,held=held,pulses=pulses,extraPhases=256)


def linked(root,archive):
    with archive.open('rb') as f:
        if file_digest(f,'sha256').hexdigest()!=book.profiles.book.DIGEST:
            raise ValueError('Expected Arduino #2995')
    forward = terminal.wait_end.forward
    forward.anchors(forward.sense.sources(root))
    with ZipFile(archive) as z:
        _,t = terminal.old.timing(z)
        assert (t['drain'],t['block'])==(terminal.DRAIN,R+38*64)
    img = hand.cold_boot.linked.Image(archive,interval.BOARD)
    return dict(gate=gate(img),probe=probes(img))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (1,3):
        raise SystemExit('release.py [SOURCE ARDUINO_2995_ZIP] with assertions')
    result = dict(intervals=bounds(),conditional=True,runHistory=False,
                  physicalAcceptance=False,releaseProof=False)
    if len(sys.argv)==3:
        result['linked'] = linked(*(Path(x).resolve() for x in sys.argv[1:]))
    print(json.dumps(result,sort_keys=True))
