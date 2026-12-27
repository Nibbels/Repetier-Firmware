"""Re-run the same two short streams with independent E-store observations."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
import solo_rate_run as trial
from solo_e_watch import Watch
from solo_rate_run import group, snapshot, EXTRA


class Stores(Watch):
    def __init__(self,*args,case):
        assert case=='wet'
        super().__init__(*args,ms=0)
        self.split=False

    def snapshot(self):
        super().snapshot()
        self.states[-1]['active']=self.mem[self.img.addr('Printer::movementUnlocked_')]
        self.states[-1]['loss']=self.mem[self.img.addr('UsbSerial::lossFlags_')]

    def boundary(self,pc):
        act=group.Pause.boundary(self,pc)
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert not self.adc.locked and self.before_e is not None
            alt=snapshot(self)
            alt.ms=275
            try:
                alt.run(alt.pc,30000000)
            except group.solo_route.cold_boot.Done:
                d=alt.record(alt.ee)
                (group.folder/'pause275.json').write_text(json.dumps(d,separators=(',',':'))+'\n')
            else:
                raise AssertionError('unfinished split')
        return act


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in EXTRA.items()}):
        name=group.identify(root)
        assert name in EXTRA
        with patch.object(trial,'name',name,create=True),patch.object(group.joint_auto,'sram',trial.layout):
            group.run(Stores,args,root,target)
