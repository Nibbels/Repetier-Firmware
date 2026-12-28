"""X44 #2997 and #1433, last E pulse at a persistent threshold.
Arguments: CHECKOUT_22defc36 ARDUINO_2997_ZIP NATIVE_1433_ZIP
Functional probes, no inter-call time or synthetic firmware change.
"""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from subprocess import check_output
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_booking as book
import solo_build_print as pair
import solo_signed_service as ss

hand = ss.hand
LEAD, DRAIN = 0x2ee78,0x2eeb0
BASE, AFTER = 0x2d42c,0x2d352


def set_lead(c,h):
    p,old,_,wait,d,drain,mask = c.state()
    timer = c.mem[0x47]
    assert 0<=h<=40 and not drain
    c.setpair(24,h)
    c.execute(LEAD,masked=True)
    expect = p+h-old
    assert c.state()[:2]==(expect,h)
    assert c.state()[4:6]==(d,0)
    if mask==7:
        assert c.state()[-1]==7 and c.mem[0x47]==timer
        assert wait==c.state()[3] and not any(a in (0x35,0x47,0x6e) for _,a,_,_ in c.events)
    else:
        assert (c.state()[-1]==7)==(h!=old and ss.eligible(expect,d))


def pulse(c,counts):
    before = c.state()
    old = c.mem[0x47]
    step = ss.compare(c)
    if step:
        times = [t for _,a,_,t in c.events if a==0x22]
        assert times[1]-times[0]==31 and before[4]==step
        assert c.state()[-1]==7 and (c.mem[0x47]-old)%256==37
    counts['compares']+=1
    counts['pulses']+=bool(step)
    counts['dir']+=before[4]!=c.state()[4]
    return step


def series(img,counts,sign,d,initial,wait,delta):
    # Begin with a neutral pending count. A change of lead establishes
    # a signed distance d. A final step on its own cannot switch DIR.
    previous = d+1 if sign<0 else 0
    target = d if sign>0 else 1
    c = hand.Cpu(img,q=-previous,lead=previous,direction=initial,delta=delta)
    c.put(hand.E+9,wait,4)
    set_lead(c,target)
    assert c.state()[0]==d*sign
    counts['series']+=1
    if d==1 and initial!=sign:
        assert c.state()[-1]==5
        counts['held']+=1
        return
    assert c.state()[-1]==7
    if delta<=1:
        assert c.mem[0x47]==(158+delta)%256 and c.state()[3]==wait
    else:
        assert (c.mem[0x47]-158)%256==(wait+1 if wait else 2) and c.state()[3]==0
    sent = calls = 0
    while sent<d:
        # Demand may temporarily move farther away, then shrink to
        # exactly the requested threshold before the next service.
        set_lead(c,target+sign)
        set_lead(c,target)
        step = pulse(c,counts)
        calls+=1
        if sent:
            assert step==sign
        if step:
            assert step==sign and (sent or calls<=1+bool(delta<=1 and wait)+(initial!=sign))
            sent+=1
        assert calls<=d+2 and c.state()[0]==sign*(d-sent)
    assert not pulse(c,counts) and c.state()[-1]==5
    counts['settled']+=1


def held(img,counts,sign,initial,delta,policy):
    c = hand.Cpu(img,q=0,direction=initial,delta=delta)
    assert initial!=sign
    assert ss.book(c,sign,0)==sign and c.state()[-1]==5
    # Referring to the same lead does not restart this singleton.
    set_lead(c,0)
    assert c.state()[0]==sign and c.state()[-1]==5
    if policy=='cancel':
        assert ss.book(c,-sign,0)==-sign and c.state()[0]==0 and c.state()[-1]==5
    elif policy=='add':
        assert ss.book(c,sign,0)==sign
        assert not pulse(c,counts) and c.state()[4]==sign
        assert pulse(c,counts)==sign and pulse(c,counts)==sign
    elif policy=='drain':
        c.execute(DRAIN,masked=True)
        assert c.state()[-2:]==(1,7)
        assert not pulse(c,counts) and pulse(c,counts)==sign
    else:
        assert policy in ('before','after')
        assert ss.book(c,sign,0)==sign and c.state()[-1]==7
        if policy=='after':
            assert not pulse(c,counts) and c.state()[4]==sign
        assert ss.book(c,-sign,0)==-sign and c.state()[0]==sign
        if policy=='before':
            assert not pulse(c,counts) and c.state()[-1]==5
            assert c.state()[0]==sign and c.state()[4]==initial
        else:
            assert pulse(c,counts)==sign
    counts[policy]+=1


