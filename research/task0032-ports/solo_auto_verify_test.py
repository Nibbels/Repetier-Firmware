"""Refuse incomplete gate output, swapped archives and unconstrained pair results."""
from copy import deepcopy
from unittest import TestCase, main

import solo_auto_verify as v


class Checks(TestCase):
    def setUp(self):
        self.pair = ('a','b')
        gate = dict(sharedChecks={k:True for k in v.SHARED},
                    boardChecks={b:{k:True for k in v.BOARD_CHECKS} for b in v.BOARDS},
                    releaseProof=True,physicalAcceptance=False,negativeMutationCases=417)
        self.p0 = dict(merge='test',archiveSha256='a',releaseProof=True,
                       archiveFailures=[],p0SoftwareGate=gate)
        self.native = dict(testedMerge='test',arduinoSha256='a',nativeSha256='b',
                           boards={b:dict(allDifferencesResolved=True,changedBytes=5) for b in v.BOARDS},
                           negativeChecks=sorted(v.COMPARISON))

    def test_p0(self):
        self.assertEqual(v.check_p0(self.p0,'test','a')['passed'],48)
        for key,bad in (('archiveFailures',['bad']),('releaseProof',False),('merge','old')):
            with self.assertRaises(AssertionError):
                v.check_p0(self.p0|{key:bad},'test','a')
        for key,bad in (('physicalAcceptance',True),('negativeMutationCases',416),
                        ('boardChecks',{}),('sharedChecks',{k:True for k in range(3)})):
            updated = deepcopy(self.p0)
            updated['p0SoftwareGate'][key]=bad
            with self.assertRaises(AssertionError):
                v.check_p0(updated,'test','a')
        board = self.p0['p0SoftwareGate']['boardChecks']['RF2000-X44']
        key = next(iter(board))
        board['substituted']=board.pop(key)
        with self.assertRaises(AssertionError):
            v.check_p0(self.p0,'test','a')
        board[key]=not board.pop('substituted')
        with self.assertRaises(AssertionError):
            v.check_p0(self.p0,'test','a')

    def test_archived_reference(self):
        old = deepcopy(self.p0)
        old.update(merge=v.cache.SOURCE,archiveSha256=v.inventory.DURABLE[0])
        old['p0SoftwareGate']['negativeMutationCases']=414
        def check(data):
            return v.check_p0(data,data['merge'],data['archiveSha256'])
        self.assertEqual(check(old)['negative'],414)
        for key in ('merge','archiveSha256'):
            with self.assertRaises(AssertionError):
                check(old|{key:'unreviewed'})
        old['p0SoftwareGate']['negativeMutationCases']=413
        with self.assertRaises(AssertionError):
            check(old)

    def test_native(self):
        self.assertEqual(v.check_native(self.native,'test',self.pair)['negative'],6)
        with self.assertRaises(AssertionError):
            v.check_native(self.native,'test',self.pair[::-1])
        with self.assertRaises(AssertionError):
            v.check_native(self.native|{'negativeChecks':6*['substituted']},'test',self.pair)
        self.native['boards']['RF2000-X44']['allDifferencesResolved']=False
        with self.assertRaises(AssertionError):
            v.check_native(self.native,'test',self.pair)


if __name__=='__main__':
    main()
