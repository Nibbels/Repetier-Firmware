"""X44 #3000. PyPy 3.11, Linux. Inputs as solo_focus_pair plus both current trace directories.

35798809 2992.zip boot.hex avr-objdump 2995.zip 3000.zip windows stream fresh-output
"""
from functools import partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_pair as pair,solo_window as window
from joint.solo_window_pins import PINS as LOST

route = pair.route
PINS = pair.PINS | LOST


class Observe:
    def write(self,a,v):
        if 0xa35<=a<=0xa45 or a in (0x47,0x6e):
            self.changed = True
        super().write(a,v)

    def boundary(self,pc):
        # Read the published state before interrupt selection, even at RETI.
        if self.changed and self.flag(7):
            p,h = struct.unpack_from('<hH',self.mem,0xa35)
            i,w,d,drain,advance = struct.unpack_from('<IIbBB',self.mem,0xa3a)
            self.debt.append([self.cy,pc,p,h,i,w,d,drain,advance,self.mem[0x6e],
                              self.next_a,self.nete,len(self.eBook)])
            self.changed = False
        action = super().boundary(pc)
        if not action and len(self.commands)==222 and pc in (
                0xb346,0x9fe0,0xa046,0x2eeb0,0xa04a,0xb352,0xb358):
            if pc!=0x9fe0 or not self.mem[0x168f]:
                p,h = struct.unpack_from('<hH',self.mem,0xa35)
                z = struct.unpack_from('<ii',self.mem,0x46a)
                self.waits400.append([self.cy,pc,self.mem[0x168f],p,h,*z,self.r[24],self.mem[0x6e]])
        return action


class Contour(Observe,pair.focus.Focused):
    pass


class Lost(Observe,window.Trial):
    pass


class Branch(pair.Branch):
    batches_to_run = (('steady','ack','aligned'),('pause','gap','fault'))

    def replay(self,pc,name):
        out = self.out
        prior = self.img.flash.reads
        self.changed,self.debt,self.waits400 = True,[],[]
        if name in window.POLL:
            self.__class__ = Lost
            self.configure_link(name)
        else:
            self.__class__ = Contour
            self.setup_focus(name)
        try:
            self.run(pc,170000000)
        except route.cold_boot.Done:
            assert self.img.flash.reads>prior>0
            raw = (json.dumps(self.record(self.ee),separators=(',',':'))+'\n').encode()
            assert raw==(Branch.roots[name]/name).read_bytes()
            (out/name).write_bytes(raw)
            (out/(name+'.e')).write_text(json.dumps([self.waits400,self.debt],separators=(',',':'))+'\n')
        else:
            raise AssertionError('Incomplete route')


def run(source,previous,loader,objdump,old,candidate,windows,stream,out):
    pair.pair.solo_compare.verify(old,pair.CI)
    pair.pair.solo_compare.verify(candidate,pair.ARDUINO)
    assert sorted(n for batch in Branch.batches_to_run for n in batch)==sorted(PINS)
    out.mkdir()
    Branch.out,Branch.reference = out,None
    Branch.roots = {n:stream if n in window.POLL else windows for n in PINS}
    with patch.object(route.base,'image',partial(pair.image,old)), \
            patch.object(route.start,'synthetic',partial(pair.bank.commissioned,archive=previous)), \
            patch.object(pair,'PINS',PINS):
        try:
            route.simulate(source,previous,loader,objdump,candidate,'mesh',out/'unexpected',
                           pair.IMAGES[0]['PINS'],0x3b2ec,Branch)
        except pair.Finished:
            print('X44 6 matched, releaseProof=False')
        else:
            raise AssertionError('Missing fork')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
