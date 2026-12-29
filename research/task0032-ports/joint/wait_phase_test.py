"""Timer0 compare phases and shifted TX start bounds."""
from unittest import TestCase

from joint import wait_phase as w


class Phase(TestCase):
    def test_flag_grid(self):
        actual = {}
        for counter in range(256):
            last = max(t for t in range(-18200,-1719) if t%64==0 and
                       (212+t//64)%256==counter)
            self.assertEqual(last,w.compare_flag(counter))
            if last>=-2100:
                actual[counter] = last
        self.assertEqual(list(actual),list(range(180,186)))
        for v in (-1,256,2.0,False):
            self.assertRaises(ValueError,w.compare_flag,v)

    def test_no_blocker(self):
        for old in range(180,185):
            flag = w.compare_flag(old)
            for earlier in (0,1,2):
                at = -2100+earlier*87
                for gap in range(1,6):
                    self.assertLess(max(at,flag)+gap,-1785)
        for x in range(1,33):
            for s in range(-489,-485):
                self.assertLess(s+x-1280+5,w.compare_flag(185))

    def test_with_blocker(self):
        selections = set()
        for old in range(180,186):
            flag = w.compare_flag(old)
            for t in range(-2100,flag):
                for gap in range(1,6):
                    a = t+74+gap
                    if a>=flag and -1785<=a<=-1720:
                        selections.add((old,t))
        self.assertEqual({old for old,t in selections},{183,184,185})
        self.assertTrue(all(-1864<=t<=-1795 for old,t in selections))
        starts = set()
        for _,t in selections:
            for release in range(-2100,t+1):
                u = max(t+42,release+640)
                starts.add(u)
                self.assertLessEqual(max(u+640,-532+42),-490)
                self.assertGreater(u+1280,-486)
        self.assertEqual((min(starts),max(starts)),(-1460,-1155))
        self.assertEqual(w.phase_check()['second'],[-820,-490])

    def test_prefix(self):
        self.assertEqual(w.next_tx(-2100,2),-1921)
        self.assertEqual(w.next_tx(-2100,3),-1834)
        self.assertLess(w.next_tx(-2100,3),-1785)
        self.assertGreaterEqual(w.next_tx(-2000,3),-1785)
