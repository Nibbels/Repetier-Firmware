"""Linked X44 trials of command-normalized deep-queue allowance limits."""
from copy import deepcopy
from functools import partial
from unittest.mock import patch
import solo_reserve_run as replay

IMAGES={
    'cap8':('81991e6ddae1faed00171185e1189dd13922b573d24cbb8d28b721e9d6943e22',247324,
            '6a427adcb64fa963aac329faac56686e37a7443aaa183c64a8897950c88a8a14'),
    'cap12':('05276d2ae49b9b1df5eab0bac4cce35daf5e395fce561508a6b722511e5102f5',247336,
             'af0aa0f9222d93fcca9094b3907b1c26946bd067f9764137b578b72a8175d84a'),
    'cap16':('f66cc4fb7047a64a8407260b34331825169848105d4b3b30832bf70bd5e7c02b',247336,
             '5bae0a2a3cbab5e55e30478ec339ae704e62c6670f6159b6553c38c53f6b9581')
}
SITES={'cap8':(0x2a302,0x15204),'cap12':(0x1707a,0x28498),'cap16':(0x1707a,0x28498)}



class BothOrders(replay.Combined):
    """Check that the next masked write erases the cap16 compare ambiguity."""
    shadow=None
    resolved=None

    def boundary(self,pc):
        if self.shadow is not None:
            assert self.irq[-1][0]==17 and not self.flag(7) and not self.mem[0x6e]&2
            self.shadow.advance(self.cy-self.zero)
            assert self.shadow.events[2][-1]==139213937
        return super().boundary(pc)

    def read(self,a):
        assert self.shadow is None or a!=0x35
        return super().read(a)

    def write(self,a,v):
        if a==0x35 and v==2 and self.t0 and self.cy-self.zero==139213937:
            assert self.resolved is self.shadow is None and self.pc==0x2ee26
            assert self.irq[-1][0]==17 and not self.flag(7) and not self.mem[0x6e]&2
            now=self.cy-self.zero
            self.t0.advance(now)
            self.shadow=deepcopy(self.t0)
            self.shadow.clear(2,now,'W1C',masked_start_order='event-wins')
            clear=type(self.t0).clear

            def other(timer,mask,at,reason):
                assert timer is self.t0 and (mask,at,reason)==(2,now,'W1C')
                clear(timer,mask,at,reason,masked_start_order='clear-wins')
            with patch.object(type(self.t0),'clear',other):
                super().write(a,v)
            assert self.shadow.flags&2 and not self.t0.flags&2
            self.resolved={'at':now}
            return
        if self.shadow is not None:
            assert not self.flag(7) and not self.mem[0x6e]&2 and a!=0x6e
            now=self.cy-self.zero
            if a==0x47:
                assert self.pc==0x2ee80 and 'change' not in self.resolved
                self.shadow.write_ocr(0,v,now)
                self.resolved.update(change=now,ocr=v)
            if a==0x35:
                assert self.pc==0x2ee84 and v==2 and 'change' in self.resolved
                self.shadow.clear(2,now,'W1C')
                super().write(a,v)
                for key in ('now','ticks','ocr','flags','pending','events','retained_matches'):
                    assert getattr(self.shadow,key)==getattr(self.t0,key),key
                assert not self.t0.flags&2 and self.t0.next_flag(2)==self.shadow.next_flag(2)>now
                self.resolved.update(clear=now,next=self.t0.next_flag(2))
                print('DIVERGENCE_ENDED',self.resolved,flush=True)
                self.shadow=None
                return
        super().write(a,v)

    def record(self,bank):
        assert self.shadow is None and self.resolved and 'clear' in self.resolved
        return dict(super().record(bank),maskedCompare=self.resolved)


if __name__=='__main__':
    group=replay.group
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in IMAGES
        replay.planner,replay.advance,replay.guards=replay.addresses(root)
        with patch.object(replay.trial,'pauses',(200,275,500),create=True), \
             patch.object(replay.Watch,'boundary',group.Pause.boundary):
            recorder=BothOrders if name=='cap16' else replay.Combined
            group.run(partial(recorder,ms=0,planner=replay.planner),args,root,target)
