from unittest import TestCase
from joint import solo_host_check as audit


def schedule(mode):
    # Synthetic slow parser. Every ACK frees at most one full window slot.
    limit,frames=audit.frames.make(mode)
    packets,acks=[],[]
    retry=None
    t=audit.START+10000
    for i,frame in enumerate(frames):
        if i>=limit:
            t=max(t,acks[i-limit][1]+640)
        end=t+640*len(frame)
        packets.append((i+15,t,end))
        t=end
        if mode=='resend' and i==37:
            sync=acks[32][1]+32000
            start=sync+272000
            t=start+159*640
            retry=[sync,start,t]
        acks.append((i+15,audit.START+(i+1)*500000))
    return packets,acks,retry


def replies(mode):
    lines=[]
    reports=[15+n+i for i,n in enumerate(audit.frames.MODES[mode][1],1) if i>1]
    for n in range(15,232):
        lines.append('ok '+str(n))
        if n==15:
            lines.append('X:9.40 Y:0.00 Z:0.20 E:0.00')
        if n==47 and mode=='resend':
            lines.extend(['Error:Wrong checksum','','Resend:48','ok'])
        if n in reports:
            lines.append('T:190.0 /210 @:250 B:23.0 /0 B@:0 C:24.2 /0 C@:0  F:0 /20 @:0')
        if n==230:
            lines.append('X:33.17 Y:1.27 Z:2.00 E:3.00')
    return '\r\n'.join(lines+['TargetExtr0:0',''])


class ServerAudit(TestCase):
    def test_credit(self):
        for mode,(limit,_,_) in audit.frames.MODES.items():
            wire,stats=audit.arrivals(mode,*schedule(mode))
            self.assertEqual(len(wire),4128 if mode=='resend' else 3969)
            self.assertEqual(stats['maxFrames'],limit)
            self.assertEqual(audit.responses(replies(mode),mode)['reports'],3)

    def test_ack_and_window(self):
        p,a,r=schedule('buffer')
        n,t,u=p[5]
        for offset in (-1,1):
            p[5]=(n,t+offset,u+offset)
            self.assertRaises(ValueError,audit.arrivals,'buffer',p,a,r)
        p,a,r=schedule('ping')
        a[0]=(15,p[0][2])
        self.assertRaises(ValueError,audit.arrivals,'ping',p,a,r)

    def test_sync_and_replay(self):
        p,a,r=schedule('resend')
        wire,_=audit.arrivals('resend',p,a,r)
        frames=audit.frames.make('resend')[1]
        corrupt=bytes(b for t,b in wire if p[33][1]<t<=p[33][2])
        self.assertEqual(corrupt,frames[33][:-1]+bytes([frames[33][-1]^1]))
        replay=bytes(b for t,b in wire if r[1]<t<=r[2])
        self.assertEqual(replay,bytes(64)+b''.join(frames[33:38]))
        for wrong in (None,[r[0],r[1]+1,r[2]],r[:2]+[r[2]-640]):
            self.assertRaises(ValueError,audit.arrivals,'resend',p,a,wrong)

    def test_response_errors(self):
        text=replies('resend')
        for src,dst in [('ok 48','ok 47'),('Resend:48','Resend:49'),('ok\r\n',''),
                        ('X:33.17','X:33.18'),('T:190','T:191'),('TargetExtr0:0',''),
                        ('\r\n','\n')]:
            self.assertRaises(ValueError,audit.responses,text.replace(src,dst,1),'resend')
