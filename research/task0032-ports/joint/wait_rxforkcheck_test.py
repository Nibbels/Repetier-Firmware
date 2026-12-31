from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkcheck as batch


class Chain(TestCase):
    def test_every_consumer_is_pinned_before_use(self):
        plan=batch.plan('source','archive','traces','pages','entries')
        order,pins=batch.stages(plan)
        known=set(batch.SEEDS)
        self.assertEqual(len(known),5)
        for name,module in order:
            for dep,digest in getattr(module,'PINS',{}).items():
                self.assertIn(dep,known)
                self.assertEqual(pins[dep],digest)
            self.assertNotIn(name,known)
            known.add(name)
        self.assertEqual(known,set(pins))
        self.assertEqual(len(order),29)
        self.assertEqual(plan['FORKCUT'],('traces','entries'))
        self.assertEqual(plan['FORKIDLE'],('source','archive','source','entries'))
        self.assertEqual(plan['FORKZ'],('traces','pages'))

    def test_no_spare_or_missing_link(self):
        plan=batch.plan(*range(5))
        self.assertRaises(ValueError,batch.stages,plan|dict(FORKSPARE=()))
        del plan['FORKMOVEZERO']
        self.assertRaises(ValueError,batch.stages,plan)

    def test_pin_conflict(self):
        with patch.dict(batch.SEEDS,{'LASTSPAN':'different'}):
            self.assertRaises(ValueError,batch.stages,batch.plan(*range(5)))

    def test_no_wrong_or_replaced_report(self):
        raw=b'report\n'
        pin=sha256(raw).hexdigest()
        with TemporaryDirectory() as work:
            dest=Path(work)/'sample'
            self.assertRaises(ValueError,batch.publish,dest,raw[:-1],pin)
            self.assertFalse(dest.exists())
            batch.publish(dest,raw,pin)
            self.assertEqual(dest.read_bytes(),raw)
            self.assertRaises(FileExistsError,batch.publish,dest,raw,pin)
