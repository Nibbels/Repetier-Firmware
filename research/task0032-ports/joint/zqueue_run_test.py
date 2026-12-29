"""Disjoint projection of the two Z positions, heater and STEP."""
from unittest import TestCase
from unittest.mock import patch

from joint import zqueue_run as q


class Projection(TestCase):
    def setUp(self):
        points = [['0xec26','0xe438',10196,[]],['0xec24','0x1f412',20,[]],
                  ['0x2d216','0xe434',5,[]],['0x2d216','0xe438',10196,[]],
                  *[['0xe7a8',pc,10196,[]] for pc in ('0xe438','0xf08c','0x2b4f8')],
                  ['0xe802','0xe438',16,[]]]
        self.base = dict(open=[8,51021],timerBounds=dict(byPair=points))
        self.warm = dict(prior=[8,51021],open=[7,51016],changes=[['0x2d216','0xe434',5,0]])
        self.active = dict(prior=[7,51016],ageAndCapacity=[6,40820],plusClear=[3,10232])

    def test_disjoint(self):
        row = q.project(self.base,self.warm,self.active)
        self.assertEqual(row['removed'],[2,10216])
        self.assertEqual(row['queue'],[6,40805])
        self.assertEqual(row['warm'],[5,40800])
        self.assertEqual(row['ageAndCapacity'],[4,30604])
        self.assertEqual(row['plusClear'],[1,16])

    def test_overlapping(self):
        for key in ('0xec24','0xec26'):
            self.warm['changes'] = [[key,'0xe438',10196,10191]]
            self.assertRaises(AssertionError,q.project,self.base,self.warm,self.active)
        self.assertRaises(AssertionError,q.project,self.base,self.warm|dict(changes=[]),self.active)

    def test_changed_rows(self):
        for key in ('prior','ageAndCapacity','plusClear'):
            bad = self.active|{key:[1,1]}
            self.assertRaises(AssertionError,q.project,self.base,self.warm,bad)
        self.base['timerBounds']['byPair'][0][2] = 10195
        self.assertRaises(AssertionError,q.project,self.base,self.warm,self.active)
        self.base['timerBounds']['byPair'][1][2] = 21
        self.assertRaises(AssertionError,q.project,self.base,self.warm,self.active)

    def test_profile(self):
        missing = dict(wait=320,conditional=True,releaseProof=False,
                       stock=dict(maxTarget=230,margin=90,pairs=53360))
        with patch.object(q.sense,'check',return_value=missing):
            self.assertRaises(AssertionError,q.profiles,None)
