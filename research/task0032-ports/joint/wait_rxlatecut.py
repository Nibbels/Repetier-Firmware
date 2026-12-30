"""X44 #2995. State before packets N71 through N76 with pending Timer0 flags."""
from hashlib import sha256
from math import isqrt
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostcut as p

TIMES = {5882588:26,6011509:27,6225691:30,6392922:32,6510447:33,6623892:35}
STOP = 6624894
PINS = {
    5882588:(0x29fda,8620,'9ae9807419687b5876edda6562fcacfa5b9cf708590a4532e6ed776b6eb8dad9'),
    6011509:(0x3645e,8687,'df56089de79834763fced4798f54bc0c9fc9c43edd0166ab39c413c321d3ccbf'),
    6225691:(0xd4b2,8623,'2b53ec949ec9837386e4ee7240fece49ad6ea76bd20df934edbd39fd518def8d'),
    6392922:(0x3b9b4,8592,'c257fc2a9b41e5f1f6c3865e7f118035aae9c19866704793e2bcafce1a75e437'),
    6510447:(0x3bad6,8589,'58b907014bb134d1a3db6086ae809ba886e4b287dec649f999c9f2360da460de'),
    6623892:(0x343aa,8612,'25bf4a126ded456f7006b9b6b1bf47d6f625d713e20a58929a791ee47c6cab25'),
}


def sample(cpu,pc,n):
    row = p.sample(cpu,pc,n)
    at = row['at']
    if at in TIMES:
        # Advance only a copy, so even an old masked flag cannot change the run.
        from copy import deepcopy
        timer = deepcopy(cpu.t0)
        timer.advance(cpu.cy-cpu.zero)
        row.update(ocrA=timer.ocr[0],counter0=timer.counter_at(cpu.cy-cpu.zero),
                   flags=timer.flags,nextA=cpu.next_a-p.C if row['mask']&2 else None)
    return row


def observe(args):
    return p.observe(args,p.TIMES|TIMES,STOP,sample)


POSTCUT = '291728838e009ec5a03b8ec12c9b90818f4a1078f25f3b0f8c96e56969747915'
# Completed X, first subsequent byte end, first unserviced Timer1, compare B and overflow.
CLOCKS = {
    71:(1707,5883644,5882604,5882586,5882522),
    72:(1749,6013700,6012298,6013658,6013594),
    73:(1829,6226451,6225759,6226650,6226586),
    74:(1897,6393978,6393985,6394586,6406810),
    75:(1944,6510866,6511390,6513370,6521498),
    76:(1989,6625364,6624894,6623962,6636186),
}
# Completed commands, UCSR0B, net E, advance, queue occupancy.
INPUTS = {
    71:(58,0x98,53,14,39),72:(59,0xb8,61,17,39),73:(60,0x98,75,22,37),
    74:(62,0x98,83,22,36),75:(63,0x98,89,22,36),76:(64,0x98,93,22,35),
}
ACTIVE = {72:6012058,75:6511706}


def timer(row,packet):
    at,o,b = row['at'],row['nextO'],row['nextB']
    due = ACTIVE.get(packet)
    if row['nextA']!=due or row['counter0']!=((at-o)//64)%256:
        raise ValueError('Different Timer0 counter or active A deadline')
    previous,final = row['compa']
    if due is None:
        p.inactive(row)
        match = final[0]
    else:
        if not (row['mask']==0x207 and previous[1]+145==previous[2]<final[0]<=final[1]
                and final[1]+231==final[2]<at<due and due-final[1]>=2470):
            raise ValueError('Missing active post-pulse A compare')
        match = due
    if (match-o)%64 or row['ocrA']!=((match-o)//64-1)%256:
        raise ValueError('OCR0A does not encode the recorded compare')
    # A previous compare can recur while masked. Only B and O are due at N71.
    flags = int(o<=at)+2*int(at>=match+16384)+4*int(b<=at)
    if row['flags']!=flags or flags&row['mask']!=(5 if packet==71 else 0):
        raise ValueError('Different Timer0 carry-in')


def cadence(packet):
    if type(packet) is not int or packet not in CLOCKS:
        raise ValueError('Expected an RX packet N71 through N76')
    x = CLOCKS[packet][0]
    plan = p.r.grid.plan
    if packet<=73:
        n = 24 if packet<73 else 28
        origin = plan(n)
        current = origin['exitEnergy']+(x-origin['last'])*p.r.grid.DROP
        following = current+p.r.grid.DROP
    else:
        following = current = plan(31)['vmax']**2
    old,new = isqrt(current),isqrt(following)
    return dict(completed=old,rate=new,energy=following,delay=31999999//(old+new)+1)


def verify(row):
    at = row['at']
    if at not in TIMES or not row['last17'][-1]<at<=row['last17'][-1]+5:
        raise ValueError('Expected late Timer1 return')
    packet = 71+list(TIMES).index(at)
    result = p.state(row,PINS[at],CLOCKS[packet],TIMES[at],packet,INPUTS[packet])
    timer(row,packet)
    if any(row[k]!=v for k,v in cadence(packet).items()):
        raise ValueError('Different observed velocity state')
    return result


def finish(prior,stamps,report):
    if set(stamps)!=set(p.TIMES)|set(TIMES):
        raise ValueError('Missing foreground state')
    first = p.finish(prior,{k:stamps[k] for k in p.TIMES},report)
    if sha256(('WAIT_RXPOSTCUT '+p.line(first)+'\n').encode()).hexdigest()!=POSTCUT:
        raise ValueError('Different earlier Timer1 states')
    cuts = [verify(stamps[at]) for at in TIMES]
    assert first['dispatcher']['at']<cuts[0]['at']<first['nextFeature']<cuts[1]['at']
    assert cuts[-1]['firstByte']<first['through']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=POSTCUT,through=first['through'],curve=first['curve'],cuts=cuts)


if __name__=='__main__':
    report,*args = [Path(f).resolve() for f in sys.argv[1:]]
    prior,stamps = observe(args)
    print('WAIT_RXLATECUT',p.line(finish(prior,stamps,report)))
