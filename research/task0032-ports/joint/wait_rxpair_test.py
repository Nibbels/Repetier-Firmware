import unittest
from unittest.mock import patch

from joint import wait_rxpair as pair


class Pair(unittest.TestCase):
    def test_serial(self):
        self.assertEqual(pair.serial(32999,2),(6,6,4))
        self.assertEqual(pair.serial(34835,1),(3,3,2))
        for args in ((32999,1),(34834,1),(34835,0)):
            self.assertRaises(ValueError,pair.serial,*args)

    def test_idle(self):
        self.assertEqual(pair.before_idle()['done'],32867)
        with patch.object(pair,'F11',32998):
            self.assertRaises(AssertionError,pair.before_idle)
        self.assertEqual(max(pair.first_bytes()['idle']),1271)

    def test_deadlines(self):
        report = pair.second_byte()
        self.assertEqual(report['deadline'],37759)
        self.assertEqual(report['maxAgeThree'],1254)
        self.assertEqual([report['deadline']-report[k] for k in ('long','natural','guarded')],[25,44,37])
        with patch.object(pair,'FG',pair.feed.WATCHDOG):
            self.assertRaises(AssertionError,pair.second_byte)
        with patch.object(pair.publish,'QUIET',pair.publish.QUIET[:8]+(517,381)):
            self.assertRaises(AssertionError,pair.second_byte)

    def test_reports(self):
        self.assertRaises(ValueError,pair.summarize,{})
        rows = {k:dict(conditional=True,releaseProof=False) for k in pair.PINS}
        rows['origin']['releaseProof'] = True
        self.assertRaises(ValueError,pair.summarize,rows)
        line = b'WAIT_RXSTOP {"ok": 1}\n'
        with patch.dict(pair.PINS,stop=pair.sha256(line).hexdigest()):
            self.assertEqual(pair.accept('stop',line),{'ok':1})
            self.assertRaises(ValueError,pair.accept,'stop',line[:-1])
            self.assertRaises(ValueError,pair.accept,'origin',line)

    def test_jobs(self):
        for jobs in (-1,0,6,True):
            self.assertRaises(ValueError,pair.run,*(None,)*5,jobs=jobs)
