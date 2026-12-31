from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkfgboot as p


class ForkFgBoot(TestCase):
    def row(self,t,**values):
        return dict(at=t,enabled=1,skip=False,irq=0,pc=p.HEAD,sp=8687,
                    last17=[t-400,t-380,t-5],compa=[[t-201,t-180,t-1]])|values

    def test_boundaries(self):
        t=p.FIRST
        rows=[self.row(t),self.row(t+1,pc=123),self.row(t+2,pc=124,last17=[0,5,10]),
              self.row(t+3,pc=125,last17=[0,5],irq=1)]
        group={r['at']:r for r in rows}
        self.assertEqual(p.validate(0,group),[1,1,1,1])
        self.assertRaises(ValueError,p.validate,200,group)
        self.assertRaises(ValueError,p.validate,0,dict(reversed(group.items())))

    def test_reject(self):
        t=p.FIRST
        for changes in (dict(at=t+1),dict(enabled=0),dict(skip=True),dict(irq=1),dict(sp=8686),
                        dict(pc=1,last17=[1,2],irq=1,compa=[[1,2,t-6]]),
                        dict(pc=1,last17=[1,2,t-6],compa=[[1,2,t-7]])):
            self.assertRaises(ValueError,p.validate,0,{t:self.row(t,**changes)})

    def test_pair(self):
        t=p.boot.motion.CUTS[0][0]
        image=bytes(8736)
        row=self.row(t,memory=sha256(image).hexdigest())
        data=(json.dumps({t:row},sort_keys=True)+'\n').encode()
        pin=sha256(data).hexdigest()
        with TemporaryDirectory() as path,patch.object(p.boot,'checked',return_value=row):
            base=Path(path)
            (base/'0.json').write_bytes(data)
            (base/f'0-{t}').write_bytes(image)
            self.assertEqual(p.read(base,0,pin),{t:row})
            self.assertRaises(ValueError,p.read,base,0,'0'*64)
            (base/f'0-{t}').write_bytes(image[:-1])
            self.assertRaises(ValueError,p.read,base,0,pin)

    def test_wrap(self):
        t=p.boot.motion.prior.CUTS[-1]+p.tc.p.C
        mem=bytearray(8704)
        mem[0x168d]=35
        self.assertEqual(p.label(mem,[]),190)
        mem[0x168d]=1
        self.assertEqual(p.label(mem,[(t+1,20,19,0)]*46),236)
        mem[0x168d]=2
        self.assertEqual(p.label(mem,[(t+1,20,19,0)]*46),237)