def progress(img,counts):
    # For any oriented demand p, check every threshold at distance d<=p.
    # A change in the target can change p but cannot change the rank.
    for sign,p,initial,wait in product((-1,1),range(1,40),(-1,0,1),(0,36,40)):
        c = hand.Cpu(img,q=sign*p,direction=initial,delta=0,armed=True)
        c.put(hand.E+9,wait,4)
        step = pulse(c,counts)
        counts['transitions']+=1
        pending,_,_,rest,direction,_,mask = c.state()
        for d in range(1,p+1):
            if d==1 and initial!=sign:
                continue
            assert step in (0,sign) and mask==7
            left = d-sign*step
            assert 0<=left<=sign*pending and (left!=1 or direction==sign)
            before = d+(initial!=sign)+bool(wait)
            after = left+(direction!=sign)+bool(rest)
            assert after+1==before
            counts['thresholds']+=1


def exercise(path):
    img = hand.cold_boot.linked.Image(path,book.BOARD)
    assert img.addr(book.OUTPUT)==hand.E and img.addr(book.COMP)==ss.RATIO
    assert img.find('ExtrusionOutput::setLeadSteps(')==LEAD
    assert img.find('ExtrusionOutput::drain(')==DRAIN and img.find('__vector_21')==0xd8cc
    counts = Counter()
    for sign,initial in product((-1,1),(-1,0,1)):
        for distance in range(1,40):
            series(img,counts,sign,distance,initial,0,255)
        for d,wait,delta in product((1,2),(0,36,40),(0,1,2,255)):
            if (wait,delta)!=(0,255):
                series(img,counts,sign,d,initial,wait,delta)
        if initial==sign:
            continue
        for delta,policy in product((0,1,2,255),('before','after','cancel','add','drain')):
            held(img,counts,sign,initial,delta,policy)
    progress(img,counts)
    print('AGE_PULSES',path.name,dict(counts))
    return counts


def run(root,arduino,native):
    assert check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==pair.BUILD
    assert not check_output(['git','status','--porcelain','--','tools','Repetier'],cwd=root)
    sys.path[:0]=[str(root/'tools/task0032'),str(root/'tools/task0034')]
    pair.solo_compare.compare(root,arduino,native,pair.BUILD,pair.CANONICAL,pair.NATIVE,247996,530)
    with ZipFile(arduino) as z, ZipFile(native) as n:
        for path,digest in ((z,book.ELF),(n,pair.ELF)):
            assert sha256(path.read(book.BOARD+'/build/Repetier.ino.elf')).hexdigest()==digest
        _,t=book.timing(z)
        assert (t['block'],t['first'],t['drain'])==(6666,19585,18530)
    # #2994's one-step oracle with the two addresses of #2997/#1433.
    with patch.object(ss,'BOOK',BASE),patch.object(ss,'NEXT',AFTER):
        observed=exercise(arduino)
        assert observed==exercise(native)
        assert observed==dict(series=366,compares=6206,pulses=4972,dir=396,settled=318,
                              held=48,transitions=702,thresholds=13572,before=16,after=16,cancel=16,add=16,drain=16)
    aligned=t['first']-(42*64+4234)
    assert aligned==12663
    for d in (1,2,5,25,39):
        print('AGE_EXACT',d,aligned+(d-1)*t['block'],
              t['first']+(d-1)*t['block'] if d>=2 else 'held')
    for extra in (0,1):
        for h in (0,21,34):
            exact=t['first']+(extra+1+h)*t['block']
            print('AGE_EXACT_ENVELOPE',extra,h,exact)
    print('AGE_DONE',book.ELF,pair.ELF,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
