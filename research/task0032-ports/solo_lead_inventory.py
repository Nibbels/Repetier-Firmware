"""Replay the regular linked IRQ auditor on local XY and Advance variants."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from solo_primary_run import IMAGES, group

EXPECTED={'plain':38266,'prefix':33458,'lead':38299,'both':38311}


class Local:
    def __init__(self,root):
        self.root=root

    def read(self,name):
        return (self.root/name).read_bytes()


def check(checkout,folders):
    tools=checkout/'tools'
    for name,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/name).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/name) for name in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    import timer1_path_budget
    assert Path(timer1_path_budget.__file__).resolve()==tools/'task0034/timer1_path_budget.py'
    for root in folders:
        image=root/group.joint_auto.BOARD/'build/Repetier.ino.hex'
        digest=sha256(image.read_bytes()).hexdigest()
        name,=[k for k in EXPECTED if IMAGES[k][0]==digest]
        audit=irq['inventory'](Local(root),group.joint_auto.BOARD,constant_pwm=True,timer1_budget=True)
        assert audit[17]['states']==EXPECTED[name]
        print(name,EXPECTED[name],'Timer1 states, releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit('Supply checker checkout 22defc36 and one or more local build folders')
    check(Path(sys.argv[1]).resolve(),[Path(x).resolve() for x in sys.argv[2:]])
