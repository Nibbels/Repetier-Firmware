from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkidlewait as p


class ForkIdleWait(TestCase):
    def test_four_waits(self):
        self.assertEqual(p.funded(31163408,751),31563412)
        self.assertEqual(p.funded(31163408,751,31204442),31603695)
        self.assertEqual(p.funded(31163408,751,31204442)-p.END,4440)
        self.assertEqual(p.funded(31163408,751,p.END-400004+751),p.END)

    def test_tied_motion(self):
        cal=p.rank.grid.calendar(31146026,p.END)
        groups=[[245,245,p.END-1919-21*640,p.END-1919]]
        curve=[176,177,179,181,183,185,209]
        with patch.object(p.prefix,'service',return_value=dict(
                compb=1268,overflow=1349,wide=[688,689,691,737,738,807])):
            args=(groups,cal,{},curve,31163408,751)
            self.assertRaises(ValueError,p.price,*args,p.END-400004+751)
            result=p.price(*args,p.END-400004+752)
            self.assertEqual(result['margin'],1)
            self.assertTrue(result['packets'][0]['needPublication'])

    def test_bad_delay(self):
        for lag in (-1,2000,True):
            self.assertRaises(ValueError,p.funded,31163408,lag)

    def test_tick_and_compensation(self):
        row=dict(at=31146026,nextB=31146714,nextO=31146650,counter=83,
                 ticks=0,plateau=dict(compare=34500,level=-5))
        self.assertEqual(len(p.calendar(row)[0]),111)
        self.assertRaises(AssertionError,p.calendar,row|dict(ticks=1))
        self.assertRaises(AssertionError,p.calendar,row|dict(plateau=dict(compare=34500,level=-4)))

    def test_existing_targets(self):
        row=dict(mask3=2,mask5=0,flags3=12,wrap=24074778,cleared=24085542,
                 at=31146026,targets=[38828,38827])
        old=dict(guards=[[[30814966,38828,32424699,1589023]],
                         [[30822357,38827,32434362,1586784]]])
        self.assertEqual(p.guards(row,old),[34013722,34021146])
        self.assertRaises(ValueError,p.guards,row|dict(targets=[38828,38828]),old)
        self.assertRaises(ValueError,p.guards,row|dict(flags3=14),old)
        old['guards'][0][0][2]=p.END+p.rank.grid.t.B_MAX-1589023
        self.assertRaises(ValueError,p.guards,row,old)
