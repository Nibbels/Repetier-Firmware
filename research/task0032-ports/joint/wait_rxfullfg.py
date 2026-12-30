"""X44 #2995. Bounded foreground intervals and compare guards for full queue sections."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullcut as cut, wait_rxfullgrid as grid, wait_rxnexttailfg as prior

date = cut.date


def guards(previous,start,until,targets):
    """Compare absolute deadlines, even when the new register word wraps."""
    if previous['through']<until or len(targets)!=2:
        raise ValueError('Previous interval cannot cover renewal latency')
    result = {}
    for key,word in zip(('timer3','timer5'),targets,strict=True):
        old = previous[key]
        base = old['nextWrap']-grid.t.poll.T3
        checked = grid.checked(base,previous['at'],previous['through'],old['target'])
        updated = grid.checked(base,start,until,word)
        if old!=checked or type(word) is not int or updated['guard']<old['guard']:
            raise ValueError('Invalid or shortened compare')
        result[key] = updated|dict(old=old['guard'])
    return dict(through=until,**result)


def pressure(row,last,end):
    if (type(last) is not int or not row['at']<=last<=end or row['ticks']
            or row['high']!=128 or row['unused'] or type(row['samples']) is not int
            or not 0<=row['samples']<=2):
        raise ValueError('Unbound feature count')
    n = 30889+(row['at']-date(30889))//4096
    if row['counter']!=n%391 or not date(n)<=row['at']<date(n+1)==row['nextB']:
        raise ValueError('Different Timer0 epoch')
    posts = [k for k in range(n+1,n+392) if k%391 in (0,196) and date(k)<=last]
    if last>=date(n+392) or row['samples']+len(posts)>=3:
        raise ValueError('Possible third pressure sample')
    return posts


def intervals(block):
    first,*later = block.heads
    if block.samples[1]==2 and later:
        return ((first,date(block.ticks[1])-1),(later[0],block.grid.END))
    return ((first,block.grid.END),)


def window(start,stop,block=cut.block):
    if type(start) is int and type(stop) is int:
        for i,(lo,hi) in enumerate(intervals(block)):
            if lo<=start<=stop<=hi:
                return i
    raise ValueError('Possible temperature or pressure decision')


def curve(row,block=cut.block):
    packet,at = row['packet'],row['at']
    if type(packet) is not int or not 0<=block.position(packet)<len(block.first):
        raise ValueError('Unknown packet')
    i = block.position(packet)
    if (at!=block.cuts[i] or row['firstByte']!=block.first[i] or not at<row['firstByte']
            or row['bed']!=dict(channel=1,target=0,request=0) or row['ticks']
            or row['samples']!=block.samples[sum(at>=head for head in block.heads)]):
        raise ValueError('Different packet or foreground state')
    stop = block.first[i]+cut.turn.TAIL
    if i==0 and at<block.heads[0]:
        event = date(block.ticks[0])
        if (row['targets']!=list(block.previous.TARGETS) or row['nextB']!=date(block.ticks[0]+(at-event)//4096+1)
                or not block.first[i]<event<stop<block.heads[0]):
            raise ValueError('Expected in-packet temperature event')
        # This price also permits a third pressure sample and a positive E0 duty.
        return 'bedOff'
    window(at,stop,block)
    if row['targets']!=list(block.targets) or pressure(row,stop,block.grid.END):
        raise ValueError('Unexpected packet event')
    return 'narrow'


def check(block,pins,files):
    if not __debug__:
        raise ValueError('Enable assertions')
    previous,clock,states = [cut.p.fg.s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(pins.items(),files,strict=True)]
    begin,end = date(block.ticks[0]),block.grid.END
    assert previous['through']+1==begin and clock['through']==end
    assert states['prior']==block.inputs and states['prior'][block.name+'GRID']==pins[block.name+'GRID']
    assert previous['eInhibit']==0 and previous['arbitraryExtra']==6
    assert tuple(previous['narrow'])==cut.p.fg.fg.prior.CURVE
    assert tuple(previous['bedOff'])==cut.p.fg.fg.front.CURVES['bedOff']
    assert cut.p.r.j.v.tick.EVERY==391 and cut.p.r.j.v.FRAME==640
    heads = states['dispatchers']
    for j,(at,head) in enumerate(zip(block.heads,heads,strict=True)):
        assert head['at']==at and head['counter']==(at-begin)//4096
        assert head['samples']==block.samples[j+1] and head['targets']==list(block.targets)
        assert states['ticks'][j][0]==date(block.ticks[j])<states['ticks'][j][-1]<at
        k = window(at,at,block)
        events = pressure(head,intervals(block)[k][1],end)
        assert events==([block.ticks[1]] if len(block.ticks)==2 and not j
                        and len(intervals(block))==1 else [])
    at = block.heads[0]
    assert states['ticks'][0][-1]<block.grant<at
    proof = guards(clock['guard'],at,end+grid.t.B_MAX,heads[0]['targets'])
    assert proof['timer3']['nextWrap']==24074778 and proof['timer5']['nextWrap']==24082458
    packets = []
    for packet,row in enumerate(states['cuts'],block.initial):
        stop = row['firstByte']+cut.turn.TAIL
        assert row['reads']==68+22*(packet-15) and row['packet']==packet
        packets.append([packet,row['step'],stop])
    curves = [curve(row,block) for row in states['cuts']]
    assert len(packets)==len(block.cuts) and packets[-1][-1]<=end
    return dict(build=2995,conditional=True,physicalAcceptance=False,releaseProof=False,
                prior=pins,begin=begin,through=end,intervals=intervals(block),packets=packets,
                posts=[[k,date(k)] for k in block.ticks],guards=proof,narrow=previous['narrow'],
                eInhibit=0,bedOff=previous['bedOff'],thermal=previous['thermal'],arbitraryExtra=6,
                curves=curves)


PINS = {
    'NEXTTAILFG':grid.PINS['NEXTTAILFG'],
    'FULLGRID':cut.INPUTS['FULLGRID'],
    'FULLCUT':'139a7d8cba34dc09d898de5d910cff6b3c0847f49601c5bd8c7c9dac992b5605',
}
AT,END = cut.HEADS[0],grid.END
INTERVALS = intervals(cut.block)


def run(*files):
    return check(cut.block,PINS,files)


if __name__=='__main__':
    print('WAIT_RXFULLFG',cut.p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
