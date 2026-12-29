"""X44 #2995, one prepared shift, two linked UDRE selections in one Timer1."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_tx as t

w = t.w
FIRST = 0xe7a4
# Own clocks up to the second selection for the four pulses, excluding UDRE.
OWN = dict(negative=596,positive=605,unwindNegative=596,unwindPositive=605)
# UDR already buffered at entry, first byte still in the ring at entry.
PREFIX = {61:b'\r\n',74:b'\r\n',78:b':1',84:b'1\r'}


def plan(name,tx,tail,*,own=OWN):
    if name not in own:
        raise ValueError('Expected a Z pulse case')
    head,mark = t.layout(tx,tail)
    if not tx:
        return 0,None
    prior = t.zmove_wait.selected(head,(tail-1)&63,mark)
    assert prior==(78 if tx in (78,84) else 74)
    assert t.zmove_wait.selected(head,(tail-1)&63,mark,1)==tx
    origin = own[name]+prior-t.FRAME
    assert 0<origin<165<165+42<origin+t.FRAME
    return prior,origin


class Train(t.Nested):
    own = OWN

    def uart(self,tx,tail):
        super().uart(tx,tail)
        if tx:
            byte,first = PREFIX[tx]
            self.put(t.UDR,byte)
            self.put(t.TAIL,(tail-1)&63)
            self.put(t.RING+self.get(t.TAIL),first)

    def select_tx(self):
        # The second transfer is forced by the first one and the UDR store.
        assert self.cy==self.first_shift+t.FRAME and self.get(t.A)==0
        assert self.prior_writes==[(42,PREFIX[self.tx][1])]
        assert self.get(t.UDR)==self.prior_writes[0][1]
        assert self.get(t.TAIL)==self.second_tail
        super().select_tx()

    def boundary(self,pc):
        if self.prior and not self.prior_trace:
            if self.in_tx:
                if pc!=FIRST:
                    return self.inside_tx()
                self.leave_tx(self.first_at,self.prior)
                self.prior_trace,self.tx_trace = self.tx_trace,[]
                self.prior_writes,self.writes_tx = self.writes_tx,[]
            else:
                if not self.shifted and self.cy>=self.first_shift:
                    assert self.trace[-1][1]<self.first_shift
                    assert self.get(t.A)==0 and self.get(t.UDR)==PREFIX[self.request][0]
                    self.put(t.A,t.READY)
                    self.shifted = True
                if pc==FIRST:
                    assert self.shifted and self.cy==165
                    assert self.trace[-2:]==[(0xe7a0,163),(0xe7a2,164)]
                    self.first_at = self.start_tx = self.cy
                    return self.enter_tx(pc)
                # The NOP immediately after SEI still executes.
                assert not self.flag(7) or pc==0xe7a2
        if self.prior and self.prior_trace and self.site is None:
            assert self.get(t.A)==0 and self.cy<=self.first_shift+t.FRAME
            assert (pc==w.CLI)==(self.cy==self.first_shift+t.FRAME)
        return super().boundary(pc)

    def run_case(self,name,tx,tail=63,resume=False):
        self.prior,self.first_shift = plan(name,tx,tail,own=self.own)
        self.second_tail,self.shifted = tail,False
        self.prior_trace,self.prior_writes = [],[]
        row = super().run_case(name,tx,tail,resume)
        assert row['pulse'] and self.start_tx==self.own[name]+self.prior
        assert row['clock']+row['counter']==89 and row['counter']==self.start_tx+self.entry_counter
        assert row['tail']==(tail+bool(t.DATA[tx]))&63
        assert bool(self.prior_trace)==bool(tx)==self.shifted
        row.update(prior=self.prior,firstAt=self.first_at if tx else None,
                   firstShift=self.first_shift,secondAt=self.start_tx if tx else None)
        return row


def verify_tx(cpu,ins,irq,edge):
    """Independently price each interrupt. Compress the first gap for Nested."""
    if not cpu.prior:
        return t.verify_tx(cpu,ins,irq,edge)
    seq = cpu.prior_trace
    assert seq[:2]==[(0x68,cpu.first_at+5),(0x29ef0,cpu.first_at+8)]
    end = FIRST,cpu.first_at+cpu.prior
    i = cpu.trace.index(end)
    for (p,x),(q,y) in zip(seq,seq[1:]+[end],strict=True):
        assert y-x==edge(ins,irq['cost'],irq['target'],(p,),(q,))
    def earlier(seq):
        return [(p,x-cpu.prior) for p,x in seq]
    view = SimpleNamespace(trace=cpu.trace[:i]+earlier(cpu.trace[i:]),
        tx_trace=earlier(cpu.tx_trace),tx=cpu.tx,cy=cpu.cy-cpu.prior,
        start_tx=cpu.start_tx-cpu.prior)
    t.verify_tx(view,ins,irq,edge)


def check(root,archive):
    ref,img,ins,irq,edge = t.inputs(root,archive)
    assert [ins[p][1] for p in (0xe7a0,0xe7a2,FIRST)]==['sei','nop','nop']
    summary = {}
    for key in OWN:
        summary[key] = {}
        for tx in t.DATA:
            cpu = Train(img)
            row = cpu.run_case(key,tx)
            verify_tx(cpu,ins,irq,edge)
            baseline = t.Nested(img).run_case(key,tx)
            for k,v in baseline.items():
                delta = dict(counter=1,clock=-1,sample=1,elapsed=1).get(k,0)*cpu.prior
                assert row[k]==v+delta if delta else row[k]==v,(key,tx,k,row,baseline)
            if tx==84:
                assert row['old']==ref['at84'][key]['old']
            summary[key][tx] = row['elapsed']
    for tail in range(64):
        for tx in t.DATA:
            cpu = Train(img)
            cpu.pc,cpu.cy,cpu.sreg = 0xe438,127,0xe7
            cpu.pushreturn(0x24788)
            cpu.sp -= 128
            cpu.put(cpu.sp+1,0xabcdef,3)
            row = cpu.run_case('negative',tx,tail,resume=True)
            assert cpu.cy==127+summary['negative'][tx] and row['tail']==(tail+bool(t.DATA[tx]))&63
            assert cpu.get(cpu.sp+1,3)==0xabcdef and cpu.pc==0xe438
            cpu.sp += 128
            assert cpu.popreturn()==0x24788
    return dict(cases=len(OWN)*len(t.DATA),resumed=64*len(t.DATA),elapsed=summary,
                prepared=True,syntheticTX=False,modeledUDRE=True,conditional=True,
                runHistory=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_train.py SOURCE 2995.zip')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
