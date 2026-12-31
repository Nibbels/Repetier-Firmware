"""One buffered X44 #2995 server sequence with both model heater channels enabled."""
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_bed as heat,solo_host_avr as host
from solo_endpoint_binary import Stream,encoded


class Heated(heat.Bed,host.Run):
    def __init__(self,*args):
        # Keep the ACK-driven Stream startup and contour observers. Replace
        # only the preliminary poll with M140. All four server polls remain.
        Stream.__init__(self,*args)
        batches=self.batches
        batches[1]=batches[1].replace(b'M105\n',b'M140 S60\n')
        heat.Bed.configure(self)
        self.batches=batches
        self.next_disp=[1,7,0]
        host.Run.configure(self,'buffer')
        self.packets.append(encoded(struct.pack('<HHBi',0x483,232,140,0)))
        self.next_disp[-1]+=1

    def send(self):
        if self.idx<2:
            return heat.Print.send(self)
        assert self.idx==2 and not self.host and not self.fifo
        assert self.xyz==[1432,0,256] and not self.nete
        assert self.mem[0x71]==6 and self.x4 and self.x10
        self.snapshot()
        self.idx+=1
        self.queue(self.cy+10000)

    def record(self,ee):
        assert len(self.acked)==len(self.sent)==len(self.packets)==218
        assert len(self.commands)==self.next_disp[-1]==225 and not self.retry
        trace=heat.Print.record(self,ee)
        trace.update(mode='heated-buffer',x10=self.x10,bedGrants=self.bedgrants,
                     controllers=self.controllers,offers=self.offers,temperatures=self.temps,
                     txSelections=self.txs,packets=self.sent,acks=self.acked,depth=self.depth_max,
                     book=self.eBook,retired=self.retired)
        return trace


if __name__=='__main__':
    heat.bank.launch(*(Path(a).resolve() for a in sys.argv[1:]),Heated)
