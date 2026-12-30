"""X44 #2995. Reopen narrow foreground windows after B28543 and after TOV3."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnextcut as cut

p = cut.p
date = p.fg.date
BEGIN,END = date(28543),date(28934)-1
INTERVALS = ((cut.HEADS[1],cut.WRAP-1),(cut.HEADS[2],END))
PINS = {
    'POSTFG':p.POSTFG,
    'NEXTCUT':'2d9da95787289c4416a18d3007bb1ed8f7a03dade47c3c487e4d040cbaeff7df',
    'LATELEASE':'d11fbaf73961d69ae4c78d0e3c8601b6c894491696b0d107d2feeae089fdd5e2',
}


def pressure(row,last):
    if (type(last) is not int or last<row['at'] or last>END
            or row['ticks'] or row['unused'] or row['high']!=128
            or type(row['samples']) is not int or not 0<=row['samples']<=2):
        raise ValueError('Expected idle feature dispatcher and bounded interval')
    i = p.r.j.v.B+(row['nextB']-p.r.j.v.BP)//p.r.j.v.poll.GRID
    if row['counter']!=i%391 or not date(i)<=row['at']<date(i+1)==row['nextB']:
        raise ValueError('Missing B epoch')
    posts = [k for k in range(i+1,28934) if k%391 in (0,196) and date(k)<=last]
    if row['samples']+len(posts)>=3:
        raise ValueError('Possible third pressure sample')
    return posts


def window(start,stop):
    if type(start) is not int or type(stop) is not int or stop<start:
        raise ValueError('Expected ordered clock bounds')
    for i,(lo,hi) in enumerate(INTERVALS):
        if lo<=start<=stop<=hi:
            return i
    raise ValueError('Temperature work or Timer3 synchronization may be pending')


def check(row,i):
    p0,sp,pin = cut.PINS[cut.HEADS[i]]
    if (row['at']!=cut.HEADS[i] or (row['pc'],row['sp'],row['memory'])!=(p0,sp,pin)
            or row['irq'] or not row['enabled'] or row['skip'] or row['fifo']
            or row['tool']!=0x2a1 or row['temperature']!=[190.,210.] or row['queue'][-1]<=0
            or not row['drive'].endswith('00') or row['bed']!=dict(channel=1,target=0,request=0)):
        raise ValueError('Missing settled, occupied dispatcher')
    cut.thermal(row)
    if i:
        lo,hi = INTERVALS[i-1]
        assert window(lo,hi)==i-1 and pressure(row,hi)==([] if i==1 else [28739])
    else:
        assert pressure(row,END)==[28543,28739]


def run(*files):
    if not __debug__:
        raise ValueError('Enable assertions')
    base,states,lease = [p.fg.s.load(k,f.read_bytes(),pin)
                        for (k,pin),f in zip(PINS.items(),files,strict=True)]
    assert states['prior']==cut.LATECUT and states['wrap']==cut.WRAP==7297562
    assert base['through']+1==BEGIN and base['eInhibit']==0
    assert p.r.j.v.tick.EVERY==391 and tuple(base['narrow'])==p.fg.fg.prior.CURVE
    a,b,c = states['dispatchers']
    for i,head in enumerate((a,b,c)):
        check(head,i)
    old,new = lease['cuts']
    assert old['through']==new['at']==b['at'] and new['memory']==b['memory']
    assert new['through']>END and new['timer3']['wrap']==cut.WRAP<new['timer5']['wrap']<c['at']
    assert b['targets']==[new[k]['target'] for k in ('timer3','timer5')]
    assert a['cleared']==b['cleared']<a['at']<BEGIN<b['at']<cut.WRAP<=c['cleared']<c['at']
    assert cut.WRAP<date(28672)<c['at']<date(28739)
    packets = []
    for row in states['cuts']+states['extra']:
        i = window(row['at'],row['firstByte'])
        assert row['cleared']==(b,c)[i]['cleared']
        packets.append([row['packet'],row['step'],i])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PINS,begin=BEGIN,through=END,posts=[[i,date(i)] for i in pressure(a,END)],
                intervals=INTERVALS,cleared=c['cleared'],packets=packets,
                eInhibit=base['eInhibit'],bedOff=base['bedOff'],thermal=base['thermal'],
                narrow=base['narrow'],arbitraryExtra=base['arbitraryExtra'])


if __name__=='__main__':
    print('WAIT_RXLATEFG',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
