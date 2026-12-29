from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from joint import wait_observe as o


class Observer(TestCase):
    def test_header_identity(self):
        name = 'EepromZoneStorage.h'
        header = b'#line 1 "/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/EepromZoneStorage.h"\n'
        with TemporaryDirectory() as work, ZipFile(BytesIO(),'w') as archive:
            root = Path(work)
            (root/'Repetier').mkdir()
            local = root/'Repetier'/name
            local.write_bytes(b'body\n')
            raw = header+local.read_bytes()
            archive.writestr('RF2000-X44/build/sketch/'+name,raw)
            self.assertEqual(o.header(archive,root,'Storage'),(name,raw))
            local.write_bytes(b'body\r\n')
            with self.assertRaises(ValueError):
                o.header(archive,root,'Storage')
            with self.assertRaises(ValueError):
                o.header(archive,root,'Unexpected')

    def test_bad_bank_rejected_before_compilation(self):
        with patch.object(o.subprocess,'run') as invoke:
            with self.assertRaises(ValueError):
                o.archived_bank(bytes(4096),None,archive=None)
            invoke.assert_not_called()

    def test_writes_forwarded_with_pre_write_state(self):
        cpu = o.Observed.__new__(o.Observed)
        cpu.mem = bytearray(0x1690)
        cpu.cy,cpu.pc,cpu.obs = 327,0x2a02e,[]
        cpu.mem[o.HEAD],cpu.mem[o.TAIL],cpu.mem[o.COUNT] = 62,59,12
        cpu.mem[o.ACTIVE:o.ACTIVE+2] = bytes([99,12])
        def store(a,v):
            cpu.mem[a] = v
        with patch.object(o.Pause,'write',side_effect=store) as write:
            cpu.write(0x600,32)
            cpu.write(o.HEAD,5)
            self.assertEqual(write.call_count,2)
            self.assertEqual(cpu.mem[0x600],32)
            self.assertEqual(cpu.mem[o.HEAD],5)
            self.assertEqual(cpu.obs,[(327,0x2a02e,o.HEAD,5,62,59,12,99,12)])
        with patch.object(o.Pause,'boundary',side_effect=(True,False,False)):
            self.assertTrue(cpu.boundary(0xe438))
            self.assertFalse(cpu.boundary(0xe438))
            self.assertFalse(cpu.boundary(0xe43a))
        self.assertEqual(cpu.obs[1:],[(327,0xe438,-1,0,5,59,12,99,12)]*2)

    def test_separate_record(self):
        with TemporaryDirectory() as work, patch.object(o.Pause,'record',return_value={'ms':0}) as base:
            cpu = o.Observed.__new__(o.Observed)
            cpu.obs,cpu.side = [(1,2,3)],Path(work)/'pause-0.obs'
            self.assertIs(cpu.record(b''),base.return_value)
            self.assertEqual(cpu.side.read_bytes(),b'[[1,2,3]]\n')
            with self.assertRaises(FileExistsError):
                cpu.record(b'')
