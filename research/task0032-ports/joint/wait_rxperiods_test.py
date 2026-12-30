from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxperiods as p


class Periods(TestCase):
    def setUp(self):
        self.cut = dict(flag=71150,retiredBy=71976,nextFlag=103919,earliestSecond=171151)
        self.limits = dict(wall=5244,lag=5534,b=1398,o=1479)
        self.steps = [[100001,32768],[67232,32768],[34463,34462]]
        self.pubs = p.calendar(299,127771904)

    def test_calendar(self):
        self.assertEqual(self.pubs,[99034,230106,361178])
        self.assertRaises(AssertionError,p.calendar,300,127771904)
        with patch.object(p,'END',373466):
            self.assertRaises(AssertionError,p.calendar,299,127771904)
        self.assertRaises(ValueError,p.prior,b'WAIT_RXCREDIT {}\n')

    def test_timing(self):
        report = p.intervals(self.cut,self.limits,self.steps,self.pubs)
        self.assertEqual(report['retirementFlags'],[71150,171151,271152,371153])
        self.assertEqual(report['windows'],[[97148,102351],[228220,233423],[359292,364495]])
        self.assertRaises(AssertionError,p.intervals,self.cut,self.limits,self.steps,[236689])
        self.steps[1][1] -= 1
        self.assertRaises(AssertionError,p.intervals,self.cut,self.limits,self.steps,self.pubs)

    def test_prices(self):
        fees = [799,800,803,1070,1072]
        self.assertEqual(p.latency(fees,517)['publication'],[1020,1103,1189])
        self.assertRaises(AssertionError,p.latency,fees,495)
        fees[2] += 1
        self.assertRaises(AssertionError,p.latency,fees,517)
