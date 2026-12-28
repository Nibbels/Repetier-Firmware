"""Follow both Timer0 orders at the single masked W1C on the branch 80 mm route."""
from unittest.mock import patch
from solo_group_tie import Tie
from solo_group_long import Long
from solo_dispatch_run import run,group,IMAGES


class Branch(Tie,Long):
    at_clock=122947761
    first_pc,change_pc,last_pc=0x2ed70,0x2edca,0x2edce
    send=Long.send


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{'branch':IMAGES['branch'][0]}):
        assert group.identify(root)=='branch'
        with patch.object(run,'name','ahead',create=True), patch.object(group.solo_route.base,'observers',run.observers), \
             patch.object(group.joint_auto,'sram',run.layout):
            group.run(Branch,args,root,target)
