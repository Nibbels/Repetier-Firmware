"""Reproduce the first rejection by the regular IRQ inventory on grouped experiments."""
from pathlib import Path
import runpy
from hashlib import sha256
import sys
from unittest.mock import patch
from solo_cruise_inventory import Local, BOARD, source_diff
from solo_rate_run import group, EXTRA


def check(root,folder):
    with patch.dict(group.HEX,{key:v[0] for key,v in EXTRA.items()}):
        name=group.identify(folder)
    assert name in ('early','pair','pairlead')
    tools=root/'tools'
    assert sha256((tools/'task0034/irq-mask-cfg.py').read_bytes()).hexdigest()=='dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56'
    sys.path[:0]=[str(tools/name) for name in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    z=Local(folder)
    try:
        irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    except AssertionError as error:
        print(name,'regular inventory rejected',str(error)[:250],flush=True)
        if name=='early':
            assert 'queuedOnRamp=false' in str(error)
        else:
            pc,call={'pair':(0x1b436,'e7 f5'),'pairlead':(0x27806,'70 e9')}[name]
            assert error.args==((BOARD,17,hex(pc),'unknown SREG restore'),)
            elf=z.read(BOARD+'/build/Repetier.ino.elf')
            assert sha256(elf[148:148+EXTRA[name][1]]).hexdigest()==EXTRA[name][2]
            # IN, STD Y+1, CLI, CALL, LDD Y+1, OUT. Identify the rejected
            # sequence only. No assumption about paths or restored state.
            pattern=bytes.fromhex('ff b7 f9 83 f8 94 0e 94 '+call+' 29 81 2f bf')
            assert elf[148+pc-12:148+pc+2]==pattern
    else:
        raise AssertionError('Expected source rejection')
    source_diff(tools,z)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checker at 22defc36 and a local experimental image')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
