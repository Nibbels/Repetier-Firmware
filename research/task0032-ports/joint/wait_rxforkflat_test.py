from unittest import TestCase

from joint import wait_rxforkflat as f


class ForkFlat(TestCase):
    def test_short_final_packets(self):
        self.assertEqual([f.size(k) for k in range(270,274)],[22,10,10,14])
        self.assertEqual(sum(f.size(k) for k in range(239,274)),738)
        self.assertRaises(ValueError,f.size,274)

    def test_original_flag_dates(self):
        row=dict(at=27673369,through=27689113,mask=517,flags=5,nextA=None,
                 nextB=27673306,nextO=27673242,last22=[27669210],last23=[27656858],
                 active0=[['B',27673306],['O',27673242]])
        b,o=f.dates(row)
        self.assertEqual([b[0][1],o[0][1]],[27673306,27673242])
        self.assertRaises(ValueError,f.dates,row|dict(active0=[]))
        self.assertRaises(ValueError,f.dates,row|dict(flags=1))

    def test_keep_tie(self):
        service=dict(compb=1200,overflow=1400)
        calendar=([(4,360,270)],[(2,359,80)])
        self.assertEqual(f.flags(1000,0,1,calendar,service),[(4,270)])
        for k,i in [(1,1),(0,0),(2,2)]:
            self.assertEqual(f.flags(1000,k,i,calendar,service),[(4,270),(2,80)])

    def test_inherited_equality(self):
        motion=dict(through=20000,positive=[],reverse=None,first=1,times={'1':dict(low=3200)},booking=None)
        clock=dict(service=dict(compa=894),wide=[])
        row=dict(at=3000,nextA=3553,pending=0,compa=[[900,1000,1231]],nextT=3278)
        self.assertRaises(ValueError,f.classes,row,motion,{},[],clock)
        self.assertRaises(ValueError,f.classes,row|dict(pending=1),motion,{},[],clock)
        self.assertRaises(ValueError,f.classes,row,motion|dict(positive=[1]),{},[],clock)

    def test_reject_early_stop(self):
        motion=dict(through=20000,positive=[1],reverse=None,booking=dict(x=1,room=14,read=100,next=2569,
                                                          kind='pulse',inside=[]))
        self.assertRaises(ValueError,f.classes,dict(at=0,nextA=None),motion,{},[],dict(wide=[]))

    def test_no_period_substitution(self):
        motion=dict(period=[2632,2640],nextA=None)
        flags=([(1,900,339),(2,4996,270)],[(6,4932,80)])
        self.assertRaises(ValueError,f.pair,motion,{},[],{},flags,[(2,270),(6,80)])


    def test_charge_pair_from_later_flag(self):
        dates=([(34688,31949530,493)],[(9301,31949466,80)])
        fees=[(34688,493),(9301,80)]
        wide=[555,557,558,734,791,793]
        self.assertEqual(f.carried(31949838,14,dates,fees,wide),1261)
        self.assertRaises(ValueError,f.carried,31949530,14,dates,fees,wide)
        self.assertRaises(ValueError,f.carried,31949838,0,dates,fees,wide)
        dates[0].append((34689,31949900,270))
        self.assertRaises(ValueError,f.carried,31949838,14,dates,fees,wide)
