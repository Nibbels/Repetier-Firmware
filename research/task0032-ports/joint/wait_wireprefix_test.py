from unittest import TestCase
from unittest.mock import patch

from joint import wait_wireprefix as w


class WirePrefix(TestCase):
    def test_equal_deadline(self):
        for size in (10,14,22):
            for i in range(size+1):
                self.assertEqual(w.strict(640*i,size),max(0,i-1))
                self.assertEqual(w.strict(640*i+1,size),i)
            self.assertEqual(w.strict(-1,size),0)
            self.assertEqual(w.strict(10**7,size),size)

    def test_absolute_wire(self):
        # Independent wall clock. Give each LF its latest write and start
        # each next movement immediately at the preceding last X.
        for extra in (0,10,11,18,19,20):
            first = 0
            rows = w.chain(extra)
            wire = 88*640
            for r in rows:
                n,size = r['line'],len(w.flow.PACKETS[r['packet']])
                step = 666 if n==15 else 1570
                last = first+(r['edges']-1)*step
                depth = 63 if n==15 else len(b'ok %d\r\n'%n)+extra
                lf = first+step*depth+22
                start = max(lf+3*640,wire)
                times = [start+i*640 for i in range(1,size+1)]
                self.assertEqual(r['start'],last-start)
                self.assertEqual(r['end'],last-times[-1])
                self.assertEqual(r['bytes'],sum(t<last for t in times))
                for i,key in ((4,'fiveBy'),(-1,'allBy')):
                    self.assertEqual(r[key],next((j+1 for j in range(r['edges'])
                                                   if first+j*step>times[i]),None))
                first,wire = last,times[-1]
            self.assertEqual((len(rows),rows[-1]['packet']),(254,273))

    def test_prefix(self):
        profiles = w.profiles()
        self.assertEqual(profiles['0']['whole'],254)
        self.assertEqual(profiles['10']['whole'],254)
        self.assertEqual(profiles['11']['whole'],167)
        self.assertEqual(profiles['18']['whole'],1)
        self.assertEqual(profiles['18']['minimumBytes'],4)
        self.assertEqual(profiles['18']['first'][1]['start'],5908)
        self.assertEqual(profiles['0']['first'][1]['end'],20088)
        self.assertEqual(profiles['0']['first'][2]['end'],18518)

    def test_late_wire_tail(self):
        # An artificially later prior packet controls the max at equality.
        for delta in (-1,0,1,20000):
            row = w.step(16,31,0,34168-30*1570-delta)
            self.assertEqual(row['start'],34168-max(0,delta))
        self.assertEqual(w.step(16,31,0,-47100)['bytes'],0)

    def test_real_host(self):
        # Interleaved status lines must not release credits. Stretch ACK16
        # by more than the earlier uninterrupted-host assumption permits.
        stream = w.flow.job.binary.Stream
        original = stream.write
        count = 0
        def status(h,a,v):
            nonlocal count
            before = len(h.sent),len(h.acked)
            data,stamp = h.output,h.tx_end
            h.output,h.tx_end = w.plan.BUSY,stamp-len(data)*640
            original(h,a,v)
            self.assertEqual((len(h.sent),len(h.acked)),before)
            h.output,h.tx_end = data,stamp
            count += 1
            original(h,a,v)
        delayed = dict.fromkeys(w.flow.PACKETS,18*640)
        delayed[16] += 10**7
        ref = w.flow.host(delayed)
        with patch.object(stream,'write',status):
            self.assertEqual(w.flow.host(delayed),ref)
        self.assertGreater(ref[21][0]-ref[20][1],801753)
        self.assertEqual(count,259)

    def test_decimal_and_boundary(self):
        rows = {r['line']:r for r in w.chain(18)}
        self.assertEqual([rows[n]['window'] for n in (15,16,99,100)],[64,26,26,27])
        self.assertEqual(w.step(16,31,19,0)['bytes'],6)
        self.assertEqual(w.step(16,31,20,0)['bytes'],4)
        for args in ((16,31,True,0),(14,30,0,0),(269,30,0,0),(17,30,-1,0),
                     (100,30,21,0),(16,31,80,0),(16,31,0,None)):
            self.assertRaises(ValueError,w.step,*args)
