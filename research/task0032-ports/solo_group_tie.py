"""Resolve a masked first W1C on the wet 3b probe only if both orders converge."""
from copy import deepcopy
from unittest.mock import patch
from solo_group_stop import Stop, group


class Tie(Stop):
    at_clock=123430833
    first_pc,change_pc,last_pc=0x2efb0,0x2f00a,0x2f00e
    shadow=None
    tie_info=None
    def send(self):
        # Only the unbranched wet route is needed here.
        return group.Ramp.send(self)

    def boundary(self,pc):
        if self.shadow is not None:
            assert not self.flag(7) and not self.mem[0x6e]&2
            assert self.irq[-1][0]==17
            self.shadow.advance(self.cy-self.zero)
            assert self.shadow.events[2][-1]==self.tie_info['at']
        return super().boundary(pc)

    def read(self,a):
        assert self.shadow is None or a!=0x35
        return super().read(a)

    def write(self,a,v):
        if a==0x35 and v==2 and self.t0 and self.cy-self.zero==self.at_clock:
            assert self.pc==self.first_pc and self.tie_info is None and self.irq[-1][0]==17
            assert not self.flag(7) and not self.mem[0x6e]&2
            now=self.cy-self.zero
            self.t0.advance(now)
            self.shadow=deepcopy(self.t0)
            self.tie_info=dict(at=now,old=self.t0.ocr[0],counter=self.t0.counter,
                           previous=self.t0.pending[2],history=len(self.t0.clears))
            method=type(self.t0).clear
            def choose(timer,mask,cycle,reason):
                assert timer is self.t0 and (mask,cycle,reason)==(2,now,'W1C')
                method(timer,mask,cycle,reason,masked_start_order='clear-wins')
            self.shadow.clear(2,now,'W1C',masked_start_order='event-wins')
            with patch.object(type(self.t0),'clear',choose):
                super().write(a,v)
            assert not self.t0.flags&2 and self.shadow.flags&2
            return
        if self.shadow is not None:
            assert not self.flag(7) and not self.mem[0x6e]&2 and a!=0x6e
            now=self.cy-self.zero
            if a==0x47:
                assert self.pc==self.change_pc and 'ocr' not in self.tie_info
                self.shadow.write_ocr(0,v,now)
                self.tie_info.update(ocr=v,change=now)
            if a==0x35:
                assert self.pc==self.last_pc and v==2 and 'ocr' in self.tie_info
                super().write(a,v)
                self.shadow.clear(2,now,'W1C')
                for k in ('now','ticks','ocr','flags','pending','events','retained_matches'):
                    assert getattr(self.shadow,k)==getattr(self.t0,k),k
                assert not self.t0.flags&2 and self.t0.next_flag(2)==self.shadow.next_flag(2)>now
                self.tie_info.update(clear=now,next=self.t0.next_flag(2),
                    histories=[t.clears[self.tie_info['history']:] for t in (self.t0,self.shadow)])
                print('CONVERGED',self.tie_info,flush=True)
                self.shadow=None
                return
        super().write(a,v)

    def record(self,bank):
        assert self.shadow is None and self.tie_info and 'clear' in self.tie_info
        return dict(super().record(bank),tie=self.tie_info)


if __name__=='__main__':
    args,root,target=group.inputs()
    assert group.identify(root)=='3b'
    group.run(Tie,args,root,target)
