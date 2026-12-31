from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkfgquiet as q


class ForkFgQuiet(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=q.job()
        cls.rows=[[t,v] for t,v in enumerate(bytes(68)+cls.raw)]

    def test_exact_bursts(self):
        for count in (1,6,7,33):
            stop=4974+22*count
            self.assertEqual(q.commands(238,count,dict(received=self.rows[:stop])),stop)

    def test_no_machine_command(self):
        for first,count in ((237,7),(238,34),(238,0),(238,True)):
            self.assertRaises(ValueError,q.commands,first,count,dict(received=self.rows))

    def test_payload_and_length(self):
        stop=4974+22*7
        rows=self.rows[:stop]
        self.assertRaises(ValueError,q.commands,238,7,dict(received=rows[:-1]))
        for i in (68,4973,4974,stop-1):
            changed=rows.copy()
            changed[i]=[i,rows[i][1]^1]
            self.assertRaises(ValueError,q.commands,238,7,dict(received=changed))

    def test_dispatch_control(self):
        # A renamed M400 entry must be noticed before applying noWait.
        stream=q.d.job.binary
        with patch.object(stream.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
            host=stream.Stream(None,None,None)
        q.d.suffix(host.packets)
        frames=list(host.packets)
        frames[-3]=frames[-2]
        self.assertRaises(ValueError,q.d.suffix,frames)

    def test_prices(self):
        self.assertEqual(q.rev.CURVE,(170,171,173,175,177,179,203))
        self.assertEqual(q.feed.CURVE,(208,210,212,214,218,220,222))
        self.assertEqual((q.tick.CLEAR,q.stop.CLEAR),(0x70dc,0x9f66))
