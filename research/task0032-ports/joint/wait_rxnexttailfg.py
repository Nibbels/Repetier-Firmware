"""X44 #2995. Account for the pending feature bit at N168 from the earlier idle head."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnexttailcut as cut, wait_rxtailfg as prior, wait_rxturnfg as base

grid,date = cut.grid,cut.date
BEGIN,MID,END = date(30498),date(30694),date(30889)-1
AT,RESUME = cut.HEADS
INTERVALS = ((AT,END),)
PINS = {
    'TAILFG':'1494aba6b99fad2c343082500925a586896daf52827adda760104cbeb14b54f7',
    'TAILCUT':cut.INPUTS['TAILCUT'],
    'NEXTTAILGRID':cut.INPUTS['NEXTTAILGRID'],
    'NEXTTAILCUT':'9a43da3bf57b04c74c435afc4e004d8cc4629ea1f01530ab8888711774b6e29c',
}


def pressure(row,last):
    if (type(last) is not int or not prior.RESUME<=row['at']<=last<=END
            or row['ticks'] or row['high']!=128 or row['unused']
            or type(row['samples']) is not int or not 0<=row['samples']<=2):
        raise ValueError('Unbound feature count')
    n = 30498+(row['at']-BEGIN)//4096
    if row['counter']!=n%391 or not date(n)<=row['at']<date(n+1)==row['nextB']:
        raise ValueError('Different Timer0 epoch')
    posts = [k for k in range(n+1,30889) if k%391 in (0,196) and date(k)<=last]
    if row['samples']+len(posts)>=3:
        raise ValueError('Possible third pressure sample')
    return posts


def window(start,stop):
    if type(start) is not int or type(stop) is not int or not AT<=start<=stop<=END:
        raise ValueError('Possible temperature work')
    return 0


def curve(row,head):
    packet,at = row['packet'],row['at']
    if (type(packet) is not int or not 159<=packet<=175 or at!=cut.CUTS[packet-159]
            or row['firstByte']!=cut.FIRST[packet-159] or not at<row['firstByte']
            or row['targets']!=list(cut.TARGETS) or row['samples']!=0
            or row['ticks']!=256*int(packet==168)):
        raise ValueError('Different packet or feature count')
    last = row['firstByte']+cut.turn.TAIL
    window(at,last)
    if packet==168:
        if (head['at']!=AT or pressure(head,last)!=[30694] or not MID<at<last<RESUME
                or row['counter']!=196 or row['nextB']!=date(30695)):
            raise ValueError('Unbound pending feature')
    elif pressure(row,last):
        raise ValueError('Unexpected packet event')
    return 'narrow'


def run(*files):
    if not __debug__:
        raise ValueError('Enable assertions')
    previous,old,clock,states = [cut.p.fg.s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(PINS.items(),files,strict=True)]
    assert previous['prior']['TAILCUT']==states['prior']['TAILCUT']==PINS['TAILCUT']
    assert states['prior']['NEXTTAILGRID']==PINS['NEXTTAILGRID']
    assert previous['through']+1==BEGIN and clock['through']==grid.END==END
    assert previous['eInhibit']==0 and previous['arbitraryExtra']==6
    assert tuple(previous['narrow'])==cut.p.fg.fg.prior.CURVE
    assert cut.p.r.j.v.tick.EVERY==391 and cut.p.r.j.v.FRAME==640
    earlier = old['dispatchers'][-1]
    assert earlier['at']==prior.RESUME and pressure(earlier,END)==[30498,30694]
    a,b = states['dispatchers']
    for i,head in enumerate((a,b)):
        at = cut.HEADS[i]
        assert head['at']==at and head['counter']==(at-BEGIN)//4096
        cut.turn.dispatcher(head,cut.PINS[at],0,cut.TARGETS,3236+220*i)
        assert pressure(head,END)==([] if i else [30694])
    assert states['ticks'][0][-1]<states['grants'][0][0]<AT
    assert states['ticks'][1][0]==MID<states['ticks'][1][-1]<cut.CUTS[9]
    proof = base.guards(clock['guard'],AT,END+grid.t.B_MAX,a['targets'])
    assert proof['timer3']['nextWrap']==24074778 and proof['timer5']['nextWrap']==24082458
    packets = []
    for packet,row in enumerate(states['cuts'],159):
        stop = row['firstByte']+cut.turn.TAIL
        assert curve(row,a)=='narrow'
        assert row['reads']==68+22*(packet-15) and row['packet']==packet
        packets.append([packet,row['step'],stop])
    assert len(packets)==17 and packets[8][-1]<MID<packets[9][-1]<RESUME
    return dict(build=2995,conditional=True,physicalAcceptance=False,releaseProof=False,
                prior=PINS,begin=BEGIN,through=END,intervals=INTERVALS,packets=packets,
                posts=[[k,date(k)] for k in cut.TICKS],guards=proof,narrow=previous['narrow'],
                eInhibit=0,bedOff=previous['bedOff'],thermal=previous['thermal'],arbitraryExtra=6,
                curves=[curve(row,a) for row in states['cuts']])


if __name__=='__main__':
    print('WAIT_RXNEXTTAILFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
