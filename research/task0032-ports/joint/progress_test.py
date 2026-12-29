"""Integration boundaries without the archived images."""
import unittest
from joint import progress as p, zmove_select_test as selection, later_again_test as ex
from joint.resume_test import predecessor
from joint.timer_test import CAPS


class Progress(unittest.TestCase):
    def test_paired_results(self):
        for price in (74,84):
            case = selection.fixture(price)
            initial = predecessor(case)
            masks,r = p.classify(case,{},CAPS,None,initial,{})
            self.assertFalse(masks)
            self.assertEqual(r['priorOpen'],[3,30588])
            self.assertEqual(r['open'],[0,0])
            self.assertEqual(r['closed'],[x[:2] for x in r['changed']])
            self.assertEqual([x[2:] for x in r['changed']],[[10196,0]]*3)
            self.assertRaises(AssertionError,p.classify,case,{},CAPS,None,initial|dict(open=[3,0]),{})

    def test_full_mask_changed_deadline(self):
        for price in (74,84):
            case = ex.example(price)
            masks,r = p.classify(case,{},CAPS,None,predecessor(case),{})
            self.assertEqual(masks,case[3])
            self.assertEqual(r['changed'],[])
            points = r['timingGroups']['common']['sufficientExceptUnresolved']
            t = 1387-84+price
            self.assertIn((t,t),points)
            self.assertFalse(any(a<=t and b<=t and min(a,b)<t for a,b in points))

    def test_validation(self):
        timers = dict(grant=[392,501,516],latch=dict(latchedCLI=109,latchedA=162),
                      quiet=dict(fromSelection=2478,minimumRX=66),shared=1024,
                      sensor=dict(distance=[429,446]),wait=dict(paths=[61,74,78,84],waitThroughReturn=116),
                      ready=dict(standard=p.ready_age.envelope(),longRX=p.ready_age.envelope(968,1206,6)))
        data = dict(timers=timers,grant=[392,501,516],pwm=p.pwmprice.B,
                    settings=dict(earlyA=162,masked=2),
                    park=dict(remainingCaller='0xa9c8',directStores=94))
        p.validate(data)
        for field in ('quiet','latch'):
            for key in timers[field]:
                item = timers[field]|{key:timers[field][key]-1}
                self.assertRaises(AssertionError,p.validate,data|{'timers':timers|{field:item}})
        for key in ('grant','pwm'):
            self.assertRaises(AssertionError,p.validate,data|{key:data[key][:-1]})
        for jobs in (-1,0,13):
            self.assertRaises(ValueError,p.compute,jobs=jobs)


if __name__=='__main__':
    unittest.main()
