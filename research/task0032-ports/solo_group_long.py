"""One 80 mm X+E sustained-load comparison at F5880. Offline only."""
import struct
from solo_endpoint_binary import encoded
from solo_group_stop import Stop, group


def packets(name):
    assert name=='wet'
    q=group.packets(name)
    q[0]=encoded(struct.pack('<HHHHfff',0x11cd,0,15,1,89.4,3.2,5880))
    return q


class Long(Stop):
    def send(self):
        if self.idx==2:
            assert not self.sent and self.before_e is None and not self.irq
            self.packets=packets(self.case)
        return group.Ramp.send(self)

    def record(self,bank):
        d=super().record(bank)
        d.update(loops=self.run_at,marks=self.marks,timer5=self.epochs[5],
                 renewals=self.renewals,progressEvents=self.t5.events[2],progressFlags=self.t5.flags,
                 lease=self.mem[0x809],adcLost=self.adc.lost_locked)
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    assert group.identify(root) in ('1a','1b','2b')
    group.run(Long,args,root,target)
