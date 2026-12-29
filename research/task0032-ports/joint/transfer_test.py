"""One reviewed date byte is the entire exception."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from joint import transfer as t


class Transfer(unittest.TestCase):
    def test_exact_flash(self):
        def image(digit):
            data = bytearray(247996)
            data[0x1191] = ord(digit)
            return SimpleNamespace(text_size=247316,flash=data,symbols=b'X44')
        a,b = image('7'),image('8')
        t.compare(a,b)
        for indices in ((b,a),(a,a),(b,b),(a,image('9'))):
            with self.assertRaises(ValueError):
                t.compare(*indices)
        for p in (0,0x1190,0x1192,247315,247316,247995):
            other = image('8')
            other.flash[p] ^= 1
            with self.assertRaises(ValueError):
                t.compare(a,other)
        for field,value in (('symbols',b'other'),('text_size',247315),('flash',b'')):
            other = image('8')
            setattr(other,field,value)
            with self.assertRaises(ValueError):
                t.compare(a,other)

    def test_checkout(self):
        with TemporaryDirectory() as name:
            path = Path(name)
            folder = path/'Repetier'
            folder.mkdir()
            for n in range(204):
                (folder/str(n)).write_text(str(n))
            files = {'Repetier/'+str(n):t.run.digest(folder/str(n)) for n in range(204)}
            with (patch.object(t.subprocess,'check_output',side_effect=[t.CANDIDATE,t.TREE]*4),
                  patch.object(t,'CONTENT',t.builds.fingerprint(files))):
                t.sources(path,t.CANDIDATE)
                (folder/'6').write_text('7')
                with self.assertRaises(ValueError):
                    t.sources(path,t.CANDIDATE)
                (folder/'6').write_text('6')
                (folder/'more').write_text('0')
                with self.assertRaises(ValueError):
                    t.sources(path,t.CANDIDATE)
                (folder/'more').unlink()
                with self.assertRaises(ValueError):
                    t.sources(path,t.replay.cache.SOURCE)

    def test_report(self):
        with TemporaryDirectory() as name:
            path = Path(name)/'input.json'
            path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'Expected X44 verification'):
                t.inputs(None,None,None,None,path)


if __name__=='__main__':
    unittest.main()
