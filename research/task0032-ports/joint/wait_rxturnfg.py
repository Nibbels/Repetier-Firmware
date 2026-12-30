"""X44 #2995. Bound foreground costs on both sides of the third pressure sample."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturncut as cut

grid,date = cut.grid,cut.DATE
BEGIN,MID,END = date(29325),date(29521),date(29716)-1
AT,RESUME = cut.HEADS
INTERVALS = ((AT,MID-1),(RESUME,END))
PINS = {
    'HIGHFG':cut.prior.INPUTS['HIGHFG'],
    'TURNGRID':cut.INPUTS['TURNGRID'],
    'TURNCUT':'4e4120fe4d2d524391233fae337dc551d5d1965fa1e30c274a559de6a32a349e',
}


def window(start,stop):
    if type(start) is int and type(stop) is int:
        for i,(lo,hi) in enumerate(INTERVALS):
            if lo<=start<=stop<=hi:
                return i
    raise ValueError('Possible temperature or pressure decision')


def pressure(row,last):
    i = window(row['at'],last)
    if (row['ticks'] or row['high']!=128 or row['unused']
            or type(row['samples']) is not int or row['samples']!=2-2*i):
        raise ValueError('Unbound feature count')
    n = 29325+(row['at']-BEGIN)//4096
    if row['counter']!=n%391 or not date(n)<=row['at']<date(n+1)==row['nextB']:
        raise ValueError('Different Timer0 epoch')
    posts = [k for k in range(n+1,29716) if k%391 in (0,196) and date(k)<=last]
    if row['samples']+len(posts)>=3:
        raise ValueError('Possible third pressure sample')
    return posts


def guards(previous,start,until,targets):
    """Bind the old guard first. Updated target words cannot reduce its reach."""
    if previous['through']<until or len(targets)!=2:
        raise ValueError('Previous interval cannot cover renewal latency')
    result = {}
    for key,word in zip(('timer3','timer5'),targets,strict=True):
        old = previous[key]
        base = old['nextWrap']-grid.t.poll.T3
        checked = grid.checked(base,previous['at'],previous['through'],old['target'])
        if old!=checked or type(word) is not int or word<old['target']:
            raise ValueError('Invalid or shortened compare')
        result[key] = grid.checked(base,start,until,word)|dict(old=old['guard'])
    return dict(through=until,**result)


def run(*files):
    if not __debug__:
        raise ValueError('Enable assertions')
    base,calendar,states = [cut.p.fg.s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(PINS.items(),files,strict=True)]
    assert base['through']+1==BEGIN and calendar['through']==grid.END==END
    assert states['prior']['TURNGRID']==PINS['TURNGRID']
    assert base['eInhibit']==0 and base['arbitraryExtra']==6
    assert tuple(base['narrow'])==cut.p.fg.fg.prior.CURVE
    assert cut.p.r.j.v.tick.EVERY==391 and cut.p.r.j.v.FRAME==640
    a,b = states['dispatchers']
    for i,head in enumerate((a,b)):
        at = cut.HEADS[i]
        assert head['at']==at and head['counter']==(at-BEGIN)//4096
        cut.dispatcher(head,cut.PINS[at],2-2*i,cut.TARGETS,2092+176*i)
        assert not pressure(head,INTERVALS[i][1])
    assert states['ticks'][0][-1]<states['grants'][0][0]<AT
    assert states['ticks'][1][0]==MID<states['ticks'][1][-1]<RESUME
    proof = guards(calendar['guard'],AT,END+grid.t.B_MAX,a['targets'])
    assert proof['timer3']['nextWrap']==24074778 and proof['timer5']['nextWrap']==24082458
    packets = []
    for packet,row in enumerate(states['cuts'],107):
        stop = row['firstByte']+cut.TAIL
        assert window(row['at'],stop)==int(packet>114)
        assert not pressure(row,stop) and row['targets']==a['targets']
        assert row['reads']==68+22*(packet-15) and row['packet']==packet
        packets.append([packet,row['step'],stop])
    assert len(packets)==16 and packets[7][-1]+441==MID
    return dict(build=2995,conditional=True,physicalAcceptance=False,releaseProof=False,
                prior=PINS,begin=BEGIN,through=END,intervals=INTERVALS,packets=packets,
                posts=[[k,date(k)] for k in cut.TICKS],guards=proof,narrow=base['narrow'],
                eInhibit=0,bedOff=base['bedOff'],thermal=base['thermal'],arbitraryExtra=6)


if __name__=='__main__':
    print('WAIT_RXTURNFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
