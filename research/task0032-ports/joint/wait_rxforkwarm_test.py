from struct import pack_into
from unittest import TestCase

from joint import wait_rxforkwarm as p


class ForkWarm(TestCase):
    def setUp(self):
        self.slot=bytearray(65)
        self.slot[:4]=bytes.fromhex('8d00009f')
        pack_into('<IIII',self.slot,4,31,0,0,4)
        pack_into('<IHHHHI',self.slot,48,228570,3037,0,0,147,31)
        self.paths=dict(activate=dict(head=163,full=4215,afterProbe=115),
                        blocked=dict(head=163,full=595,afterProbe=106,slots=10))
        self.clock=dict(compb=1268,overflow=1349,wide=[688,689,691,737,738,807])
        self.opening=dict(first=[486,487,489])
        self.row=dict(at=31146026,targets=[38828,38827],wrap=24074778,cleared=24085542,
                      counter=83,ticks=0,nextB=31146714,nextO=31146650,plateau=dict(compare=34500,level=-5))

    def test_published_geometry(self):
        self.assertEqual(p.arm.period(self.slot),47338)
        for i in [0,1,2,3,4,8,12,16,48,52,54,56,58,60,64]:
            damaged=self.slot.copy()
            damaged[i]^=1
            self.assertRaises(ValueError,p.arm.period,damaged)
        self.assertRaises(ValueError,p.arm.period,self.slot[:-1])

    def test_first_activation_may_precede_last_packet(self):
        dates=p.motion(31163408,751,self.paths,47338)
        self.assertEqual(dates,dict(earliest=31563412,firstStep=31610751,margin=5286,
                                    activationWall=11600,blocked=6306))
        self.assertLess(dates['earliest'],31583896)

    def test_compare_equality(self):
        first=p.END-47339-400004
        self.assertRaises(ValueError,p.motion,first,751,self.paths,47338)
        self.assertEqual(p.motion(first+1,751,self.paths,47338)['margin'],1)
        self.assertRaises(ValueError,p.motion,31163408,751,self.paths,47337)

    def test_temporary_top_and_clamps(self):
        for kind,name,value in [('activate','afterProbe',128),('blocked','afterProbe',160),
                                ('activate','head',1249),('blocked','head',1249),
                                ('blocked','slots',120),('activate','full',13000)]:
            changed={**self.paths,kind:{**self.paths[kind],name:value}}
            self.assertRaises(ValueError,p.motion,31163408,751,changed,47338)

    def test_fifth_selection_strict_before_first_complete_packet(self):
        before=[[31148403+3001*i,31148669+3001*i] for i in range(5)]
        first=dict(before=before,firstPossible=31163408)
        self.assertEqual(p.skipped(first),31163408)
        before[-1][1]=p.FIRST+21*640
        self.assertRaises(ValueError,p.skipped,first)
        before.pop()
        self.assertRaises(ValueError,p.skipped,first)

    def test_calendar_and_live_grants(self):
        self.assertEqual(p.guards(self.row),[34013722,34021146])
        self.assertRaises(ValueError,p.guards,dict(self.row,cleared=24074777))
        self.assertRaises(ValueError,p.guards,dict(self.row,targets=[28900,38827]))
        b,o=p.calendar(self.row)
        self.assertEqual((len(b),b[-1][0]),(112,34603))
        bound=p.coverage(31563412,self.clock,self.opening,b,o)
        self.assertEqual(bound,dict(firstWide=31562166,carry=31560898,lateB=339,
                                   early=1182,late=1227,byRun=[1227,1512,1595]))

    def test_exact_carry_must_use_wide_price(self):
        b,o=p.calendar(self.row)
        late=(99999,31560898,495)
        p.coverage(31563412,self.clock,self.opening,b+[(99999,late[1]-1,495)],o)
        self.assertRaises(ValueError,p.coverage,31563412,self.clock,self.opening,b+[late],o)

    def test_first_deadline_inclusive(self):
        self.assertEqual(p.charge([688,689,743],0,339,80),1279)
        self.assertRaises(ValueError,p.charge,[688,689,744],0,339,80)
        for k in (-1,3,1.0,False):
            self.assertRaises(ValueError,p.charge,self.clock['wide'],k,339,80)

    def test_wire_limits_and_variable_gaps(self):
        times=[p.FIRST+i*640 for i in range(p.COUNT)]
        self.assertEqual(p.schedule(times),times[-1]+1919)
        times[-1]=p.END-1919
        self.assertEqual(p.schedule(times),p.END)
        for pos,delta in ((0,-1),(44,-1),(45,1),(-1,1)):
            bad=times.copy()
            bad[pos]+=delta
            self.assertRaises(ValueError,p.schedule,bad)
        self.assertRaises(ValueError,p.schedule,times[:-1])
