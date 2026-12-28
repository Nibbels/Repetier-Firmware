"""X44 isolated level trials using the same six #2995 Solo routes."""
import re
from unittest.mock import patch
import solo_due_run as run
import solo_group_stop
from solo_group_tie import Tie
from solo_due_run import Combined,Watch,group,trial


IMAGES={
    'levelinline': ('64dd1dee8e654b10ce053e65f249e59c4bd474bb7049398188e6a1a042398772', 247524, '395d7d6c2335b1f9e53ca85034c56dcb400c045ee83d32147344d2b1d41147c8'),
    'levelreuse': ('a8a14c5b35fb141abef52d5d7fcf410bfd186be7f33153258ea8b9f47edbf188', 247434, '634767b11fa9b1abc983cd31bc6402c03a61ef700c6d49d220de764d6650cd8e'),
}


class WetTie(Tie):
    # Coincident compare and first W1C on the 20 mm wet ramp only.
    # Require both Timer0 orders to converge while still masked.
    at_clock=119516593
    first_pc,change_pc,last_pc=0x2ed42,0x2ed9c,0x2eda0
    send=group.Group.send

    def record(self,bank):
        if self.case=='wet':
            return super().record(bank)
        assert self.case in ('dry','split') and self.shadow is self.tie_info is None
        return super(Tie,self).record(bank)


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
        assert 'queuedPhase' in symbols
        ramp=WetTie if name=='levelreuse' else solo_group_stop.Stop
        with patch.object(solo_group_stop,'Stop',ramp), \
             patch.object(run,'name','level',create=True), \
             patch.object(group.solo_route.base,'observers',run.observers), \
             patch.object(Watch,'boundary',group.Pause.boundary), \
             patch.multiple(trial,Trace=Combined,name=name,pc=pc,pauses=(275,),create=True), \
             patch.object(group.joint_auto,'sram',run.layout):
            group.run(trial.Suite,args,root,target)
