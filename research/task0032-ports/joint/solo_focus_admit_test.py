from unittest import TestCase

from joint import solo_focus_admit_check as audit


class Opportunity(TestCase):
    def test_priority(self):
        h=dict(origin=10,last=[1450],hist={'100':1,'1340':1},
               maxima={'0':[100,10,110,2,4,0,26,0],
                       '26':[1340,110,1450,4,6,26,25,0]},
               wide=[[110,1450,4,6,26,25,0]])
        events={110:26,900:17,1450:25}
        self.assertEqual(audit.grid(h,events,[],True)['wide'],1)
        self.assertRaises(AssertionError,audit.grid,h,events,[],False)
        events[900]=25
        self.assertRaises(AssertionError,audit.grid,h,events,[],True)
        del events[900]
        h['wide']=[]
        self.assertRaises(AssertionError,audit.grid,h,events,[],True)

    def test_clip(self):
        h=dict(origin=10,last=[1450],hist={'100':1,'1340':1},wide=[[110,1450]])
        self.assertEqual(audit.upper(h,11,110),132)
        self.assertEqual(audit.upper(h,111,111),1372)
        self.assertEqual(audit.upper(h,203,1000),1280)
        self.assertEqual(audit.upper(h,204,1450),1279)
        self.assertRaises(AssertionError,audit.upper,h,10,1450)
        self.assertRaises(AssertionError,audit.upper,h,11,1451)

    def test_child_keeps_output_directory(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from joint import solo_focus_admit as run

        # After the shared prefix, the CPU no longer inherits Branch.out.
        child=object.__new__(run.Measure)
        child.setup_focus('pause')
        child.global_irq.observe(11,2,0,72)
        child.rx_irq.observe(11,2,0,72)
        self.assertFalse(hasattr(child,'out'))
        source={'focus':'pause'}
        with TemporaryDirectory() as folder, patch.object(run.pair.Branch,'out',Path(folder),create=True), \
                patch.object(run.pair.focus.Focused,'record',return_value=source):
            self.assertIs(child.record(None),source)
            report=json.loads((Path(folder)/'pause.gaps').read_bytes())
            self.assertEqual(report['globalIrq']['origin'],11)
            self.assertEqual(report['rxIrq']['last'],[11,2,0,72])
            self.assertEqual(report['status'],0)
