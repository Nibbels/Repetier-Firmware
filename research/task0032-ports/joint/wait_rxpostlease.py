"""X44 #2995. Extend Timer3 and Timer5 across B28152 without assuming renewal."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruiselease as prior, wait_rxjoincut as cut
from joint import wait_rxbrakegrid as grid, wait_rxrastertail as ref

PINS = {'CRUISELEASE':grid.LEASE,'JOINCUT':ref.PINS['JOINCUT']}
END = grid.END+391*grid.t.poll.GRID
TARGETS = [64264,64297]


def samples(args):
    if len(args)==2:
        mem,regs = [f.read_bytes() for f in args]
        cut.sample(cut.META,mem,regs)
        return prior.fields(mem)
    if len(args)!=6:
        raise ValueError('Expected checked memory and registers or the six simulation inputs')
    seen = []
    original = cut.sample
    def capture(meta,mem,regs):
        result = original(meta,mem,regs)
        seen.append(prior.fields(mem))
        return result
    with patch.object(cut,'sample',capture):
        cut.observe(args)
    targets, = seen
    return targets


def extend(record,until):
    at = record['at']
    targets = [record[k]['target'] for k in ('timer3','timer5')]
    assert prior.horizon(at,record['through'],targets)==[record['timer3'],record['timer5']]
    t3,t5 = prior.horizon(at,until,targets)
    return dict(at=at,through=until,last=record['last'],timer3=t3,timer5=t5)


def run(traces,progress,lease,source,*args):
    if not __debug__:
        raise ValueError('Enable assertions')
    guard,initial = [grid.base.load(k,f.read_bytes(),p)
                     for (k,p),f in zip(PINS.items(),(lease,source),strict=True)]
    assert guard['cuts'][-1]['through']==grid.END+grid.t.B_MAX
    last = min(guard['cuts'][-1][k]['guard'] for k in ('timer3','timer5'))-1
    old = extend(guard['cuts'][-1],last)
    assert old['at']==prior.cut.AT and old['timer3']['left'][-1]==5
    targets = samples(args)
    assert initial['cut']['memory']==cut.PIN and initial['cut']['at']==cut.AT
    assert targets==TARGETS and cut.AT<grid.END
    rows = []
    for ms,(pin,_) in prior.v.host.actual.PINS.items():
        data = prior.v.host.actual.load(traces/f'pause-{ms}.json',pin)
        t5 = prior.v.host.actual.load(progress/f't5-{ms}.json',prior.lease.PINS[ms])
        rows.append(prior.prefix(data,t5,cut.AT,targets))
    assert rows==[[3772234,3788183]]*4
    until = END+grid.t.B_MAX
    t3,t5 = prior.horizon(cut.AT,until,targets)
    assert t3['guard']<t5['guard'] and until<t3['guard']
    new = dict(at=cut.AT,through=until,last=rows[0],timer3=t3,timer5=t5)
    return dict(build=2995,cuts=[old,new],prior=PINS['CRUISELEASE'],
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXPOSTLEASE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
