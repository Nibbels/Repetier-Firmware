from unittest import TestCase
from joint import solo_native_contours as native


class NativeContours(TestCase):
    def test_pairs_cover_every_profile(self):
        groups=native.batches(())
        self.assertEqual(list(map(len,groups)),[2,2,2])
        self.assertEqual([n for group in groups for n in group],list(native.pins))

    def test_selective_repeat(self):
        self.assertEqual(native.batches(['gap']),(('gap',),))
        for names in (['gap','gap'],['unknown'],['steady','ack','pause','steady']):
            self.assertRaises(ValueError,native.batches,names)
