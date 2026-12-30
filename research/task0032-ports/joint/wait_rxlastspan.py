"""X44 #2995. Last three common windows and distinct next arrivals after N237."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullspan as full, wait_rxlastfg as fg, wait_rxn16review as review

prior,v=full.prior,full.prior.v
grid,x=fg.cut.grid,fg.cut.motion
PINS={
    'FLOWSPAN':'a054adb6d20b7bdae160aac9625439f3543ff088ed55d941459beedc56463521',
    'LASTCUT':fg.PINS['LASTCUT'],
    'LASTX':'b081aad36564897f904005a7113d1615f24e517b15dc14804461dc344481b2c5',
    'LASTGRID':fg.PINS['LASTGRID'],
    'LASTFG':'581376c0daa320836853ec1865bf8224afead9cce2d8fd8ce0a143ffc03a9644',
    'BRAKETX':prior.PINS['BRAKETX'],
}
PAIRS={235:(32476,8748,270),237:(32520,8759,270)}


def boundary(end,starts):
    if (end!=grid.TIMES[-1]+21*v.FRAME or end+full.rx.p.TAIL>grid.END
            or starts!=[grid.END+1+ms*16000 for ms in (0,200,275,500)]):
        raise ValueError('Different pause boundary')
    return [[ms,start,start+v.FRAME] for ms,start in zip((0,200,275,500),starts,strict=True)]


def replay(traces,records,starts):
    if [r['packet'] for r in records]!=[235,236,237]:
        raise ValueError('Expected the last three common packets')
    rows=boundary(records[-1]['last'],starts)
    checks=[]
    for ms,start,arrival in rows:
        pin,_=v.host.actual.PINS[ms]
        data=v.host.actual.load(traces/f'pause-{ms}.json',pin)
        assert grid.prefix(data)[1]==start and data['received'][4974][0]-v.C==arrival
        test=[]
        for r in records:
            i=68+22*(r['packet']-15)
            received=data['received'][i:i+22]
            assert data['received'][i-1][0]-v.C+full.rx.p.TAIL<r['first']
            assert received[0][0]-v.C==r['first'] and received[-1][0]-v.C==r['last']
            test.append(list(review.packet(received,data['reads'][i:i+22],
                                           data['rows']['25'][i:i+22],r['byRun'])))
        checks.append(test)
    assert checks==[checks[0]]*4
    return rows,checks[0]


def run(traces,*inputs):
    pre,state,graph,cal,front,tx=prior.load(PINS,inputs)
    assert state['table']==graph['table']==x.TABLE and state['source']==graph['at']
    assert cal['through']==front['through']==grid.END and cal['first']==list(grid.TIMES)
    assert front['arbitraryExtra']==6 and front['eInhibit']==0
    assert (prior.s.TX,v.FRAME,v.RX,v.READ)==(84,640,82,33) and tx['graph']['prices']==[61,74,78,84]
    assert [full.prev.rank(k) for k in range(3)]==[1279,1919,1919]
    assert [fg.curve(row) for row in state['cuts']]==front['curves']
    assert graph['motion']==[x.bind(row) for row in state['cuts']]
    assert pre['observed']==[4840,22759254,22876310] and pre['nextB']==front['begin']
    height=full.height.check(236,state,x,inputs[len(PINS):])
    count,end=pre['observed'][:2]
    records=[]
    for n,(row,first) in enumerate(zip(state['cuts'],grid.TIMES,strict=True),235):
        result=prior.packet(row,graph,front,x,fg.cut,PAIRS)
        count,end=full.turn.m.h.review.check(n,[count,end,first],row,result)
        records.append(result)
    assert [r['booking'] for r in records if r['booking']]==list(x.BASE)
    assert count==4906 and count+68==4974
    rows,checks=replay(traces,records,cal['starts238'])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=[count,end],checks=checks,height=height,
                next238=rows,commonThrough=grid.END,possibleOverflow=[cal['tail'],cal['overflowDeadline']])


if __name__=='__main__':
    print('WAIT_RXLASTSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
