"""Heated second-layer fade. Compare every linked publication and E carry
against integer geometry and exact rational rounding. Warm, measured slot,
not boot or an end-to-end print. No CPU/physical admission inferred.
"""
from pathlib import Path
import json
import sys
from slope_load import Slope
from g1_stream_linked import CASES, load_inputs, trial
from usart_tx import replay_store_orders
from joint_windows import analyze

UNIT = 1 << 23


def quantize(rise):
    # For 0..40 / 800 the exact result in units is an integer over 25.
    # Distinct half ties are >= 1/50 away. Binary32 contributes <= 1/64
    # (half-ulp at 419430.4), so direct rational rounding is equivalent.
    assert 0 <= rise <= 40
    return (rise*UNIT+400)//800


class Fade(Slope):
    dynamic_ratio = True

    def prepare(self, c, initial, expected):
        super().prepare(c, initial, expected)
        self.layers = c.img.addr('Printer::layers')
        assert self.depth==40 and self.nominal==1000
        # A first confirmed layer of 600 and a second of 1000. At x <=
        # the first knot there is initially no local relief or ECMP ratio.
        c.put(self.layers+8, 600, 4)
        c.put(self.layers+12, 600, 4)
        c.img.foreground_initial = dict(c.img.foreground_initial,
            calibration='declared verified measured slot 2, active fade, layer 600 -> 1000, settled initial Z')
        self.ratio=c.img.addr('Printer::extrusionCompensation')
        assert c.img.sizes['Printer::extrusionCompensation']==8 and not c.get(self.ratio,8)
        self.partial={}
        self.units=self.remainder=0
        self.ratios=[]
        self.steps=[]
        self.z_lag=0

    def attach(self,fg):
        from slots_2929 import Slots
        super().attach(fg)
        self.clock.rx_slot=Slots()

    def at(self,x):
        return self.origin - (self.origin-super().at(x))//2

    def store(self,addr,value):
        super().store(addr,value)
        if self.ratio<=addr<self.ratio+4:
            assert self.clock.vector is None and self.clock.instruction_pc in self.pc
            assert not self.c.flag(7) and addr not in self.partial
            self.partial[addr]=value
            if len(self.partial)==4:
                assert len(self.targets)==1+len(self.ratios)
                assert self.targets[-1]['x']==self.sample
                rise=self.origin-super().at(self.sample)
                self.units=quantize(rise)
                assert self.c.get(self.ratio,4,True)==self.units
                self.ratios.append(self.units)
                self.partial.clear()

    def before(self):
        super().before()
        assert not self.partial and len(self.targets)==len(self.ratios)
        assert [self.c.get(self.layers+i,4,True) for i in (0,4,8,12)]==[0,1000,600,600]
        assert self.c.get(self.ratio,4,True)==self.units
        self.z_lag=max(self.z_lag,abs(self.goal-self.origin-self.balance))

    def increment(self,base):
        assert base in (0,1)
        if not base:
            return 0
        carry,self.remainder=divmod(self.remainder+self.units,UNIT)
        self.steps.append((len(self.ratios),self.units,carry))
        return carry

    def report(self,result):
        data=super().report(result)
        e=result['extrusion']
        assert len(self.steps)==e['nominalSteps']==112
        assert len(set(u for _,u,_ in self.steps))>=5
        assert any(b>a for a,b in zip(self.ratios,self.ratios[1:]))
        assert any(b<a for a,b in zip(self.ratios,self.ratios[1:]))
        extra,rem=divmod(sum(u for _,u,_ in self.steps),UNIT)
        assert extra==sum(q for _,_,q in self.steps)>0 and rem==self.remainder
        assert extra==sum(1 for x in e['publications'] if x['kind']=='ecmp')
        assert sum(p['sign'] for p in e['pulses'])==e['signedPhysicalSteps']==112+extra
        assert e['finalLead']==e['finalPending']==0
        data.update(rxSlots=self.clock.rx_slot.verify(result),scope=__doc__,extra=extra,remainder=rem,ratios=self.ratios,
                    baseEvents=self.steps,maxPublishedZLag=self.z_lag)
        return data


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    source,archive,board,case,output=sys.argv[1:]
    mod,img,_,irq,transport,_=load_inputs(Path(source),Path(archive),board)
    assert case in ('fade','fade64')
    n=64 if case.endswith('64') else 32
    grants=7 if n==64 else 5
    CASES[case]=dict(count=n,xQuantum=256/n,eQuantum=112/n,prefixSlots=144,
                     start=85*16000,finishMs=100*grants+50,scopeMs=100*grants+90,thermalPasses=grants)
    rows=replay_store_orders(lambda tx:trial(mod,img,irq,transport,case,tx,slope=Fade(40,grants)))
    Path(output).write_text(json.dumps(rows))
    for row in json.loads(Path(output).read_bytes()):
        s=row['slope']
        e=row['extrusion']
        stats=analyze(row,board,case)
        stats.update(ackBps=round(row['actualCreditPacedBytesPerSecondThroughLastAck'],2),
                     dispatchBps=round(row['actualBytesPerSecondThroughLastDispatch'],2),
                     extra=s['extra'],rem=s['remainder'],levels=len(set(s['ratios'])),
                     zPulses=len(s['pulses']),zLag=s['maxPublishedZLag'],
                     peakPending=e['maximumObservedPending'],back=sum(p['sign']<0 for p in e['pulses']))
        print(board,case,json.dumps(stats,sort_keys=True),flush=True)
        print(board,case,'slots',json.dumps(s['rxSlots'],sort_keys=True),flush=True)
