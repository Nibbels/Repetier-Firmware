"""X44 #3000. Last E service before shifted V1 restarts after queue depletion."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import solo_finish as finish
from joint import wait_vacant as vacant, wait_writers as writers

FRAME = 640
SAMPLES = {
    'pause':'136decc8d6ee649a4247b1ca717f3c64b9ad17aee194d93057806d10ad52af93',
    'aligned':'918da33a018d0dbcce230e2edc863b71c109667f13168508f83e3678698e22e8',
    'ack':'d3e11b654bb1faa8a74a78da3fad698a0c80074b5f09e278b81cb055fed20e7a',
    'gap':'85cc8a31e8405f7bb092d27d970476a647c8af44e12fabb44a52e9936801b025',
}


def state(row,enabled):
    # Published at an instruction boundary with global interrupts enabled.
    _,_,p,h,i,w,direction,drain,advance,mask,_,net,booked = row
    if (p,h,i,w,direction,drain,advance,mask)!=(0,0,36,0,-1,0,1,7 if enabled else 5) or net!=booked:
        raise ValueError('Not a settled reverse pulse at I=36')
    return net


def prefix(d,samples):
    drain, = (r for r in d['retired'][:-1] if r[1]==0)
    t = drain[0]
    assert drain[6:8]==[-1,0] and drain[-2]==drain[-1]
    incoming = min(u for u,_ in d['received'] if u>=t)
    before = max(u for u,_ in d['received'] if u<t)
    assert any(u==before and end<t for u,end,_ in d['reads'])
    assert not any(u<t<=end for u,end,_ in d['reads'])
    book = min(b for b,*_ in d['book'] if b>t)
    pulse,stop = [r for r in d['rows']['21'] if t<=r[1]<book]
    assert t<=pulse[0]<=pulse[1]<pulse[2]<stop[0]<=stop[1]<stop[2]<incoming<book
    assert (pulse[2]-pulse[1],stop[2]-stop[1])==(231,145)
    rise,fall = [(u,sign,hi) for u,sign,hi,_ in d['extruder'] if t<=u<book]
    assert pulse[1]<rise[0]<fall[0]<pulse[2]<t+FRAME
    assert rise[1:]==(-1,True) and fall[1:]==(-1,False)
    rows = [s for s in samples if pulse[2]<=s[0]<book]
    assert rows[0][0]==pulse[2] and rows[0][10]==stop[0]
    assert any(s[0]==stop[2] for s in rows)
    assert all(state(s,s[0]<stop[2])==drain[5]-1 for s in rows)
    # First changed completion must be STRICTLY after RETI. Until then a
    # free receiver does not expose a frame still on the wire to the CPU.
    return dict(pulseEnd=pulse[2]-t,emptyEnd=stop[2]-t,firstObserved=incoming-t,
                net=drain[5]-1,earliestStart=pulse[2]-t+1-FRAME,
                afterDrainStarts=incoming-t-FRAME+1)


def window():
    # Keep the existing free heater and Timer0 premises. For the one
    # possible empty A, derive the counter condition from its own RX3
    # selection bound instead of charging a second physical E step.
    a = vacant.bounds()['oneA']['empty']
    deadline = vacant.c.deadline
    floor = a['last']+1
    cap = deadline.bound(floor)['tx']
    total = deadline.age_limit(0,floor)
    assert 84+610<floor and a['first']<1280 and a['end']<1532
    assert (floor,cap,total)==(1387,1609,4611)
    # With settled Z the old tail is shorter and TOP is nominal.
    settled = vacant.clear.limits(392,170,145)
    assert settled['covered'] and settled['first']==1143
    return dict(pendingZ=a,settledZ=settled,counter=cap,agePlusCounter=total)


def check(source,root):
    inventory = writers.check(source)
    runs = {}
    for name,pin in SAMPLES.items():
        raw = (root/name).read_bytes()
        obs = (root/(name+'.e')).read_bytes()
        assert sha256(raw).hexdigest()==finish.PINS[name] and sha256(obs).hexdigest()==pin
        data = json.loads(raw)
        wait,samples = json.loads(obs)
        assert data['focus']==name
        finish.verify(data,wait,samples)
        runs[name] = prefix(data,samples)
    return dict(source=inventory['source'],runs=runs,rx=window(),conditional=True,
                firstGapOnly=True,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply c48c392c and advance.solo_finish_run output with assertions')
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True))
