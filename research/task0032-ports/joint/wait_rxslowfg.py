"""X44 #2995. B29716 in N123 and settled foreground costs from N124 to N138."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowcut as cut, wait_rxturnfg as prior

grid,date = cut.grid,cut.date
BEGIN,END = date(29716),date(30107)-1
AT = cut.HEADS[0]
INTERVALS = ((AT,END),)
PINS = {
    'TURNFG':'840261586a8efb03ac4e9a85ce221a687e1d2c84b03ad2e544db62d645661dce',
    'TURNCUT':cut.INPUTS['TURNCUT'],
    'SHIFTGRID':cut.INPUTS['SHIFTGRID'],
    'SLOWCUT':'0a4a649c80237395736fc7b3bb7b3dbdfb04e80093c9406ddba47543df6aa992',
}


def pressure(row,last):
    if (type(last) is not int or not prior.RESUME<=row['at']<=last<=END
            or row['ticks'] or row['high']!=128 or row['unused']
            or type(row['samples']) is not int or not 0<=row['samples']<=2):
        raise ValueError('Unbound feature count')
    n = 29325+(row['at']-prior.BEGIN)//4096
    if row['counter']!=n%391 or not date(n)<=row['at']<date(n+1)==row['nextB']:
        raise ValueError('Different Timer0 epoch')
    posts = [k for k in range(n+1,30107) if k%391 in (0,196) and date(k)<=last]
    if row['samples']+len(posts)>=3:
        raise ValueError('Possible third pressure sample')
    return posts


def window(start,stop):
    if type(start) is not int or type(stop) is not int or not AT<=start<=stop<=END:
        raise ValueError('Temperature work possible outside the settled interval')
    return 0


def curve(row):
    packet,at = row['packet'],row['at']
    if (type(packet) is not int or not 123<=packet<=138 or at!=cut.CUTS[packet-123]
            or row['firstByte']!=cut.FIRST[packet-123] or not at<row['firstByte']
            or row['bed']!=dict(channel=1,target=0,request=0)):
        raise ValueError('Different packet or bed control')
    last = row['firstByte']+cut.prior.TAIL
    if packet==123:
        if prior.window(at,BEGIN-1)!=1 or pressure(row,last)!=[29716]:
            raise ValueError('Expected one in-packet temperature event')
        if row['nextB']!=BEGIN or row['targets']!=list(cut.prior.TARGETS):
            raise ValueError('Different opening at B29716')
        return 'bedOff'
    window(at,last)
    if row['targets']!=list(cut.TARGETS) or pressure(row,last):
        raise ValueError('Unexpected packet event')
    return 'narrow'


def run(*files):
    if not __debug__:
        raise ValueError('Enable assertions')
    base,old,clock,states = [cut.p.fg.s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(PINS.items(),files,strict=True)]
    assert base['prior']['TURNCUT']==states['prior']['TURNCUT']==PINS['TURNCUT']
    assert states['prior']['SHIFTGRID']==PINS['SHIFTGRID']
    assert base['through']+1==BEGIN and clock['through']==grid.END==END
    assert base['eInhibit']==0 and base['arbitraryExtra']==6
    assert tuple(base['narrow'])==cut.p.fg.fg.prior.CURVE
    assert tuple(base['bedOff'])==cut.p.fg.fg.front.CURVES['bedOff']
    assert cut.p.r.j.v.tick.EVERY==391 and cut.p.r.j.v.FRAME==640
    earlier = old['dispatchers'][-1]
    assert earlier['at']==prior.RESUME and pressure(earlier,END)==list(cut.TICKS)
    a,b = states['dispatchers']
    for i,head in enumerate((a,b)):
        at = cut.HEADS[i]
        assert head['at']==at and head['counter']==(at-BEGIN)//4096
        cut.prior.dispatcher(head,cut.PINS[at],i,cut.TARGETS,2466+176*i)
        assert pressure(head,END)==([29912] if i==0 else [])
    assert states['ticks'][0][-1]<states['grants'][0][0]<AT
    assert states['ticks'][1][0]==date(29912)<states['ticks'][1][-1]<b['at']
    proof = prior.guards(clock['guard'],AT,END+grid.t.B_MAX,a['targets'])
    assert proof['timer3']['nextWrap']==24074778 and proof['timer5']['nextWrap']==24082458
    packets = []
    for packet,row in enumerate(states['cuts'],123):
        stop = row['firstByte']+cut.prior.TAIL
        assert curve(row)==('bedOff' if packet==123 else 'narrow')
        assert row['reads']==68+22*(packet-15) and row['packet']==packet
        packets.append([packet,row['step'],stop])
    assert len(packets)==16 and packets[0][-1]<AT and packets[8][-1]<date(29912)
    return dict(build=2995,conditional=True,physicalAcceptance=False,releaseProof=False,
                prior=PINS,begin=BEGIN,through=END,intervals=INTERVALS,packets=packets,
                posts=[[k,date(k)] for k in cut.TICKS],guards=proof,narrow=base['narrow'],
                eInhibit=0,bedOff=base['bedOff'],thermal=base['thermal'],arbitraryExtra=6,
                curves=[curve(row) for row in states['cuts']])


if __name__=='__main__':
    print('WAIT_RXSLOWFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
