"""X44 V1 with early M106, vary the real five-command burst around ADC B33248.
Same seven input paths as reloc_seam_phase. No change to firmware timers.
"""
from contextlib import ExitStack
from pathlib import Path
import sys
from unittest.mock import patch
from reloc_fan_seam import Probe,Print,cc

START=146359000

class Run(Probe):
    thermal_trial=None
    def boundary(self,pc):
        if self.cy<START:
            return cc.c.Refill.boundary(self,pc)
        if self.thermal_trial is None:
            if self.adc.locked or self.irq:
                return cc.c.Refill.boundary(self,pc)
            print('BEFORE',self.cy,pc,self.hold,self.retired[-1],len(self.pwm),flush=True)
            from reloc_thermal_body import sweep
            sweep(self,pc)
            raise cc.c.pair.Finished
        action=cc.c.Refill.boundary(self,pc)
        if not action:self.tap_thermal(self,pc)
        return action

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Run):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
