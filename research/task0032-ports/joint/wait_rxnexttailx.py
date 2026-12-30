"""X44 #2995. Reuse TAILX across the 5196, 5229 and 5105 step rates."""
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailx as prior

h,D=prior.h,prior.D
AT=14735289
TABLE='3a87d017c0e75a104f0145e9db063336ac8ac8aec7bf609f249390291f8473d3'
RING=range(116,133)
DE=(4,3,4,3,3,4,3,4,4,3,4,3,4,3,3,4,3)
DX=tuple(30+(n%2 if n<=118 else 1-n%2) for n in range(116,134))
RATES=(5196,)*5+(5229,)*7+(5105,)*6
WINDOWS={159:(4509,4514),160:(4532,4537),161:(4556,4560),162:(4578,4582),
         163:(4597,4602),164:(4617,4622),165:(4639,4644),166:(4658,4662),
         167:(4678,4683),168:(4701,4706),169:(4721,4725),170:(4745,4750),
         171:(4776,4781),172:(4806,4811),173:(4844,4849),174:(4867,4872),
         175:(4897,4902)}


section=prior.Section(RING,4482,DX,DE,RATES,4484,prior.credit(4484),WINDOWS,((159,-2),(173,-3)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,name,rounded=section.period,section.name,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic

PINS={'TAILX':'c3880c1fd57584e4fe941a63da1e0cf79bf73cfc7dff3e71455b4da60292131e',
      'TAILCUT':'6a59cad5318afa90a4ef632d22b9f6392d8c4f9c7bf07bfb441d550b25bf3a9c'}


def observe(args,save,times,stop):
    from joint import wait_rxtailcut as cut
    assert times=={AT} and stop==AT+1
    return cut.observe(args,save,{AT:prior},14833753)


def run(root,archive,sources,*inputs):
    assert all(plan(n)==prior.plan(n) for n in range(116,127))
    assert energy(4634)-energy(4633)==344025 and section.delay(4633)==3070
    assert energy(4843)-energy(4844)==367136
    assert all(credit(k)[:2]==(12,0) for k in range(4484,max(STEPS)+1))
    return section.run(root,archive,sources,inputs,PINS,AT,TABLE,prior,observe)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXNEXTTAILX',json.dumps(run(*args),sort_keys=True))
