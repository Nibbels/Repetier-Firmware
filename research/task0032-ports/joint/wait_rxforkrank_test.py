from unittest import TestCase

from joint import wait_rxforkrank as p


class ForkRank(TestCase):
    wide=[555,557,558,734,791,793]
    inside=[240,242,244,349,406,408]

    def test_strict_release(self):
        # Without B/O the most expensive A allows selection at +872.
        def first(flag):
            return p.budget(0,0,([(9,flag,339)],[]),self.wide)
        self.assertEqual(first(872),(1,339,823))
        self.assertEqual(first(873),(0,0,1162))
        self.assertEqual(first(-1917),(1,339,823))
        self.assertEqual(first(-1918),(0,0,1162))

    def test_adc_pair(self):
        cal=([(1,64,498)],[(2,0,80)])
        group=p.stream(0,1280,cal,self.wide,self.inside)
        self.assertEqual(group['peaks'],[1275,1799,1883])
        self.assertEqual(group['restricted'][0],[0,0,2,578,439,353])
        self.assertRaises(ValueError,p.stream,0,1281,cal,self.wide,self.inside)
        self.assertRaises(ValueError,p.stream,0,1280,cal,self.wide[:-1]+[830],self.inside)
        self.assertRaises(ValueError,p.stream,0,1280,cal,self.wide,[240,242,244,354,406,408])

    def test_second_flag(self):
        self.assertRaises(ValueError,p.budget,0,2,([(1,0,339),(2,100,339)],[]),self.wide)
        self.assertRaises(ValueError,p.budget,0,1,([(1,0,499)],[]),self.wide)

    def test_contiguous(self):
        # The first read of the last byte in a packet may coincide with
        # the arrival of the next. Do not initialize a new run at byte 23.
        received=[[p.v.C+i*640,i] for i in range(23)]
        rows=[[t,t,t+82] for t,_ in received]
        t=received[22][0]
        rows[21][1:]=[t-33,t+49]
        rows[22][1:]=[t+49,t+131]
        data=dict(received=received,reads=[[a,b+33,i] for i,(a,b,_) in enumerate(rows)],
                  rows={'25':rows})
        self.assertEqual(p.observed(0,23,data,0),[640,1,1])
        data['reads'][-1][-1]=100
        self.assertRaises(ValueError,p.observed,0,23,data,0)

    def test_schedules(self):
        for ms,n in ((0,22),(200,132),(275,132),(500,154)):
            first=23147637+16000*ms
            end=first+(n-1)*640
            flags=p.grid.calendar(first-2109,end+1246)
            result=p.stream(first,end,flags,self.wide,self.inside)
            self.assertEqual(result['count'],n)
            self.assertEqual(len(result['restricted']),{0:4,200:23,275:22,500:27}[ms])
