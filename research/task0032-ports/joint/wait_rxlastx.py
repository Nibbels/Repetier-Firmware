"""X44 #2995. Timer1 across receive windows N235..237."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxflowx as prior, wait_rxfullx as full

h,D=full.h,full.D
AT=22741319
TABLE='1ce67045b357b47cf14a495b607618e7f9d2686f87ab3003341635e1c190bfab'
RING=range(187,194)
DE=(4,4,3,4,3,3,4)
DX=(31,30,31,30,31,30,31,30)
RATES=(6080,)*8
WINDOWS={235:(6714,6719),236:(6736,6742),237:(6766,6772)}


section=full.Ramp(RING,6645,DX,DE,RATES,6674,prior.credit(6674),WINDOWS,((235,-7),(237,-8)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,name,rounded=section.period,section.name,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic

PINS={'FLOWX':'a4ee846bf80f89b9903d6a50d8194bc3d1c7d3dc72d61acec46aa194c0855545',
      'FLOWCUT':'953616575d4371d7adf8ca998e7a0c289eca1c63a86f3d727fb0e02a1ce222b9'}


def observe(args,save):
    return full.capture.observe(args,save,{AT:prior},22859835)


def run(root,archive,sources,*inputs):
    assert all(plan(n)==prior.plan(n) for n in range(187,191))
    assert all(credit(k)[:2]==(14,0) for k in range(6674,max(STEPS)+1))
    return section.run(root,archive,sources,inputs,PINS,AT,TABLE,prior,observe)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXLASTX',json.dumps(run(*args),sort_keys=True))
