"""X44 #2995. Replay the 18 connection frames observed in run 52994522534."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwindow as win
from joint.solo_host_identity import M360
from joint.solo_host_job import M115
from solo_endpoint_binary import encoded


def packets():
    def m(n,number):
        return encoded(struct.pack('<HHB',0x83,n,number))
    def g(n,number):
        return encoded(struct.pack('<HHB',0x85,n,number))
    def setting(n,number,s):
        return encoded(struct.pack('<HHBi',0x483,n,number,s))
    frames=(m(0,110),b'N1 M999*43\n',m(0,110),m(1,105),m(2,105),m(3,115),
            setting(4,220,100),setting(5,221,100),b'N6 M355*38\n',
            encoded(struct.pack('<HHBf',0xc5,7,92,0)),g(8,90),m(9,82),g(10,21),
            m(11,114),setting(12,111,6),b'N13 M360*20\n',b'N14 M539 S1*91\n',m(15,114))
    # Digest over the original INIT frames concatenated in wire order.
    assert sha256(b''.join(frames)).hexdigest()=='d7dd56f26ed6ddbd3be34689edbf76ac926abbe7cc36a1b74ea2d0e150bb1bbb'
    return frames


class Probe(win.watch.solo_route.Route):
    def __init__(self,*args,ms):
        super().__init__(*args)
        assert ms==0
        self.batches=packets()
        self.next_disp=[0,1,1,*range(2,17)]  # Only M110 bypasses dispatch.

    def send(self):
        self.snapshot()
        assert not self.host and not self.fifo
        line=self.batches[self.idx]
        first=self.cy+10000
        self.sender.append((first,line.hex()))
        self.host.extend((first+640*i,v) for i,v in enumerate(line))
        self.idx+=1

    def boundary(self,pc):
        if self.cy>20500000:
            raise RuntimeError('Unfinished handshake',self.idx,bytes(self.output[-120:]))
        return super().boundary(pc)


def check(trace):
    states=trace['states']
    assert trace['bank']==win.watch.BANK and len(trace['commands'])==16
    assert not trace['pulses'] and len(states)==37 and len(trace['sender'])==18
    assert all(not any(r[k] for k in ('xyref','zref','active','lines','queued','terminal','loss','e'))
               for r in states)
    wire=[(first+640*i,b) for (first,_),frame in zip(trace['sender'],packets(),strict=True)
          for i,b in enumerate(frame)]
    assert [list(pair) for pair in wire]==trace['received']
    assert [(t,b) for t,_,b in trace['reads']]==wire
    position=b'X:0.00 Y:0.00 Z:0.00 E:0.00\r\n'
    extra={3:M115,4:b'SpeedMultiply:100\r\n',5:b'FlowMultiply:100\r\n',
           6:b'M355: light 1\r\n',11:position,13:M360,15:position}
    expected=[b'ok\r\n',b'ok 1\r\n',b'ok\r\n']
    expected.extend(b'ok %d\r\n'%n+extra.get(n,b'') for n in range(1,16))
    tx=trace['tx'].encode('latin1')
    # The next pre-send snapshot includes the entire previous reply.
    cuts=[r['tx'] for r in states[::2]]
    assert cuts[-1]==len(tx)
    assert [tx[a:b] for a,b in zip(cuts,cuts[1:])]==expected
    print('SOLO_HOST_START #2995 PASS',len(wire),len(expected),len(trace['commands']),len(tx))


class Output:
    def write_text(self,data):
        check(json.loads(data))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 with assertions')
    win.simulate(*(Path(s).resolve() for s in sys.argv[1:]),Output(),Probe)
