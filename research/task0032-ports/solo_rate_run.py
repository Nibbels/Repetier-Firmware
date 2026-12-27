"""Log the actual planner input, selected step rate and estimator on a local X44 image."""
from functools import partial
from pathlib import Path
import json
import re
import sys
from unittest.mock import patch
from solo_primary_run import Stream, group, Long
from joint_rx import snapshot

EXTRA={
    'pairlead': ('5d8251266348b5e724948be10106e10458f69e69e1096f5e7867483ba5c10c98', 247958, '507699e129d535a88f50ff5b83df04da41fcdca340de1c4eb172962082d79ac9'),
    'pair': ('3105d6e5c972aae5aa01140e8c8bd7d2d08415d24eb0d9ab745ca195a2d3f757', 247854, '30b37ace6da1a6878fa51167e93b8308579742b0aeb7ebaacb30905200a7bf2e'),
    'early': ('70c66dbd908a0bc314d4e283a98a64a063d0d15d25ede0477a4775e68bbd1306', 247410, 'd3d37f8febe59b7f8c0b1289f409e41f87d578c166473ad1e3c3f88c16e5e458'),
    'triple': ('953fbd40e878ca1a708e5ececaaf00fc224b6576c0dd11171e45258b6a794cfe', 247346, '0d8b17e63c648372775c80f2ac2efedfba7484cc081cca74fea71a23e8c9dcc0'),
    'cruise': ('768ea8e524cce8476b96a1333644cdcfa9d27913d532c548bb654f0338a2452b', 247320, 'a03606f0be3999006d0cad38556ddd3fe9c6b61ea237cc35a24b81d4357cb05f'),
}

def layout(img):
    rows=original_layout(img)
    if 'queuedPhase' in rows:
        # Match the new phase byte with its old one-byte state for the
        # SRAM inventory only. All symbols and memory on the CPU stay intact.
        assert 'queuedOnRamp' not in rows
        base=rows['StepExecutor::queuedCadencePeriod'][0]
        assert base=={'pair':0x8006c0,'pairlead':0x800527}.get(name,0x80078f)
        assert rows['queuedPhase']==(base+8,1)
        assert rows['StepExecutor::queuedCadencePeriod']==(base,2)
        assert rows['StepExecutor::queuedCadenceScale']==(base+2,2)
        assert rows['StepExecutor::queuedExitEnergy']==(base+4,4)
        assert not any(img.initial[base-0x800000:base-0x800000+9])
        rows['queuedOnRamp']=rows.pop('queuedPhase')
    return rows


original_layout=group.joint_auto.sram


class Trace(Stream):
    def __init__(self,*args,planner,**kw):
        self.planner=planner
        self.offered=[]
        self.published_rates=[]
        self.writes_rate=[]
        self.split=False
        super().__init__(*args,**kw)
        assert self.img.addr('(anonymous namespace)::supply')==0x4c0

    def snapshot(self):
        super().snapshot()
        self.states[-1]['active']=self.mem[self.img.addr('Printer::movementUnlocked_')]
        self.states[-1]['loss']=self.mem[self.img.addr('UsbSerial::lossFlags_')]

    def supply(self):
        return [self.get(0x4c4,2),self.mem[0x4c9],self.get(0x4c0,4)]

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and pc==self.planner and self.sent:
            addr=self.pair(24)
            index=(addr-0xc63)//65
            assert 0<=index<40 and addr==0xc63+65*index and self.r[14]==1
            self.offered.append((self.cy,len(self.commands)+7,index,self.r[16],self.mem[0x168f],*self.supply()))
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert not self.adc.locked
            for ms in pauses:
                alt=snapshot(self)
                alt.ms=ms
                try:
                    alt.run(alt.pc,30000000)
                except group.solo_route.cold_boot.Done:
                    record=alt.record(alt.ee)
                    (group.folder/f'pause{ms}.json').write_text(json.dumps(record,separators=(',',':'))+'\n')
                else:
                    raise AssertionError('unfinished split')
        return act

    def write(self,a,v):
        if self.sent:
            if a==0x168f and v>self.mem[a]:
                index=(self.mem[0x168e]-1)%40
                self.published_rates.append((self.cy,len(self.commands)+7,index,self.mem[a],self.get(0xc63+65*index+52,2),*self.supply()))
            if a==0x4c4:
                self.writes_rate.append((self.cy,len(self.commands)+7,self.mem[0x168f],self.get(0x4c5,1)*256+v))
        super().write(a,v)

    def record(self,bank):
        d=super().record(bank)
        d['rateTrace']=dict(pre=self.offered,pub=self.published_rates,writes=self.writes_rate)
        return d


class Suite(Long):
    """Same boot through N14. Only change the host's next packet list."""
    def part(self,variant):
        from solo_group_stop import Stop
        from solo_endpoint_binary import packets
        alt=snapshot(self)
        if variant=='ramp':
            alt.__class__=Stop
        else:
            assert variant=='feed'
            alt.__class__=Trace
            alt.packets=packets()
            alt.next_disp[-1]=7+len(alt.packets)
            alt.planner=int(pc,16)
            alt.offered=[]
            alt.published_rates=[]
            alt.writes_rate=[]
            alt.split=False
            assert alt.img.addr('(anonymous namespace)::supply')==0x4c0
            assert alt.img.addr('Printer::movementUnlocked_')==(0x703 if name in ('pair','pairlead') else 0x6cc)
            assert alt.img.addr('UsbSerial::lossFlags_')==(0x660 if name=='pairlead' else 0x629)
        alt.send()
        try:
            alt.run(alt.pc,60000000)
        except group.solo_route.cold_boot.Done:
            d=alt.record(alt.ee)
            (group.folder/(variant+'.json')).write_text(json.dumps(d,separators=(',',':'))+'\n')
        else:
            raise AssertionError('unfinished '+variant)

    def send(self):
        if self.idx==2:
            assert not self.sent and self.before_e is None and not self.irq
            self.part('ramp')
            self.part('feed')
        super().send()


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8 or sys.argv[1] not in ('ramp','long','feed','full','suite'):
        raise SystemExit('Supply ramp|long|feed|full|suite FW2992 ZIP2992 BOOT OBJDUMP build-dir new-dir')
    *args,root,target=(Path(s).resolve() for s in sys.argv[2:])
    pauses=(200,275,500) if sys.argv[1]=='full' else (275,)
    with patch.dict(group.HEX,{key:v[0] for key,v in EXTRA.items()}):
        name=group.identify(root)
        modes={'1a':('full',),'cruise':('ramp','long','feed'),'triple':('ramp','long','feed')}
        assert name in ('1a',*EXTRA) and sys.argv[1] in modes.get(name,('suite',))
        symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
        pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
        trial={'ramp':group.Group,'long':Long,'suite':Suite}.get(sys.argv[1],partial(Trace,ms=0,planner=int(pc,16)))
        with patch.object(group.joint_auto,"sram",layout):
            group.run(trial,args,root,target)
