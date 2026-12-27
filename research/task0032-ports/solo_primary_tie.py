"""Both orders of one simultaneous T0 event and clear in the split XY probe."""
from unittest.mock import patch
from solo_group_tie import Tie, Stop
from solo_primary_run import IMAGES, group


class Split(Tie):
    at_clock=121559921
    first_pc,change_pc,last_pc=0x2d4a2,0x2d4fc,0x2d500
    send=group.Group.send

    def record(self,bank):
        if self.case=='split':
            return super().record(bank)
        assert not self.shadow and self.tie_info is None
        return Stop.record(self,bank)


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{'prefix':IMAGES['prefix'][0]}):
        assert group.identify(root)=='prefix'
        group.run(Split,args,root,target)
