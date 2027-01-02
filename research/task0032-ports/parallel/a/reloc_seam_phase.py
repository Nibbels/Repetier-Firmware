"""X44 V1 with fan. Fork at the CPU boundary before N58, one byte-time."""
from contextlib import ExitStack
from pathlib import Path
import sys
from unittest.mock import patch
from reloc_fan_seam import Probe,Print,cc

START=144056501
class Phase(Probe):
    seam_trial=None
    def boundary(self,pc):
        if self.cy<START:
            return cc.c.Refill.boundary(self,pc)
        if self.seam_trial is None:
            if self.adc.locked or self.irq:
                return cc.c.Refill.boundary(self,pc)
            print('BEFORE',self.cy,pc,self.hold,self.retired[-1],len(self.pwm),flush=True)
            from reloc_seam_body import sweep
            sweep(self,pc)
            raise cc.c.pair.Finished
        action=cc.c.Refill.boundary(self,pc)
        if not action:self.seam_tap(self,pc)
        return action

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Phase):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
