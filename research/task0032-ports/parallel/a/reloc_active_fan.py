"""X44 V1. Repeat N58=146449280, delay only the credited N88.
Use the seven arguments of reloc_thermal_fan with a fresh directory.
Append --heater for the second pass with N88 inside the regulator.
"""
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import sys
from reloc_fan_seam import Probe,Print,cc

START=146449280
ORIGINAL=148019629
HOLD=148200000

class Active(Probe):
    trial=None
    heater=False
    def queue(self,earliest):
        if len(self.sent)==73:
            assert self.acked[-1]==(83,ORIGINAL-640) and earliest==ORIGINAL and not self.host
            earliest=HOLD
        super().queue(earliest)

    def boundary(self,pc):
        if self.cy>=143800000 and self.profile=='pause':
            assert self.cy==143800001 and len(self.sent)==48
            self.profile=str(START)
            self.retime(START)
        if self.cy>=148040000 and self.trial is None and not self.irq and not self.adc.locked:
            print('BRANCH',self.cy,pc,self.sent[-1],len(self.host),self.acked[-1],flush=True)
            from reloc_active_body import sweep
            sweep(self,pc,self.heater)
            raise cc.c.pair.Finished
        action=cc.c.Refill.boundary(self,pc)
        if self.trial is not None and not action:self.tap(self,pc)
        return action

if __name__=='__main__':
    if sys.argv[-1:]==['--heater']:
        sys.argv.pop()
        Active.heater=True
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Active):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
