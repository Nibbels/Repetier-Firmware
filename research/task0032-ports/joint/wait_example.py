"""X44 #2995, execute Timer1 with prepared Z state and an inserted TX duration."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import cold_boot
import solo_m400_timing as image
from solo_compare import verify

CLI,RETURN = 0xec26,0x3fffe
GAPS = (61,74,78,84)
FILES = {
    'Repetier/CmpCadence.h':'51823c8c58c59af660986f6819344908060774538fabc29b93893484768e2aa0',
    'Repetier/ZMotion.cpp':'dcd051e0d0adc9ae56f9e9690652aedac08eb6117b86252f2c0c1c5b80e4b3b4',
    'tools/task0034/irq-mask-cfg.py':'dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56',
    'tools/task0034/pwm_sample_state.py':'0a5ffa827245b2f93fead184223799948a24439846b5c130b8127e7e181b1375',
    'tools/avr-motion-diagnostics/linked_motion.py':cold_boot.INTERPRETER,
}


def level(state,remaining,elapsed):
    """Only for the large residuals in this replay."""
    assert abs(remaining)>=16 and 0<=elapsed<102034
    return 15 if (state>=128)!=(remaining<0) else state&15


def tail(row,tx):
    """Classify the two samples independently of the interpreted branches."""
    b,c,p = row['clock'],row['counter'],row['sample']
    assert 0<c<c+tx<p<=c+tx+625+4
    n = level(row['state'],row['remaining'],b+p)
    assert row['fallback']==(b+p>=(n+2)*3001)
    if row['pulse']:
        assert row['state']>>7==int(row['remaining']<0) and b<=0
    assert row['restart']==((row['state']>=128)!=(row['remaining']<0))
    if b+c<=4819:
        assert b+p<=5532<6002 and not row['fallback']
    return n


class Probe(cold_boot.boot_cpu()):
    # Prepared backlog at selection. A freshly due compare enters at zero.
    entry_counter = 100
    ready_mask = 4

    def boundary(self,pc):
        if pc==RETURN:
            raise cold_boot.Done
        if pc==CLI:
            assert self.flag(7) and not self.get(0x6f)&2 and self.site is None
            self.site = dict(clock=self.get(0x208,4,True),counter=self.cy+self.entry_counter,state=self.get(0x20d),
                             remaining=self.get(0x46a,4,True)-self.get(0x46e,4,True))
            # Hold all application state. This is a time gap, not an ISR.
            self.cy += self.tx
        assert self.cy+self.entry_counter<self.top
        self.trace.append((pc,self.cy))

    def read(self,a):
        if a==0x84:
            self.put(a,self.cy+self.entry_counter,2)
            if self.trace[-1][0]==0x31008:
                self.phase = self.get(a,2)
        return super().read(a)

    def write(self,a,v):
        if a==0x36:
            v = self.mem[a]&~v
        super().write(a,v)
        if a==0x88:
            self.top = self.get(0x88,2)

    def trial(self,tx,direction,enabled,base,state):
        assert tx in GAPS and direction in (-1,1)
        self.tx,self.top = tx,3000
        self.trace,self.site,self.phase = [],None,None
        self.put(0x6f,2)
        self.put(0x88,self.top,2)
        self.put(0x673,self.ready_mask)
        self.put(0x100,2)
        self.put(0x487,1)
        self.put(0x488,enabled)
        self.put(0x484,320,2)
        self.put(0x482,1664,2)
        self.put(0x47e,256000,4)
        self.put(0x45e,1000,4)
        self.put(0x46a,400*direction if enabled else 0,4)
        self.put(0x46e,0 if enabled else -400*direction,4)
        self.put(0x208,base-3001,4)
        self.put(0x20d,state)
        self.put(0x168e,1)
        self.put(0x168f,1)
        sp = self.sp
        self.cy = 5
        self.pushreturn(RETURN)
        try:
            self.run(17*4,6000)
        except cold_boot.Done:
            pass
        pcs = [p for p,t in self.trace]
        assert self.trace[1]==(0xe5ba,8) and pcs[-1]==0xe6a2
        assert self.sp==sp and not self.return_stack and self.flag(7)
        assert self.site is not None and self.phase is not None and self.get(0x168f)==1
        assert {0xecda,0xe858,0xe85a,0xe862,0xe864}<=set(pcs)
        i = pcs.index(CLI)
        assert pcs[i-1]==0xec24 and pcs.count(0x28404)==2 and pcs.count(0x311e8)<=1
        pulse = 0x311e8 in pcs
        assert self.site['remaining']==(400-int(pulse))*direction
        assert self.get(0x45e,4)==1000+int(pulse)*direction
        assert [x for axis,x,_ in self.edges if axis=='Z']==([1,0] if pulse else [])
        assert self.site['clock']==self.get(0x208,4,True)
        assert pulse or self.site['clock']==base
        row = dict(**self.site,pulse=pulse,sample=self.phase,firstRestart=0x28406 in pcs[:i],
                   restart=0x28406 in pcs[i:],fallback=0x31090 in pcs,
                   old=self.cy-self.trace[i][1],top=self.top)
        row['level'] = tail(row,tx)
        assert (0x3108e in pcs)!=row['fallback']
        return row


def verify_cost(cpu,ins,irq,edge):
    """Reprice every executed edge, then remove the one inserted gap."""
    total = 0
    for (p,t),(q,u) in zip(cpu.trace,cpu.trace[1:]+[(RETURN,cpu.cy)],strict=True):
        ticks = edge(ins,irq['cost'],irq['target'],(p,),(q,))
        assert u-t==ticks+(cpu.tx if q==CLI else 0),(hex(p),hex(q),u-t,ticks)
        total += ticks
    assert total+5+cpu.tx==cpu.cy


# Direction, compensation, clock after the period credit, state, old suffix.
CASES = dict(negative=(-1,1,61001,1,611),positive=(1,1,61001,129,605),
             unwindNegative=(-1,0,61001,1,584),unwindPositive=(1,0,61001,129,584),
             steady=(-1,1,1,129,611),reverse=(-1,1,1,1,608),
             near=(-1,1,50001,1,608),late=(-1,1,50201,1,615))


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions')
    root,archive = Path(root).resolve(),Path(archive).resolve()
    for name,h in FILES.items():
        verify(root/name,h)
    verify(archive,image.ARCHIVE)
    with ZipFile(archive) as z:
        info = json.loads(z.read('summary.json'))
        assert info['sha']==image.COMMIT and not info['failures']
        for ext,h in (('elf',image.ELF),('hex',image.HEX)):
            assert sha256(z.read(image.BOARD+'/build/Repetier.ino.'+ext)).hexdigest()==h
        paths = json.loads(z.read('task0032/linked-transport.json'))['boards'][image.BOARD]['udre']
        assert sorted({n for path in paths for n in path['cycles']})==list(GAPS)
    img = cold_boot.linked.Image(archive,image.BOARD)
    assert img.find('__vector_17')==0xe5ba
    ins = {p:(n,op,','.join(args)+' ; '+comment) for p,(n,op,args,comment) in img.code.items()}
    tools = root/'tools/task0034'
    sys.path[:0] = [str(tools),str(root/'tools/task0032')]
    try:
        irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
        edge = runpy.run_path(str(tools/'pwm_sample_state.py'))['edge_cycles']
    finally:
        del sys.path[:2]
    result = {}
    for key,(*args,expected) in CASES.items():
        for gap in GAPS:
            cpu = Probe(img)
            r = cpu.trial(gap,*args)
            verify_cost(cpu,ins,irq,edge)
            assert r['old']==expected and r['fallback']==(key=='late'),(key,r)
            assert r['pulse']==(args[2]==61001)
            assert r['firstRestart']==(key!='steady')
            assert r['restart']==(key in ('reverse','near','late'))
            assert (r['clock']+r['counter']<=4819)==(key not in ('near','late'))
            if gap==84:
                result[key] = r
    return dict(cases=len(CASES)*len(GAPS),at84=result,prepared=True,syntheticTX=True,
                conditional=True,runHistory=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_example.py SOURCE 2995.zip')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
