from unittest import TestCase

from joint import solo_credit as c


def wire(lengths):
    t=0
    packets=[]
    for n,size in enumerate(lengths,15):
        end=t+640*size
        packets.append((n,t,end))
        t=end
    return packets


class Credit(TestCase):
    def test_capacity_bytes(self):
        acks=[(n,90000+1000*n) for n in range(15,20)]
        self.assertEqual(c.window(wire([25]*4+[27]),acks)['maxBytes'],127)
        with self.assertRaisesRegex(ValueError,'credit'):
            c.window(wire([25]*4+[28]),acks)

    def test_count_and_reply_end(self):
        packets=wire([10]*6)
        for t,why in ((32001,'credit'),(31361,'Early reaction')):
            with self.assertRaisesRegex(ValueError,why):
                c.window(packets,[(15,t)]+[(n,40000+1000*n) for n in range(16,21)])
        acks=[(15,31360)]+[(n,40000+1000*n) for n in range(16,21)]
        self.assertEqual(c.window(packets,acks)['maxFrames'],5)
        with self.assertRaisesRegex(ValueError,'wire order'):
            c.window(packets,acks[:1]*6)

    def test_one_visit_per_publication(self):
        c.dispatch([1,3],[2,5],[4,6])
        for calls in ([4],[4,4],[5,6],[1,6],[4,5,6]):
            with self.assertRaises(ValueError):
                c.dispatch([1,3],[2,5],calls)

    def test_no_credit_for_status(self):
        lines=[f'ok {n}' for n in range(15,274)]
        lines.insert(64,'busy: processing')
        lines.insert(-1,'X:51.20 Y:0.00 Z:0.20 E:3.20')
        lines.append('TargetExtr0:0')
        self.assertEqual(c.notices(lines),dict(busy=1,wait=0))
        for bad in ('wait','ok 79','ok','Resend:79',''):
            with self.assertRaises(ValueError):
                c.notices(lines[:64]+[bad]+lines[65:])


class FullQueue(TestCase):
    def sample(self,head=87000,start=88640):
        changes=[(68961+i,i,i+1,0x1707a) for i in range(40)]
        changes.extend((86000+i,40-i,39-i,0x28484) for i in range(40))
        _,begins,ends=zip(*wire([22]*6))
        return c.pressure(changes,[*begins,start],[*ends,start+14080],
                          [69100,head],[69760,88000],[69300,87400])

    def test_one_further_start_is_allowed(self):
        r=self.sample()
        self.assertEqual((r['starts'],r['dispatches'],r['fiveFollowing']),(1,1,1))
        self.assertEqual(r['longest'],(15,16700,1000,2640,5))

    def test_early_reply_or_start(self):
        with self.assertRaisesRegex(ValueError,'full-queue history'):
            self.sample(head=85999)
        with self.assertRaisesRegex(ValueError,'credit barrier'):
            self.sample(start=88639)
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            self.sample(head=86000)
