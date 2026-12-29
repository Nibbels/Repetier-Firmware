"""Refuse incomplete gate output, swapped archives and unconstrained pair results."""
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch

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

    def test_pending_addresses(self):
        symbols = ('00000000 00000004 T caller\n00000002 00000002 t alias\n'
                   '00000000 00000010 B ignored\n')
        rows = v.inventory.pending(bytes.fromhex('809180930092'),{0,2,4},symbols)
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0],dict(labels=(),stores=['0x4'],loads=[]))
        self.assertEqual(rows[1],dict(labels=(('0x0','caller'),('0x2','alias')),
                                      stores=['0x2'],loads=[]))
        self.assertEqual(rows[2],dict(labels=(('0x0','caller'),),stores=[],loads=['0x0']))
        self.assertEqual(v.inventory.pending(b'',set(),symbols),[])

    def test_unreviewed_order(self):
        manifest = v.inventory.DURABLE
        candidate = next(iter(v.inventory.ARCHIVES))
        class Input:
            def __init__(self,value):
                self.value = value
            def read_bytes(self):
                return self
            def hexdigest(self):
                return self.value
        with patch.object(v.inventory,'sha256',lambda data:data), \
             patch.object(v.inventory,'ProcessPoolExecutor',side_effect=AssertionError):
            for batch in (manifest[::-1],candidate,manifest+candidate[::-1],manifest+manifest):
                with self.assertRaisesRegex(ValueError,'unreviewed or swapped'):
                    v.inventory.run(list(map(Input,batch)))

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
