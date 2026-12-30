"""X44 #2995. Foreground after B28934 with checked Timer3 and Timer5 guards."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxhighcut as cut, wait_rxlatefg as prior, wait_rxlatelease as lease

date = prior.date
BEGIN,END = date(28934),date(29325)-1
AT = cut.HEADS[1]
INTERVALS = ((AT,END),)
PINS = {
    'LATEFG':'db97a24d56028da583db9e926e974be92bedcc212dcfc35918a7032d6bd7bc79',
    'LATELEASE':prior.PINS['LATELEASE'],
    'HIGHCUT':'9d46e5db448d8dce71c334e4bf624fb49e789bfa43b0cdb2cfe92c824d6b81f8',
    'HIGHSPAN':'822f64b5bff76f5232018dbfefa07b617d491a04931ceae39b8793efa390b049',
}


def window(start,stop):
    if type(start) is not int or type(stop) is not int or not AT<=start<=stop<=END:
        raise ValueError('Work outside the post-temperature interval')
    return 0


def pressure(row,last):
    if (type(last) is not int or not row['at']<=last<=END or row['ticks']
            or row['high']!=128 or row['unused'] or type(row['samples']) is not int
            or not 0<=row['samples']<=2):
        raise ValueError('Unbound feature count')
    i = 28934+(row['at']-BEGIN)//lease.t.poll.GRID
    if row['counter']!=i%391 or not date(i)<=row['at']<date(i+1)==row['nextB']:
        raise ValueError('Different Timer0 epoch')
    posts = [k for k in range(i+1,29325) if k%391 in (0,196) and date(k)<=last]
    if row['samples']+len(posts)>=3:
        raise ValueError('Pressure decision possible')
    return posts


def timer(row):
    if (row['wrap']!=cut.prior.WRAP or row['cleared']!=7308325 or row['flags3']&3
            or row['mask3']!=2 or row['mask5'] or not row['cleared']<row['at']<row['wrap']+cut.prior.TURN
            or row['targets']!=([10719,10731] if row['at']<BEGIN else [16803,16831])):
        raise ValueError('Different compare targets, mask or pending Timer3 flags')


def dispatch(row,i):
    at = cut.HEADS[i]
    if (row['at']!=at or (row['pc'],row['sp'],row['memory'])!=cut.PINS[at]
            or row['pc']!=0x36304 or row['sp']!=8687 or row['irq'] or not row['enabled']
            or row['skip'] or row['fifo'] or row['reads']!=row['received']
            or row['queue'][-1]<=0 or not row['drive'].endswith('00') or row['tool']!=0x2a1
            or row['temperature']!=[190.,210.] or row['bed']!=dict(channel=1,target=0,request=0)):
        raise ValueError('Different dispatcher state')
    timer(row)
    events = pressure(row,END)
    assert events==([28934,29130] if i==0 else [29130])
    return events


def guards(previous,row):
    """Retain the old deadlines even if updates at the temperature tick are delayed."""
    until = END+lease.t.B_MAX
    result = []
    for key,start,word in zip(('timer3','timer5'),lease.prior.START,row['targets'],strict=True):
        old = previous[key]
        if (previous['at']!=lease.AT or previous['through']<BEGIN
                or old!=lease.deadline(start,lease.AT,previous['through'],old['target'])):
            raise ValueError('Unverified previous guard')
        extended = lease.deadline(start,lease.AT,until,old['target'])
        base = old['wrap']
        a,b = [(at-base)//lease.prior.DIV for at in (AT,until)]
        target = lease.lift(a,word)
        guard = base+(target-4)*lease.prior.DIV
        if not (0<a<b<target<lease.MOD and target>=old['target'] and guard>until):
            raise ValueError('Compare before the end of the interval')
        result.append(dict(old=extended['guard'],target=word,guard=guard,
                           remaining=[target-a,target-b],nextWrap=base+cut.prior.TURN))
    return dict(through=until,timer3=result[0],timer5=result[1])


def run(*files):
    if not __debug__:
        raise ValueError('Enable assertions')
    base,limits,states,span = [cut.p.fg.s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(PINS.items(),files,strict=True)]
    assert base['prior']['LATELEASE']==PINS['LATELEASE'] and base['prior']['NEXTCUT']==states['prior']
    assert base['through']+1==span['nextB']==BEGIN and base['cleared']==7308325
    assert span['observed']==[1672,8327530,8438956] and span['observed'][1]+1919<BEGIN
    assert base['eInhibit']==0 and base['arbitraryExtra']==6
    assert tuple(base['narrow'])==cut.p.fg.fg.prior.CURVE
    a,b = states['dispatchers']
    events = dispatch(a,0)
    dispatch(b,1)
    assert prior.window(a['at'],BEGIN-1)==1 and a['counter']==226
    assert BEGIN<AT<span['observed'][-1] and b['counter']==9 and b['reads']==1740
    assert cut.p.r.j.v.tick.EVERY==391 and cut.p.r.j.v.FRAME==640
    proof = guards(limits['cuts'][-1],b)
    assert proof['timer3']['nextWrap']==24074778
    packets = []
    for packet,row in enumerate(states['extra'],91):
        timer(row)
        assert row['packet']==packet and row['reads']==68+22*(packet-15)
        assert row['at']<row['firstByte'] and row['ticks']==row['samples']==0
        stop = row['firstByte']+21*640+1919
        assert window(row['at'],stop)==0 and stop<date(29130)
        packets.append([packet,row['step'],stop])
    assert len(packets)==7 and packets[0][2]==span['observed'][-1]+21*640+1919
    return dict(build=2995,conditional=True,physicalAcceptance=False,releaseProof=False,
                prior=PINS,begin=BEGIN,through=END,intervals=INTERVALS,packets=packets,
                posts=[[k,date(k)] for k in events],guards=proof,narrow=base['narrow'],
                eInhibit=0,bedOff=base['bedOff'],thermal=base['thermal'],arbitraryExtra=6)


if __name__=='__main__':
    print('WAIT_RXHIGHFG',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
