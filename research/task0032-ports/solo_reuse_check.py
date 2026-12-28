"""Reconcile the isolated dispatch change against Solo #2995 and the six-route checks."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from solo_cruise_inventory import Local,BOARD
from solo_reuse_run import IMAGES,group
import solo_due_check as suite

SITES={
    'reuse':(0x14650,0x2aeb6),
    'reuseinline':(0x2aed2,0x14690),
}
RECORDS={
    'reuseinline':'421f97b14b792665c493a77d3eaa0f3b0f7e953feae586896b39c81581308a2f',
    'reuse':'62980a50c66c741163c9aa551b749f5a8a84a77679fe0a18707c0ef55a4b6282',
}


def inventory(checkout,folder,name):
    tools=checkout/'tools'
    for tool,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('timer1_own_budget.py','f4785fd3cb09f904703c13c883d4e7d8533a965c50b0b3e091d88c064ef9ba3a'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/tool).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    z=Local(folder)
    _,size,digest=IMAGES[name]
    assert sha256(z.read(BOARD+'/build/Repetier.ino.elf')[148:148+size]).hexdigest()==digest
    t=irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)[17]
    assert t['states']=={'reuse':38334,'reuseinline':38197}[name]
    assert t['conditionalOwnCpuBudget']['closedConditionalGraph']
    assert t['conditionalOwnCpuBudget']['pathBudget']['closedConditionalPaths']
    print(name,'regular conditional inventory passed',t['states'])


def check(objdump,folder,name,records,booking,reference):
    witness=reference/'wet.json'
    assert sha256(witness.read_bytes()).hexdigest()=='1f4444f41828cddbf0c1b59d5fd3e0e9fb08e1d6283e1f770cf89f7d6497de0d'
    def route(root):
        d=suite.checks.read(root)
        result=suite.checks.long_route(d)
        result.update(suite.checks.intervals(d,result))
        core=result['core']
        assert result['ledger']==[-2,2,21,896,906] and core['calls']==10191
        assert core['own']==result['entry']+result['tail']
        assert core['time']==core['own']+core['free']+sum(core['services'].values())
        return dict(entry=result['entry'],tail=result['tail'],own=core['own'],time=core['time'],free=core['free'])
    old=route(reference)
    assert old==dict(entry=6110968,tail=6516294,own=12627262,time=18303268,free=3929238)
    with patch.dict(suite.IMAGES,IMAGES),patch.dict(suite.SITES,SITES),patch.dict(suite.RECORDS,RECORDS):
        suite.check(objdump,folder,records,booking)
    new=route(records)
    print('DELTA',name,{k:new[k]-v for k,v in old.items()})


if __name__=='__main__':
    inv=len(sys.argv)==4 and sys.argv[1]=='--inventory'
    if not __debug__ or (not inv and len(sys.argv)!=6):
        raise SystemExit('Supply OBJDUMP build-dir completed-routes booking.json #2995-long-dir or --inventory checkout build-dir')
    first,folder,*extra=(Path(x).resolve() for x in sys.argv[2 if inv else 1:])
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    assert name in IMAGES
    (inventory if inv else check)(first,folder,name,*extra)
    print(name,'releaseProof=False')
