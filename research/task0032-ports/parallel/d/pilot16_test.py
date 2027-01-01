from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from parallel.d import pilot16 as p


class PilotTests(unittest.TestCase):
    def test_published(self):
        r = p.transfer()
        self.assertEqual((r['first'],r['after'],r['later']),(1190,1041,1264))
        self.assertEqual((r['overhead'],r['priorA'],r['ackA']),(3020,7,13))
        self.assertLess(r['overhead'],3*r['after'])

    def test_edges(self):
        for kwargs in (dict(peak=1039),dict(fragment=2082),dict(old_four=4070),
                       dict(h=15851),dict(h=16096),dict(h=16384),dict(ticks=15)):
            with self.assertRaises(ValueError):
                p.transfer(**kwargs)
        for kwargs in (dict(peak=992),dict(fragment=2081),dict(old_four=4069),
                       dict(h=15852),dict(h=16095)):
            self.assertEqual(p.transfer(**kwargs)['ackA'],13)

    def test_reject_substitution(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            (root/'solo_timer_chunks.py').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'solo_timer_chunks'):
                p.run(root)
