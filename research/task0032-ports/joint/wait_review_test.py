from copy import deepcopy
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

from joint import wait_review as r


def fixture(ms=0):
    return [dict(ms=ms,first=7,maxDepth=8,peak=18,extra={'79':'busy: processing\r\n'},
                 busy=[1,2,3,4],wire=dict(adjacent=dict(msUpper=515),five=dict(msUpper=533))),
            dict(ms=ms,visits=20,active=19,queued=1,empty=[],wireMargin=5447,txMargin=20713),
            dict(ms=ms,packets=253,bytes=5534,late=[],empty=[],afterHead=0),
            dict(ms=ms,matched=3,active=3,empty=0,armed=1379,nested=93,writes=76),
            dict(bounds=dict(adjacent=dict(ms=34),five=dict(ms=94)),active=dict(maxIdle=None),
                 busy=dict(firstByte=1,lastByte=2))]


class Review(TestCase):
    def test_digest_and_scope(self):
        for field in ('releaseProof','physicalAcceptance',None):
            flags = dict(physicalAcceptance=False,releaseProof=False)
            if field:
                flags[field] = True
            raw = (json.dumps(flags)+'\n').encode()
            with patch.dict(r.PINS,{'actual':sha256(raw).hexdigest()}):
                if field:
                    with self.assertRaises(ValueError):
                        r.verify('actual',raw)
                else:
                    self.assertEqual(flags,r.verify('actual',raw))
                for name,data in [('absent',raw),('actual',raw[:-1]),('actual',raw+b' ')]:
                    with self.assertRaises(ValueError):
                        r.verify(name,data)

    def test_mixed_histories(self):
        self.assertEqual(r.history(0,fixture())['pairVisits'],3)
        for key in range(4):
            rows = fixture()
            rows[key]['ms'] = 275
            with self.assertRaises(AssertionError):
                r.history(0,rows)
        with self.assertRaises(ValueError):
            r.join({})

    def test_observed_times(self):
        rows = fixture()
        for i,k,v in [(0,'peak',19),(0,'first',12),(1,'txMargin',0),
                      (1,'active',20),(2,'late',[[242,1,1]]),(2,'afterHead',1),
                      (3,'nested',75),(3,'empty',1),(3,'armed',92)]:
            bad = deepcopy(rows)
            bad[i][k] = v
            with self.assertRaises(AssertionError):
                r.history(0,bad)
        for interval in ('adjacent','five'):
            bad = deepcopy(rows)
            bad[4]['bounds'][interval]['ms'] = 555
            with self.assertRaises(AssertionError):
                r.history(0,bad)
        rows[4]['busy']['firstByte'] += 1
        with self.assertRaises(AssertionError):
            r.history(0,rows)

    def test_paused_is_separate(self):
        rows = fixture(500)
        rows[2]['late'] = [[n,1,22] for n in range(238,243)]
        rows[2]['empty'] = rows[2]['late'][:-1]+[[242,1,1]]
        item = r.history(500,rows)
        self.assertEqual((item['afterX'],item['emptyBytes']),(110,89))
