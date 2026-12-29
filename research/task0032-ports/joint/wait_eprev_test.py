"""Counter sampling, programming order and offsets for the preceding E pulse."""
from unittest import TestCase

from joint import wait_eprev as p


class Previous(TestCase):
    def test_offsets(self):
        for old,new,selection,due in ((185,225,-1727,832),(201,241,-703,1856)):
            access = [(0xda80,184,new-37),(0xd996,188,new),(0xd99a,190,2)]
            row = p.verify(old,new,access)
            self.assertEqual((row['selection'],row['reti'],row['nextFlag']),
                             (selection,selection+231,due))
            self.assertEqual(row['nextFlag']-selection,2559)
            for i,event in enumerate(access):
                for j in range(3):
                    changed = list(event)
                    changed[j] += 1
                    self.assertRaises(AssertionError,p.verify,old,new,
                                      access[:i]+[tuple(changed)]+access[i+1:])
            self.assertRaises(AssertionError,p.verify,old,new,access[:2])
            self.assertRaises(AssertionError,p.verify,old,new,access[::-1])
            self.assertRaises(AssertionError,p.verify,old,466-new,access)
