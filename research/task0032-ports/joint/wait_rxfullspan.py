"""X44 #2995. Joint deadlines at full queue depth, with X5203 inside N185."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailspan as prior, wait_rxfullfg as fg, wait_rxfullz as height

turn,rx,step,prev=prior.turn,prior.rx,prior.step,prior.prev
x=fg.cut.motion
PINS={
    'NEXTTAILSPAN':'ce3077cf11e67c2b951e8933c9fa9b63c4be03b225821494564ef06fb8f80be3',
    'FULLCUT':fg.PINS['FULLCUT'],
    'FULLX':'ce2d091216bb28fbf6403fa3f996fb84acf01711bc54cfa19eba8a4304f20151',
    'FULLGRID':fg.PINS['FULLGRID'],
    'FULLFG':'cdb260c911821c7f02ce4688c878855d3fd14250defba0d5191935bd0696eaa5',
    'BRAKETX':prior.PINS['BRAKETX'],
}


class Correction:
    """Only for a single step bracketed by height.check on the same reports."""
    def __init__(self,model,owner):
        self.model=model
        self.owner=owner
        self.WINDOWS,self.BASE=model.WINDOWS,model.BASE
        self.bind,self.period=model.bind,model.period

    def name(self,k,d):
        return self.model.name(k,d,k==self.owner)


def local(row,profile,model,foreground):
    n=row['packet']
    first=row['firstByte']
    last=prev.hot.last(first)
    stop=last+rx.p.TAIL
    i=n-min(model.WINDOWS)
    assert profile['packets'][i]==[n,row['step'],stop] and first==foreground.grid.TIMES[i]
    assert profile['curves'][i] in ('narrow','bedOff','thermal')
    return first,last,foreground.grid.calendar(row['at'],stop),profile[profile['curves'][i]]


def packet(row,graph,profile,model,foreground,pairs):
    if row['packet']!=185:
        return prior.packet(row,graph,profile,model,foreground,pairs)
    first,last,calendar,front=local(row,profile,model,foreground)
    owner=height.POINTS[185][2]
    paths,clock=turn.motion(row,graph,front,calendar,Correction(model,owner))
    assert set(paths)=={'round','zKeepOld','zKeepNew'}
    assert graph['guard']['memory']==row['memory'] and graph['guard']['age']==1477940
    result=prior.late_pair(first,calendar,clock,pair=(8427,14248,31192,270,owner,339))
    return dict(packet=185,first=first,last=last,stopX=model.WINDOWS[185][1],
                booking=clock['booking'],clock=clock,**result)


def run(traces,*inputs):
    reports=prior.load(PINS,inputs)
    state=reports[1]
    assert [fg.curve(row) for row in state['cuts']]==reports[4]['curves']
    proof=height.check(185,state,x,inputs[len(PINS):])
    return prior.batch(traces,reports,x,fg,{},[3542,16386129,16497559],17986252,proof,reader=packet)


if __name__=='__main__':
    print('WAIT_RXFULLSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
