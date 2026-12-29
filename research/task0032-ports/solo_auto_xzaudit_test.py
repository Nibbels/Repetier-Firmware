"""X44 inventory cache including changed inputs, ordering and mutation controls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import Mock,patch

import solo_auto_xzaudit as xz


def output(n):
    return (f'X44_XZ_TARGETS 1641 {xz.TARGETS}\n'
            'X44_PENDING []\n'
            f'X44_E_WAIT {n} (((0, 36, 40), 2470), 11) releaseProof=False\n'
            f'X44_XZ_MATCH {n} controlsPerImage 334 remaining (0, 0) releaseProof=False\n').encode()


class Records(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.paths = [self.root/str(i) for i in range(4)]
        self.helper = self.root/'previous.py'
        for path in [*self.paths,self.helper]:
            path.write_bytes(path.name.encode())
        self.run_check = Mock(return_value=output(4))

    def verify(self,paths=None,refresh=False):
        return xz.run(self.paths if paths is None else paths,self.root,self.run_check,
                      root=self.root,refresh=refresh)

    def test_exact_repeat(self):
        lines,key,hit = self.verify()
        self.assertFalse(hit)
        self.assertEqual(self.verify(),(lines,key,True))
        self.run_check.assert_called_once()
        self.assertEqual(self.verify(refresh=True),(lines,key,False))
        self.assertEqual(self.run_check.call_count,2)

    def test_changes(self):
        keys = {self.verify()[1],self.verify(self.paths[::-1])[1]}
        self.helper.write_bytes(b'changed')
        keys.add(self.verify()[1])
        self.paths[0].write_bytes(b'changed')
        keys.add(self.verify()[1])
        with patch.object(xz.platform,'python_version',return_value='different'):
            keys.add(self.verify()[1])
        self.run_check.return_value = output(2)
        keys.add(self.verify(self.paths[:2])[1])
        self.assertEqual(len(keys),6)
        self.assertEqual(self.run_check.call_count,6)

    def test_changed_record(self):
        self.verify()
        path, = self.root.glob('*.xz.json')
        record = path.read_bytes()
        for bad in (record[:-1],record+b' ',record.replace(b'334 ',b'325 '),
                    record.replace(b'schema":1',b'schema":2'),b'!'*4097):
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.verify()
        self.run_check.assert_called_once()
        self.assertFalse(self.verify(refresh=True)[2])
        self.assertEqual(path.read_bytes(),record)

    def test_reject_incomplete(self):
        for old in (b'1641',xz.TARGETS.encode(),b'[]',b'2470',b'334',b'(0, 0)',b'False'):
            self.run_check.return_value = output(4).replace(old,b'other')
            with self.assertRaises(ValueError):
                self.verify()
        with self.assertRaises(ValueError):
            self.verify(self.paths[:3])
        self.assertFalse(list(self.root.glob('*.xz.json')))

    def test_input_changed_while_running(self):
        def changed(*args):
            self.helper.write_bytes(b'changed')
            return output(4)
        self.run_check.side_effect = changed
        with self.assertRaises(ValueError):
            self.verify()
        self.assertFalse(list(self.root.glob('*.xz.json')))


if __name__=='__main__':
    main()
