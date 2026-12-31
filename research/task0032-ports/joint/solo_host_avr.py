"""X44 #2995, model UART at 250000 baud from a server-selected command sequence."""
from pathlib import Path
from functools import partial
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_contour as contour
from joint import solo_host_frames as frames,solo_retry


class Run(contour.Run):
    def configure(self,name):
        super().configure('mesh')
        self.case=name
        self.retry=[]
        self.limit,self.packets=frames.make(name)
        self.next_disp[-1]=7+len(self.packets)

    def send(self):
        if self.idx<2:
            return super().send()
        assert self.idx==2 and not self.host and not self.fifo
        assert self.cy==contour.START and self.xyz==[1432,0,256] and not self.nete
        self.snapshot()
        self.idx+=1
        self.queue(self.cy+10000)

    def queue(self,earliest):
        # Called at startup or with the end of the last transmitted ACK plus
        # one frame. A status message without an ACK does not reach this path.
        i=len(self.sent)
        outstanding=self.packets[len(self.acked):i]
        credit=127-sum(map(len,outstanding))
        assert credit>=0 and len(outstanding)<self.limit
        while i<len(self.packets) and i-len(self.acked)<self.limit:
            packet=self.packets[i]
            if self.case=='resend' and i+15==48:
                packet=packet[:-1]+bytes([packet[-1]^1])
            if len(packet)>credit:
                break
            start=max(earliest,self.ready_next)
            self.host.extend((start+j*640,b) for j,b in enumerate(packet,1))
            self.ready_next=start+len(packet)*640
            self.sent.append((15+i,start,self.ready_next))
            i+=1
            credit-=len(packet)
        assert i>len(self.acked)


    def write(self,a,v):
        if a==0xc6 and v==10 and self.sent and self.case=='resend':
            info=solo_retry.response(self,a,v,48)
            if info is not None:
                assert not self.retry
                self.retry=info
                return
        super().write(a,v)

    def record(self,bank):
        data=super().record(bank)
        if self.case=='resend':
            assert self.retry
            data['retry']=self.retry
        return data


def run(case,target,*args):
    if not __debug__ or case not in frames.MODES or len(args)!=6 or target.exists():
        raise ValueError('Expected mode, new output path and six boot inputs with assertions')
    contour.win.simulate(*args,target,partial(Run,mode_name=case))


if __name__=='__main__':
    run(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
