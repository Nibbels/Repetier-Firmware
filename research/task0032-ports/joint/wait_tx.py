"""X44 #2995, one linked UDRE inside a prepared Timer1. Model the flag edge."""
import json
from pathlib import Path
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_example as w, zmove_wait

USB = '15a89b0fb674f4eeec3dfa03201947f51d89a97ff2ab6a6880647c7333b5deb9'
A,B,UDR,READY = 0xc0,0xc1,0xc6,0x20
MARK,FLAGS,RING,HEAD,TAIL = 0x628,0x629,0x62a,0x66a,0x66b
FRAME = 10*16*(3+1)
DATA = {0:b'',61:b'',74:b'ok\r\n',78:b'\r\nok\r\n',84:b'\nok\r\n'}


def layout(tx,tail):
    if tx not in DATA or not 0<=tail<64:
        raise ValueError('Bad TX case or tail')
    size = len(DATA[tx])
    head = (tail+size)&63
    mark = (head-4)&63 if tx in (78,84) else None
    if mark is not None:
        assert 1<=((mark-tail)&63)<=size-4
    if tx:
        assert zmove_wait.selected(head,tail,mark)==tx
    return head,mark


def effects(before,after,sp,tx,writes):
    """Only the popped TX stack and these UART state transitions may differ."""
    expected = bytearray(before)
    assert before[A]==READY and before[B]==0xb8 and before[0xc2:0xc6]==bytes((6,0,3,0))
    head,tail = before[HEAD],before[TAIL]
    assert before[FLAGS] in (0,128)
    mark = before[MARK] if before[FLAGS] else None
    if mark is not None:
        assert 1<=((mark-tail)&63)<=((head-tail)&63)-4
    assert tx==zmove_wait.selected(head,tail,mark)
    if tx==61:
        expected[B] &= ~READY
        assert writes==[]
    else:
        byte = before[RING+tail]
        assert writes==[(42,byte)],writes
        expected[UDR] = byte
        expected[A] &= ~READY
        expected[TAIL] = (tail+1)&63
        if tx==84:
            expected[FLAGS] &= 127
    assert expected[:sp-10]==after[:sp-10] and expected[sp+1:]==after[sp+1:]


class Nested(w.Probe):
    in_timer = False
    in_tx = False

    def uart(self,tx,tail):
        head,mark = layout(tx,tail)
        self.put(A,0 if tx else READY)
        self.put(B,0xb8 if tx else 0x98)
        self.put(0xc2,6)
        self.put(0xc4,3,2)
        self.put(HEAD,head)
        self.put(TAIL,tail)
        self.put(0x524,64+tail+len(DATA[tx]),2)
        self.put(FLAGS,128 if mark is not None else 0)
        self.put(MARK,mark or 0)
        for i,b in enumerate(DATA[tx]):
            self.put(RING+((tail+i)&63),b)

    def context(self):
        return (bytes(self.r),self.sreg,self.get(0x5b),self.sp,
                tuple(self.return_stack),bytes(self.mem[self.sp+1:]))

    def pushreturn(self,pc):
        # The base trial uses a sentinel. Push the real suspended foreground PC.
        if self.in_timer and pc==w.RETURN:
            pc = self.resume_pc
        super().pushreturn(pc)

    def write(self,a,v):
        if self.in_tx:
            assert a in (0x5b,0x5f,UDR,B,TAIL,FLAGS)
            if a==UDR:
                assert self.get(A)==READY and self.tx_trace[-1][0]==0x29f3c
                self.writes_tx.append((self.cy-self.start_tx,v))
                self.put(A,0)
        super().write(a,v)

    def enter_tx(self,pc):
        assert self.get(A)==READY and self.get(B)==0xb8 and self.flag(7)
        assert not self.in_tx and not self.get(0x6f)&2
        self.before_tx = bytes(self.mem)
        self.saved_tx = self.context()
        self.tx_floor = self.sp
        self.in_tx = True
        self.setflag(7,False)
        self.pushreturn(pc)
        self.cy += 5
        self.pc = 26*4
        return True

    def inside_tx(self):
        assert not self.flag(7) and self.cy+self.entry_counter<self.top
        self.tx_trace.append((self.pc,self.cy))
        self.tx_floor = min(self.tx_floor,self.sp)

    def leave_tx(self,start,tx):
        assert self.context()==self.saved_tx and self.sp-self.tx_floor==11
        assert self.tx_trace[-1][0]==0x29f30 and self.cy-start==tx
        effects(self.before_tx,self.mem,self.sp,tx,self.writes_tx)
        self.in_tx = False

    def select_tx(self):
        assert self.get(A)==0
        self.put(A,READY)  # Assumed shift-register transfer at this boundary.

    def boundary(self,pc):
        if self.in_tx:
            if pc!=w.CLI:
                return self.inside_tx()
            self.leave_tx(self.start_tx,self.tx)
        elif pc==w.CLI:
            assert self.site is None and self.flag(7) and not self.get(0x6f)&2
            assert [p for p,t in self.trace[-6:]]==list(range(0xec1a,0xec26,2))
            self.site = dict(clock=self.get(0x208,4,True),counter=self.cy+self.entry_counter,state=self.get(0x20d),
                             remaining=self.get(0x46a,4,True)-self.get(0x46e,4,True))
            self.tx = self.request
            self.start_tx = self.cy
            if self.tx:
                self.select_tx()
                return self.enter_tx(pc)
            assert self.get(A)==READY and self.get(B)==0x98
        if pc==w.CLI:
            # Resume the interrupted CLI directly. The base class adds a time gap here.
            assert self.cy+self.entry_counter<self.top
            self.trace.append((pc,self.cy))
            return
        if self.site is not None:
            if pc==self.resume_pc and not self.return_stack:
                assert self.trace[-1][0]==0xe6a2
                raise w.cold_boot.Done
            assert not self.flag(7)
            if self.writes_tx and self.cy-self.start_tx>=FRAME:
                self.put(A,READY)
        return super().boundary(pc)

    def run_case(self,name,tx,tail=63,resume=False):
        assert not self.in_timer and not self.in_tx
        self.uart(tx,tail)
        if resume:
            assert self.flag(7) and self.pc in self.img.code
        else:
            assert not self.return_stack and self.cy==0
            self.setflag(7,True)
        saved = self.context()
        self.resume_pc = self.pc if resume else w.RETURN
        start,stack,edges = self.cy,self.return_stack,self.edges
        self.return_stack,self.edges = [],[]
        self.setflag(7,False)
        self.request,self.tx_trace,self.writes_tx = tx,[],[]
        self.in_timer = True
        # The base input check accepts positive durations only. At the selected
        # site boundary() replaces its gap logic entirely, including the control.
        row = self.trial(tx or 61,*w.CASES[name][:-1])
        self.in_timer = False
        self.return_stack = stack
        assert self.pc==self.resume_pc and self.context()==saved and self.tx==tx
        assert row['counter']+tx<row['sample']<=row['counter']+tx+629
        assert row['old']==w.CASES[name][-1]
        assert self.cy==self.start_tx+tx+row['old'] and not self.in_tx
        assert self.get(A)==READY and self.get(B)==(0xb8 if self.writes_tx else 0x98)
        row.update(tx=tx,elapsed=self.cy,udrAt=self.writes_tx[0][0] if self.writes_tx else None,
                   pending=bool(self.get(A)&self.get(B)&READY),tail=self.get(TAIL))
        edges.extend((axis,value,start+t) for axis,value,t in self.edges)
        self.edges = edges
        self.cy += start
        return row


