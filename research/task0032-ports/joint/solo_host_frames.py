"""Reconstruct the measured server contour using its numerical fields and poll positions."""
from hashlib import sha256
import struct
from joint import solo_host_job as host
from solo_endpoint_binary import encoded

# GitHub Actions run 52994522534, job 164085186262. M105 positions in G1 count.
# The buffered 'auto' and 'six' runs had identical frames at this observation.
MODES={
    'ping':(1,(38,87,137,186),'efee36e10c0178c32c1de1b62bc80804e0866da8847a6dd4baf227e2fc0d2b60'),
    'resend':(5,(41,91,141,191),'f0f1fe94ad747d561d819d6035b3c0b792508ed6c4e96680ccb992981ccbf06e'),
    'buffer':(5,(42,92,142,192),'50d3b1d7cdb4a956ba5487625be9229d949d529e43a6d6e1afdf31f5e811192c'),
}


def make(mode):
    """Include the server's N15 M114, the 209 G1 and four polls, then its three final commands."""
    limit,polls,digest=MODES[mode]
    packets=[]
    moves=[]
    def status(m):
        packets.append(encoded(struct.pack('<HHB',0x83,len(packets)+15,m)))
    status(114)
    for i in range(len(host.MOVES)):
        flags,data=host.expected(i)
        number=len(packets)+15
        frame=encoded(struct.pack('<HHB',flags,number,1)+data)
        assert host.verify_move(frame,number,i)==1
        moves.append(frame)
        packets.append(frame)
        if i+1 in polls:
            status(105)
    assert sha256(b''.join(moves)).hexdigest()==digest
    assert len(packets)==214
    packets.append(b'N229 M400*46\n')
    status(114)
    packets.append(encoded(struct.pack('<HHBi',0x483,231,104,0)))
    return limit,packets
