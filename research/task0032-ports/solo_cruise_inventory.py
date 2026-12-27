"""Reproduce the unchanged inventory rejection and inspect subordinate CFG checks.

The rejected inventory never returns a budget. Keep it rejected. Independently
exercise the unmodified linked helpers on the graph of that rejected run.
"""
from hashlib import sha256
from pathlib import Path
import ast
import re
import runpy
import sys

BOARD='RF2000-X44'
IMAGES={
    'cruise':'768ea8e524cce8476b96a1333644cdcfa9d27913d532c548bb654f0338a2452b',
    'triple':'953fbd40e878ca1a708e5ececaaf00fc224b6576c0dd11171e45258b6a794cfe',
}


class Local:
    def __init__(self,root):
        self.root=root

    def read(self,name):
        return (self.root/name).read_bytes()



def source_diff(tools,z):
    # Enumerate ALL obsolete anchors, since inventory reports the first one.
    tree=ast.parse((tools/'task0034/timer1_own_budget.py').read_text())
    contracts,=[ast.literal_eval(a.value) for a in ast.walk(tree) if isinstance(a,ast.Assign)
                and len(a.targets)==1 and getattr(a.targets[0],'id',None)=='contracts']
    sources={k:z.read(BOARD+'/build/sketch/'+k).decode() for k in contracts}
    missing=[(k,v) for k,anchors in contracts.items() for v in anchors if v not in sources[k]]
    assert len(missing)==3 and all(k=='StepExecutor.cpp' and 'queuedOnRamp' in v for k,v in missing)
    step=sources['StepExecutor.cpp']
    assert 'queuedOnRamp' not in step
    assert len(re.findall(r'\bqueuedPhase\s*=(?!=)',step))==3
    for (_,anchor),(old,new) in zip(missing,(
            ('queuedOnRamp=false','queuedPhase=QueuedPhase::Transition'),
            ('queuedOnRamp=true','queuedPhase=QueuedPhase::Braking'),
            ('if (queuedOnRamp)','if (queuedPhase==QueuedPhase::Braking)'))):
        assert old in anchor and step.count(anchor.replace(old,new))==1
    assert step.count('if (queuedPhase!=QueuedPhase::Braking)\n'
                      '        queuedPhase=(targetRate && clock.peak==targetRate && end==targetEnergy)\n'
                      '            ? QueuedPhase::Cruise : QueuedPhase::Transition;')==1
    assert step.count('const bool reuse=queuedPhase==QueuedPhase::Cruise')==1
    assert re.search(r'^[0-9a-f]+ 00000001 b queuedPhase$',z.read(BOARD+'/symbols.txt').decode(),re.M)
    print('Exactly three retired queuedOnRamp anchors, one-byte queuedPhase',flush=True)


def check(checkout,folder):
    tools=checkout/'tools'
    for name,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('timer1_own_budget.py','f4785fd3cb09f904703c13c883d4e7d8533a965c50b0b3e091d88c064ef9ba3a'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/name).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/name) for name in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    import timer1_own_budget as own
    import timer1_path_budget as path
    for m in (own,path):
        assert Path(m.__file__).resolve()==tools/'task0034'/(m.__name__+'.py')
    z=Local(folder)
    source_diff(tools,z)
    digest=sha256(z.read(BOARD+'/build/Repetier.ino.hex')).hexdigest()
    name,=[k for k in IMAGES if IMAGES[k]==digest]
    try:
        irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    except AssertionError as error:
        assert 'queuedOnRamp=false' in str(error),str(error)
        print(name,'regular inventory rejected',str(error),flush=True)
        frame=error.__traceback__
        while frame.tb_next:
            frame=frame.tb_next
        assert frame.tb_frame.f_code.co_name=='inventory'
        state=frame.tb_frame.f_locals.copy()
    else:
        raise AssertionError('Expected source-anchor rejection')
    assert state['v']==17 and not state['budget']['closedConditionalGraph']
    target,cost=irq['target'],irq['cost']
    g,ins,labels,symbol,dump,blocked=(state[k] for k in (
        'g','ins','labels','name','dump','blocked'))
    print(name,len(g),'Timer1 states, releaseProof=False',flush=True)
    cuts,markers=own.witnesses(dump,ins,labels,symbol,target,True)
    own.completed_slot_bound(g,markers)
    cycles,used=own.bound(g,ins,cost,cuts,1)
    roles={w['role'] for w in used}
    assert {'directRetry','division16','division32','sqrt15','periodIndexShift','queuedExitShift5'} <= roles
    assert not {'gainShift6','constantDelay'} & roles
    print(name,'linked feedback witnesses and slot bound PASS',flush=True)
    paths=path.analyze(g,ins,labels,symbol,dump,cuts,cost,{'1':cycles},blocked,
                       z.read(BOARD+'/symbols.txt').decode(),unified_energy=True)
    assert paths['closedConditionalPaths']
    print(name,'linked path subcheck PASS, inventory remains rejected',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checker checkout 22defc36 and one local build folder')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
