"""X44 #2995. Timer1 across receive windows N188..202."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullx as prior

full=prior
h,D=full.h,full.D
AT=17858917
TABLE='dbf5749a12dd4e2ec848be1fa4a8420cc9df31b4b323bbbd926abb06d2001577'
RING=range(141,160)
DE=(4,3,4,4,3,4,3,4,3,3,4,3,4,4,3,4,3,4,3)
DX=(31,30,31,30,31,30,31,30,31,30,31,30,31,30,31,30,31,30,30,31)
RATES=(5675,5797,5797,5797,5797,5797,5797,5797,5927,5927,5927,5927,5927,5927,5927,5999,5999,5999,5999,5999)
WINDOWS={188:(5302,5307),189:(5337,5343),190:(5362,5367),191:(5389,5394),
         192:(5422,5427),193:(5450,5455),194:(5480,5485),195:(5514,5519),
         196:(5543,5548),197:(5579,5584),198:(5603,5608),199:(5633,5639),
         200:(5663,5668),201:(5695,5700),202:(5728,5733)}


section=full.Ramp(RING,5243,DX,DE,RATES,5265,prior.credit(5265),WINDOWS,((188,-4),(197,-5)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,name,rounded=section.period,section.name,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic

PINS={'FULLX':'ce2d091216bb28fbf6403fa3f996fb84acf01711bc54cfa19eba8a4304f20151',
      'FULLCUT':'139a7d8cba34dc09d898de5d910cff6b3c0847f49601c5bd8c7c9dac992b5605'}


def observe(args,save):
    return full.capture.observe(args,save,{AT:prior},18093780)


def run(root,archive,sources,*inputs):
    assert all(plan(n)==prior.plan(n) for n in range(141,144))
    assert all(credit(k)[:2]==(13,0) for k in range(5265,max(STEPS)+1))
    return section.run(root,archive,sources,inputs,PINS,AT,TABLE,prior,observe)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXRISEX',json.dumps(run(*args),sort_keys=True))