def verify_tx(cpu,ins,irq,edge):
    """Reprice the nested trace and the interrupted timer separately."""
    w.verify_cost(cpu,ins,irq,edge)
    seq = cpu.tx_trace
    if not cpu.tx:
        assert not seq and not cpu.writes_tx
        return
    assert seq[:2]==[(0x68,cpu.start_tx+5),(0x29ef0,cpu.start_tx+8)]
    end = (w.CLI,cpu.start_tx+cpu.tx)
    assert end in cpu.trace
    for (p,t),(q,u) in zip(seq,seq[1:]+[end],strict=True):
        assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))


def inputs(root,archive):
    root,archive = Path(root).resolve(),Path(archive).resolve()
    ref = w.check(root,archive)
    w.verify(root/'Repetier/UsbSerial.cpp',USB)
    w.verify(root/'Repetier/GCodeInput.cpp','eb7d608335c37f49ddac074bbf4e61f9244dfcdbdea1f8e25070f9b7448fe3b5')
    w.verify(root/'Repetier/ResendPolicy.h','9586d5653694394f8c9dc03a57929eacecded859e46ae91b9f4053f12b20feda')
    img = w.cold_boot.linked.Image(archive,w.image.BOARD)
    assert img.find('__vector_26')==0x29ef0
    assert [img.addr('UsbSerial::'+s) for s in ('tx_','txPublished_','lossFlags_','resyncTxMarker_')]==[
        RING,0x524,FLAGS,MARK]
    ins = {p:(n,op,','.join(args)+' ; '+comment) for p,(n,op,args,comment) in img.code.items()}
    tools = root/'tools/task0034'
    sys.path[:0] = [str(tools),str(root/'tools/task0032')]
    try:
        irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
        edge = runpy.run_path(str(tools/'pwm_sample_state.py'))['edge_cycles']
        assert zmove_wait.vector(ins,irq)==list(w.GAPS)
    finally:
        del sys.path[:2]
    return ref,img,ins,irq,edge


def check(root,archive):
    ref,img,ins,irq,edge = inputs(root,archive)
    result = {}
    for key,args in w.CASES.items():
        result[key] = {}
        for tx in DATA:
            cpu = Nested(img)
            row = cpu.run_case(key,tx)
            verify_tx(cpu,ins,irq,edge)
            if tx:
                model = w.Probe(img).trial(tx,*args[:-1])
                assert model.items()<=row.items()
                if tx==84:
                    assert model==ref['at84'][key]
            result[key][tx] = row['elapsed']
    for tail in range(64):
        for tx in DATA:
            cpu = Nested(img)
            cpu.r[:] = bytes(range(32))
            cpu.sreg = 0xe7
            cpu.put(0x5b,2)
            cpu.pc,cpu.cy = 0xe438,127
            cpu.pushreturn(0x24788)
            cpu.sp -= 128
            cpu.put(cpu.sp+1,0xabcdef,3)
            row = cpu.run_case('negative',tx,tail,resume=True)
            assert cpu.cy==127+result['negative'][tx] and row['tail']==(tail+bool(DATA[tx]))&63
            assert cpu.get(cpu.sp+1,3)==0xabcdef and cpu.pc==0xe438
            cpu.sp += 128
            assert cpu.popreturn()==0x24788
    return dict(cases=len(result)*len(DATA),resumed=64*len(DATA),elapsed=result,
                prepared=True,syntheticTX=False,modeledUDRE=True,conditional=True,
                runHistory=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_tx.py SOURCE 2995.zip')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
