"""X44 #2995. Timer1 across receive windows N219..234."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrunx as prior, wait_rxfullx as full

h,D=full.h,full.D
AT=21160146
TABLE='c2893e0198e8978aa785ccf17146d5b4fd36c58fed4bb828cfc724f05ad4a427'
RING=range(172,191)
DE=(3,4,4,3,3,4,4,3,4,3,3,4,4,3,3,4,4,3,4)
DX=(31,30,31,30,31,30,31,30,30,31,30,31,30,31,30,31,30,31,30,31)
RATES=(6080,)*20
WINDOWS={219:(6258,6264),220:(6285,6291),221:(6310,6316),222:(6337,6342),
         223:(6364,6370),224:(6399,6404),225:(6431,6437),226:(6466,6472),
         227:(6489,6495),228:(6519,6525),229:(6549,6555),230:(6574,6579),
         231:(6599,6605),232:(6628,6633),233:(6653,6658),234:(6675,6681)}


section=full.Ramp(RING,6188,DX,DE,RATES,6213,prior.credit(6213),WINDOWS,((219,-6),(224,-7)))
BASE,JOIN,CANCEL,STEPS=section.base,section.join,(),section.steps
slot,descriptor,plan=section.slot,section.descriptor,section.plan
locate,energy,credit=section.locate,section.energy,section.credit
cadence,initial,validate_slot=section.cadence,section.initial,section.validate_slot
period,name,rounded=section.period,section.name,section.rounded
position,trajectory,bind=section.position,section.trajectory,section.bind
synthetic=section.synthetic

PINS={'RUNX':'22ccdc985e202c189c9dd00a39ab27341370154ff593a8c2a9b878fdfe6cd532',
      'RUNCUT':'c015d220b495d614c8f551134d8929a100636da9ae1b0bda49e72db3c9d9e76e'}


def observe(args,save):
    return full.capture.observe(args,save,{AT:prior},21297959)


def run(root,archive,sources,*inputs):
    assert all(plan(n)==prior.plan(n) for n in range(172,176))
    assert all(credit(k)[:2]==(14,0) for k in range(6213,max(STEPS)+1))
    return section.run(root,archive,sources,inputs,PINS,AT,TABLE,prior,observe)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXFLOWX',json.dumps(run(*args),sort_keys=True))
