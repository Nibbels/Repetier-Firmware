"""X44 #2995. Joint deadlines through N234, including two earlier overflows."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrunspan as runblock, wait_rxflowfg as fg, wait_rxrisespan as rise

prior,full=runblock.prior,runblock.full
x=fg.cut.motion
PINS={
    'RUNSPAN':'6fddd338313ab66f2ba5b526fcdbfec1d88ff5dda43854b4996a8943bf50e668',
    'FLOWCUT':fg.PINS['FLOWCUT'],
    'FLOWX':'a4ee846bf80f89b9903d6a50d8194bc3d1c7d3dc72d61acec46aa194c0855545',
    'FLOWGRID':fg.PINS['FLOWGRID'],
    'FLOWFG':'9478ad242a383ae646a6dbfa9d6f369df08a8cedbf7101c703e73cb1736153d2',
    'BRAKETX':prior.PINS['BRAKETX'],
}
PAIRS={221:(32136,8663,276),224:(32212,8682,270),225:(32240,8689,270),234:(32444,8740,270)}


def packet(row,graph,profile,model,foreground,pairs):
    n=row['packet']
    if n not in (225,233,234):
        return prior.packet(row,graph,profile,model,foreground,pairs)
    first,last,calendar,front=full.local(row,profile,model,foreground)
    paths,clock=prior.turn.motion(row,graph,front,calendar,model,retiring=n==233)
    if n==233:
        result=rise.retiring(first,calendar,clock)
    else:
        flags=runblock.remaining(first,calendar,clock)
        proof,allowed=prior.prior.triple(row,paths,flags,front,clock,model,pairs)
        result=prior.step.reads(first,flags,clock,proof,allowed)
    return dict(packet=n,first=first,last=last,stopX=model.WINDOWS[n][1],
                booking=clock['booking'],clock=clock,**result)


def run(traces,*inputs):
    reports=prior.load(PINS,inputs)
    state=reports[1]
    assert [fg.curve(row) for row in state['cuts']]==reports[4]['curves']
    proof=full.height.check(223,state,x,inputs[len(PINS):])
    return prior.batch(traces,reports,x,fg.cut,PAIRS,[4488,21173875,21314495],22876310,proof,reader=packet)


if __name__=='__main__':
    print('WAIT_RXFLOWSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
