"""Recompute the conditional X44 heater and COMPB prices on the current images."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

from joint import grant_clock, pwmprice
from parallel.d import current, first_e, first_e_arm, irq_current, phase


# Channel restrictions from joint/wait_hotonly.
CHANNEL = {0xd254:0xd266,0xe4ea:0xe520}
NO_BED = {0xdbfa:0xdc1c}
FIRST_GRANT = {0xdbd8:0xdbf4,0xe4dc:0xe4e0,0xe528:0xe52c}
def channel(ins,irq):
    def op(pc):
        name,args = grant_clock.late.op(ins,pc)
        return name,', '.join(a.strip() for a in args.split(','))
    assert [op(p) for p in (0xe404,0xe4c6,0xe4dc,0xe4de,0xe514,0xe516,0xe536,0xe538)]==[
        ('mov','r17, r24'),('mov','r24, r17'),('cpse','r9, r1'),('rjmp','.+52'),
        ('movw','r22, r14'),('call','0xd252'),('mov','r24, r17'),('call','0xd252')]
    assert [op(p) for p in (0xe4c8,0xe4ca,0xe4cc,0xe4ce,0xe4d0,0xe4d2,0xe4d4,0xe4d8,0xe528)]==[
        ('ldi','r25, 0x00'),('movw','r30, r24'),('subi','r30, 0x14'),('sbci','r31, 0xf8'),
        ('movw','r12, r30'),('ld','r9, z'),('lds','r14, 0x0094'),('lds','r15, 0x0095'),('cpse','r9, r1')]
    assert op(0xdbd2)==('lds','r25, 0x07ec') and op(0xdbd6)==('and','r25, r25')
    assert op(0xdbd8)[0]=='breq' and irq['target'](ins[0xdbd8][2])==0xdbf4
    assert [op(p) for p in (0xdbf4,0xdbf8,0xd252,0xe4e8)]==[
        ('lds','r25, 0x07ed'),('and','r25, r25'),('and','r24, r24'),('and','r17, r17')]
    for pc,dest in (CHANNEL|NO_BED).items():
        assert op(pc)[0]=='breq' and irq['target'](ins[pc][2])==dest
    def cost(extra):
        return grant_clock.price(ins,irq,grant_clock.SNAPS[0]|extra)
    values = [cost(extra) for extra in ({},CHANNEL,NO_BED,CHANNEL|NO_BED)]
    assert values==[394,381,381,368]
    values += [cost(CHANNEL|FIRST_GRANT|bed) for bed in ({},NO_BED)]
    assert values[-2:]==[334,321]
    return values


def priced(irq,path,sketch):
    grid = pwmprice.grid
    found = []

    def observe(z,p,g,root,ins,labels,cost,target):
        class Inputs:
            # Native archives contain object files and compiler inputs,
            # but no sketch sources. Bind only the three source checks
            # to the matching checkout and Arduino archive.
            def read(self,name):
                return sketch[name] if name in sketch else z.read(name)
        event = irq['event_costs'](Inputs(),p,g,root,ins,labels,cost,target)
        q = dict(eventCostDiagnostic=event)
        # Reuse the names of the old initialization stores, never move
        # any COMPB state or change any instruction or branch target.
        assert labels['main']==0x359cc-irq_current.SHIFT
        assert all(u[0]<irq_current.START for u in g)
        alias = {pc+(irq_current.SHIFT if pc>=irq_current.AFTER-irq_current.SHIFT else 0):v
                 for pc,v in ins.items()}
        assert len(ins)==len(alias)
        grid.carry.anchors(alias)
        grid.pwm(g,root,ins,target,q)
        class Measured(Exception):
            pass

        def prices(*args,stream,profile):
            table = pwmprice.linked(g,root,alias,cost,target,q,stream['sites']())
            assert pwmprice.tighten(pwmprice.timer.B[0])==first_e.PWM
            grants = grant_clock.linked(ins,irq)
            hot = channel(ins,irq)
            assert phase.ROWS['warm'][2:]==(grants[0],tuple(t-2 for t in table[0]))
            assert phase.ROWS['hot'][2]==hot[1] and phase.ROWS['newHot'][2]==hot[4]
            found.append(dict(states=len(g),grant=grants,channel=hot,pwm=table))
            raise Measured

        # Stop after the cost computation, before the unrelated
        # tick projections that require the old observer checkout.
        with patch.multiple(grid.pair.adc_phase,**grid.pair.joint_timer.relocated(grid.m.SHIFT)):
            try:
                grid.pair.adc_phase.prices(prices,z,first_e.BOARD,g,root,ins,cost,target,q,{})
            except Measured:
                return event
            raise AssertionError('missing prices')

    with ZipFile(path) as z, redirect_stdout(sys.stderr), patch.dict(
            irq['inventory'].__globals__, event_costs=observe):
        report = irq['inventory'](z,first_e.BOARD,constant_pwm=True)
        assert not report[22]['interruptOpenSites']
    row, = found
    return row


def check(source,*paths):
    current.bind(paths)
    tools = Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((tools/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    sketch = {}
    with ZipFile(paths[0]) as z:
        for name in ('HAL.cpp','HotendCoolers.cpp','TemperatureAdcDomain.h'):
            key = first_e.BOARD+'/build/sketch/'+name
            sketch[key] = z.read(key)
            assert sketch[key].split(b'\n',1)[1]==(Path(source)/'Repetier'/name).read_bytes()
    a,n = [priced(irq,p,sketch) for p in paths]
    assert a==n
    return dict(sha=current.CURRENT,prices=a,conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
