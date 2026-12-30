"""X44 #2995. Joint deadlines through the accelerating join and the X6004 Z pulse."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullspan as full, wait_rxrunfg as fg

prior,height=full.prior,full.height

turn,rx,step,prev=prior.turn,prior.rx,prior.step,prior.prev
x=fg.cut.motion
PINS={
    'RISESPAN':'95d828cb9190707f2ce93475f265a47411553c8c8af92c73ca5e1c2ea72ea138',
    'RUNCUT':fg.PINS['RUNCUT'],
    'RUNX':'22ccdc985e202c189c9dd00a39ab27341370154ff593a8c2a9b878fdfe6cd532',
    'RUNGRID':fg.PINS['RUNGRID'],
    'RUNFG':'662cd8a58c2d3781782d328b6a6cc2361712051e4951d5289a359ee1e3992be6',
    'BRAKETX':prior.PINS['BRAKETX'],
}
PAIRS={205:(31728,8561,270)}


def remaining(first,calendar,clock):
    """Use the full service calculation before discarding an earlier overflow."""
    b,o=calendar
    delay=clock['service']['overflow']
    if (len(o)!=2 or o[1][1]-o[0][1]!=16384 or delay<=0 or
            not o[0][1]+delay<first<=o[1][1] or o[0][2]>85):
        raise ValueError('Possible active overflow')
    return b,o[1:]


def packet(row,graph,profile,model,foreground,pairs):
    if row['packet']!=211:
        return prior.packet(row,graph,profile,model,foreground,pairs)
    first,last,calendar,front=full.local(row,profile,model,foreground)
    owner=height.POINTS[211][2]
    paths,clock=turn.motion(row,graph,front,calendar,full.Correction(model,owner))
    assert set(paths)=={'plain','round','zRoundJoin','keepOld','keepNew'}
    assert graph['guard']['memory']==row['memory'] and graph['guard']['age']==1486526
    result=prior.late_pair(first,remaining(first,calendar,clock),clock,
                           pair=(8599,14589,31880,270,6005,339))
    return dict(packet=211,first=first,last=last,stopX=model.WINDOWS[211][1],
                booking=clock['booking'],clock=clock,**result)


def run(traces,*inputs):
    reports=prior.load(PINS,inputs)
    state=reports[1]
    assert [fg.curve(row) for row in state['cuts']]==reports[4]['curves']
    proof=height.check(211,state,x,inputs[len(PINS):])
    return prior.batch(traces,reports,x,fg.cut,PAIRS,[4136,19500787,19587755],21314495,proof,reader=packet)


if __name__=='__main__':
    print('WAIT_RXRUNSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
