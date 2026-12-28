"""Regular inventory and separate Timer0 lower bounds. No admission override."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
import edge_floor as edge
from solo_cruise_inventory import Local, BOARD
from solo_due_run import group, IMAGES


def check(checkout,folder):
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    tools=checkout/'tools'
    for tool,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('timer1_own_budget.py','f4785fd3cb09f904703c13c883d4e7d8533a965c50b0b3e091d88c064ef9ba3a'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/tool).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    z=Local(folder)
    elf=z.read(BOARD+'/build/Repetier.ino.elf')
    _,size,digest=IMAGES[name]
    assert sha256(elf[148:148+size]).hexdigest()==digest
    try:
        regular=irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    except AssertionError as error:
        assert name!='due' and 'queuedOnRamp=false' in str(error),error
        print(name,'regular inventory rejected',str(error)[:250],flush=True)
    else:
        t=regular[17]
        assert name=='due' and t['states']==38224
        assert t['conditionalOwnCpuBudget']['closedConditionalGraph']
        assert t['conditionalOwnCpuBudget']['pathBudget']['closedConditionalPaths']
        print(name,'regular conditional inventory passed',t['states'],flush=True)

    timer0(irq,z,name,0xda44,0xe14a)


def timer0(irq,z,name,step,scan):
    # Separately observe the Timer0 graphs. Never use this for acceptance.
    states={21:224,22:17013,23:45}
    minima={}
    def observe(g,ins):
        for v,count in states.items():
            if len(g)!=count or v in minima:
                continue
            start,=(u for u in g if not g.in_degree(u))
            assert ins[4*v][1]=='jmp' and irq['target'](ins[4*v][2])==start[0]
            def shortest(a,b=None):
                dist=edge.distances(g,ins,[n for n in g if n[0]==a],{})
                if b is None:
                    return min(t+5 for n,t in dist.items() if ins[n[0]][1]=='reti')
                return min(t for n,t in dist.items() if n[0]==b)
            def through(pc):
                return 8+shortest(start[0],pc)+shortest(pc)
            if v==21:
                assert ins[step][1]=='sbi'
                minima[v]=through(step)
            elif v==22:
                minima[v]=(8+shortest(start[0]),through(scan))
            else:
                minima[v]=8+shortest(start[0])
        return irq['admission_blocked_states'](g,ins)

    with patch.dict(irq['inventory'].__globals__,admission_blocked_states=observe):
        timers=irq['inventory'](z,BOARD,constant_pwm=True)
    assert all(timers[v]['states']==size for v,size in states.items())
    pwm=timers[22]['eventCostDiagnostic']
    assert pwm['eventSites']['keyScan']==hex(scan)
    assert pwm['phaseAndRearmDiagnostic']['counterKeyTest']==hex(scan-4)
    assert minima=={21:195,22:(232,301),23:80},minima
    print(name,'Timer0 minima only',minima,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checker at 22defc36 and one local image')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
