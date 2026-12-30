"""X44 #2995. B30107 in N139 and the third possible pressure sample at B30303."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailcut as cut, wait_rxslowfg as prior

grid,date = cut.grid,cut.date
BEGIN,MID,END = date(30107),date(30303),date(30498)-1
AT,RESUME = cut.HEADS
INTERVALS = ((AT,MID-1),(RESUME,END))
PINS = {
    'SLOWFG':grid.PINS['SLOWFG'],
    'SLOWCUT':cut.INPUTS['SLOWCUT'],
    'TAILGRID':cut.INPUTS['TAILGRID'],
    'TAILCUT':'6a59cad5318afa90a4ef632d22b9f6392d8c4f9c7bf07bfb441d550b25bf3a9c',
}


def pressure(row,last):
    if (type(last) is not int or not prior.AT<=row['at']<=last<=END
            or row['ticks'] or row['high']!=128 or row['unused']
            or type(row['samples']) is not int or not 0<=row['samples']<=2):
        raise ValueError('Unbound feature count')
    n = 30107+(row['at']-BEGIN)//4096
    if row['counter']!=n%391 or not date(n)<=row['at']<date(n+1)==row['nextB']:
        raise ValueError('Different Timer0 epoch')
    posts = [k for k in range(n+1,30498) if k%391 in (0,196) and date(k)<=last]
    if row['samples']+len(posts)>=3:
        raise ValueError('Possible third pressure sample')
    return posts


def window(start,stop):
    if type(start) is int and type(stop) is int:
        for i,(lo,hi) in enumerate(INTERVALS):
            if lo<=start<=stop<=hi:
                return i
    raise ValueError('Possible temperature or pressure decision')


def curve(row):
    packet,at = row['packet'],row['at']
    if (type(packet) is not int or not 139<=packet<=158 or at!=cut.CUTS[packet-139]
            or row['firstByte']!=cut.FIRST[packet-139] or not at<row['firstByte']
            or row['bed']!=dict(channel=1,target=0,request=0)):
        raise ValueError('Different packet or bed control')
    last = row['firstByte']+cut.turn.TAIL
    if packet==139:
        if prior.window(at,BEGIN-1)!=0 or pressure(row,last)!=[30107]:
            raise ValueError('Expected one in-packet temperature event')
        if row['nextB']!=BEGIN or row['targets']!=list(cut.prior.TARGETS):
            raise ValueError('Different opening at B30107')
        return 'bedOff'
    i = window(at,last)
    if row['targets']!=list(cut.TARGETS) or row['samples']!=2-2*i or pressure(row,last):
        raise ValueError('Unexpected packet event')
    return 'narrow'


def run(*files):
    if not __debug__:
        raise ValueError('Enable assertions')
    base,old,clock,states = [cut.p.fg.s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(PINS.items(),files,strict=True)]
    assert base['prior']['SLOWCUT']==states['prior']['SLOWCUT']==PINS['SLOWCUT']
    assert states['prior']['TAILGRID']==PINS['TAILGRID']
    assert base['through']+1==BEGIN and clock['through']==grid.END==END
    assert base['eInhibit']==0 and base['arbitraryExtra']==6
    assert tuple(base['narrow'])==cut.p.fg.fg.prior.CURVE
    assert tuple(base['bedOff'])==cut.p.fg.fg.front.CURVES['bedOff']
    assert cut.p.r.j.v.tick.EVERY==391 and cut.p.r.j.v.FRAME==640
    earlier = old['dispatchers'][-1]
    assert earlier['at']==prior.cut.HEADS[-1] and pressure(earlier,MID-1)==[30107]
    a,b = states['dispatchers']
    for i,head in enumerate((a,b)):
        at = cut.HEADS[i]
        assert head['at']==at and head['counter']==(at-BEGIN)//4096
        cut.turn.dispatcher(head,cut.PINS[at],2-2*i,cut.TARGETS,2818+198*i)
        assert not pressure(head,INTERVALS[i][1])
    assert states['ticks'][0][-1]<states['grants'][0][0]<AT
    assert states['ticks'][1][0]==MID<states['ticks'][1][-1]<b['at']
    proof = prior.prior.guards(clock['guard'],AT,END+grid.t.B_MAX,a['targets'])
    assert proof['timer3']['nextWrap']==24074778 and proof['timer5']['nextWrap']==24082458
    packets = []
    for packet,row in enumerate(states['cuts'],139):
        stop = row['firstByte']+cut.turn.TAIL
        assert curve(row)==('bedOff' if packet==139 else 'narrow')
        assert row['reads']==68+22*(packet-15) and row['packet']==packet
        packets.append([packet,row['step'],stop])
    assert len(packets)==20 and packets[0][-1]<AT and packets[9][-1]<MID
    return dict(build=2995,conditional=True,physicalAcceptance=False,releaseProof=False,
                prior=PINS,begin=BEGIN,through=END,intervals=INTERVALS,packets=packets,
                posts=[[k,date(k)] for k in cut.TICKS],guards=proof,narrow=base['narrow'],
                eInhibit=0,bedOff=base['bedOff'],thermal=base['thermal'],arbitraryExtra=6,
                curves=[curve(row) for row in states['cuts']])


if __name__=='__main__':
    print('WAIT_RXTAILFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
