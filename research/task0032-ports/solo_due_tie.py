"""Both Timer0 orders at the single masked W1C on the 80 mm ahead run."""
from unittest.mock import patch
import solo_due_run as run
from solo_group_tie import Tie
from solo_group_long import Long
from solo_due_run import group, IMAGES


class Ahead(Tie,Long):
    at_clock=134272241
    first_pc,change_pc,last_pc=0x2ee3e,0x2ee98,0x2ee9c
    send=Long.send


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{'ahead':IMAGES['ahead'][0]}):
        assert group.identify(root)=='ahead'
        with patch.object(run,'name','ahead',create=True), patch.object(group.solo_route.base,'observers',run.observers), \
             patch.object(group.joint_auto,'sram',run.layout):
            group.run(Ahead,args,root,target)
