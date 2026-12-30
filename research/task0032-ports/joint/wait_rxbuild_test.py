from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxbuild as b


class Build(TestCase):
    def test_scoped_pins(self):
        before = b.audit.ELF,b.audit.CI_SHA,b.win.watch.PINS
        def prepare(archive,root):
            self.assertEqual(archive,Path('current'))
            self.assertFalse(root.exists())
            self.assertEqual(b.audit.ELF,b.CURRENT['ELF'])
            self.assertEqual(b.audit.CI_SHA,b.CURRENT['CI_SHA'])
            self.assertEqual(b.win.watch.PINS,b.PINS)
            self.assertNotEqual(b.audit.ELF,before[0])
            self.assertNotEqual(b.win.watch.PINS,before[2])
        with patch.object(b.audit,'prepare',side_effect=prepare),patch.object(b.win,'capture') as capture:
            b.run(1,2,3,4,Path('current'),6)
            args = capture.call_args.args
            self.assertEqual(args[:4],(1,2,3,4))
            self.assertEqual(args[5:],(Path('current'),6))
            self.assertFalse(args[4].parent.exists())
        self.assertEqual((b.audit.ELF,b.audit.CI_SHA,b.win.watch.PINS),before)

    def test_changed_archive(self):
        with patch.object(b.win,'capture') as capture:
            with self.assertRaises((ValueError,AssertionError)):
                b.run(None,None,None,None,Path(__file__),None)
            capture.assert_not_called()
