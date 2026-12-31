from unittest import TestCase
from joint import solo_contour_wire as w


def trace(case):
    x,ms=w.job.MODES[case]
    packets,acks=[],[]
    received=[[0,0]]*68
    reads=[[0,33,0]]*68
    t=w.START+10000
    gap=None
    for i,buf in enumerate(w.job.packets(x)):
        if i>=5:
            t=max(t,acks[i-5][1]+640)
        if i=={'mesh-drain':24,'mesh-z':15,'mesh-overlap':15}.get(case,104) and ms:
            gap=t
            t+=ms*16000
        start=t
        for b in buf:
            t+=640
            received.append([t,b])
            reads.append([t,t+33,b])
        n=i+15
        packets.append([n,start,t])
        acks.append([n,max(t+35000,acks[-1][1]+40000 if i else 0)])
    lines=[f'ok {n}' for n,_ in acks]
    lines.insert(-1,f'X:{x/100:.2f} Y:1.27 Z:2.00 E:3.00')
    lines.append('TargetExtr0:0')
    tx='ok\r\n'+'\r\n'.join(lines)+'\r\n'
    states=[dict(at=w.START,commands=7,tx=4),
            dict(at=acks[-1][1]+50000,commands=7+len(acks),tx=len(tx),loss=0,terminal=0)]
    return dict(case=case,packets=packets,acks=acks,gap=gap,received=received,reads=reads,states=states,tx=tx)


class Wire(TestCase):
    def test_all_jobs(self):
        for case in w.job.MODES:
            result=w.check(trace(case))
            self.assertEqual(result['bytes'],4564 if case.startswith('mesh') else 4546)
            self.assertEqual((result['maxFrames'],result['maxBytes'],result['peakRead']),(5,110,33))

    def test_corrupted_payload_or_fletcher(self):
        for k in (68,72,85,-1):
            d=trace('steady')
            d['received'][k][1]^=1
            d['reads'][k][2]^=1
            with self.assertRaisesRegex(ValueError,'Different byte'):
                w.check(d)

    def test_byte_timing_and_late_read(self):
        d=trace('mesh')
        d['reads'][-1][1]+=1246
        self.assertEqual(w.check(d)['peakRead'],1279)
        d['reads'][-1][1]+=1
        with self.assertRaisesRegex(ValueError,'UDR'):
            w.check(d)
        d=trace('pause')
        d['received'][-1][0]+=1
        with self.assertRaisesRegex(ValueError,'arrival'):
            w.check(d)

    def test_sender_schedule(self):
        d=trace('pause')
        d['gap']-=1
        with self.assertRaisesRegex(ValueError,'pause'):
            w.check(d)
        d=trace('pause')
        d['packets'][104][1]-=1
        d['packets'][104][2]-=1
        with self.assertRaisesRegex(ValueError,'send time'):
            w.check(d)

    def test_ack_and_status(self):
        d=trace('steady')
        d['tx']=d['tx'].replace('ok 15','busy: processing\r\nwait\r\nok 15',1)
        d['states'][-1]['tx']=len(d['tx'])
        r=w.check(d)
        self.assertEqual((r['wait'],r['busy'],r['maxFrames']),(1,1,5))
        for bad in ('ok 16','ok 99','ok','Resend:15','wait'):
            d=trace('steady')
            d['tx']=d['tx'].replace('ok 15',bad,1)
            d['states'][-1]['tx']=len(d['tx'])
            with self.assertRaises(ValueError):
                w.check(d)
        d=trace('steady')
        d['acks'][0][1]=d['packets'][0][2]+1
        with self.assertRaisesRegex(ValueError,'ACK earlier'):
            w.check(d)
