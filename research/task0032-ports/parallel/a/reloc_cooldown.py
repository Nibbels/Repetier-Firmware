"""Linked X44 calibration, arming and split physical E cooldown.
Arguments as in reloc_clock.py. State transition checks, no elapsed-clock model.
"""
from struct import pack
from unittest.mock import patch

import reloc_clock
import solo_handoff as hand


def check(img,mode,steps,feed):
    # Validating two isolated EEPROM blocks does not validate an entire job.
    geometry=pack('<Bff',mode,steps,3000)
    motion=pack('<fffff',feed,min(feed,8),30,0,0)
    for block,data in ((6,geometry),(17,motion)):
        c=hand.Cpu(img,q=0)
        c.r[24],c.r[20]=block,len(data)
        c.setpair(22,0x1840)
        c.mem[0x1840:0x1840+len(data)]=data
        c.execute(img.find('EepromZones::validBlock('))
        assert c.trace[-1][0]==hand.RETURN and c.r[24]==1,(block,mode,steps,feed)
    ticks=-(-250000//(steps*feed))
    assert (ticks-1)*steps*feed<250000<ticks*steps*feed
    base=img.symbols['Extruder::applyCurrentSettings()']
    sizes=[min(254,ticks-n) for n in range(0,ticks,254)]
    counts=[]
    lastClear=[]
    for direction in (1,-1):
        for delta in (0,1,2):
            c=hand.Cpu(img,q=0,direction=direction,armed=False,delta=delta)
            obj=img.addr('extruder')
            c.put(img.addr('Extruder::current'),obj,2)
            c.mem[obj+9:obj+17]=geometry[1:5]+motion[:4]
            c.put(hand.E+5,254,4)
            c.execute(base+0x182,stop=(base+0x1e8,))
            assert c.trace[-1][0]==base+0x1e8 and c.flag(7)
            assert {img.find('PhysicalEClock::prepareInterval('),img.find('ExtrusionOutput::resetClock(')}<={p for p,_,_ in c.trace}
            assert c.get(hand.E+5,4)==ticks and c.state()==(0,0,0,ticks,direction,0,5)
            c.setpair(24,2)
            c.execute(img.find('ExtrusionOutput::setLeadSteps('),masked=True)
            count=0
            def offset():return (c.mem[0x47]-c.mem[0x46])%256
            def irq(levels):
                nonlocal count
                c.vector(21)
                count+=1
                assert c.cy<=262
                edges=[(t,v) for _,a,v,t in c.events if a==0x22]
                assert [v for _,v in edges]==levels
                if len(levels)==2:assert edges[1][0]-edges[0][0]==31
            if delta<2:
                assert offset()==delta and c.state()==(2,2,0,ticks,direction,0,7)
                irq([])
            def wait(pending,direction,total):
                # An autonomous continuation cannot pulse, change direction
                # or debit another pending step.
                while total:
                    chunk=min(total,254)
                    total-=chunk
                    assert c.state()==(pending,2,0,total,direction,0,7)
                    assert offset()==chunk+1 and not c.mem[0x35]&2
                    sample,=c.samples
                    write,=[t for _,a,v,t in c.events if a==0x47]
                    clear,=[t for _,a,v,t in c.events if a==0x35 and t>sample and v==2]
                    assert sample<write<clear and clear+2-sample<64
                    lastClear.append(clear+2-sample)
                    if total:irq([])
            wait(2,direction,ticks)
            if direction<0:
                irq([64])
                wait(2,1,40)
            for pending in (1,0):
                irq([80,64])
                wait(pending,1,ticks)
            irq([])
            assert c.state()==(0,2,0,0,1,0,5)
            assert count==3*len(sizes)+(delta<2)+(direction<0)
            counts.append(count)
    # Conditional service envelopes using the regular COMPA response.
    R=3963+262+9
    def cost(n):return 64*n+((n+253)//254)*(128+R)
    B=sum((size+2)*64+R for size in sizes)
    assert B==cost(ticks)
    first=128+R+cost(max(ticks,40))+cost(40)+1
    print(mode,steps,feed,ticks,sizes,counts,max(lastClear),
          B,1378+first,323+first,flush=True)


if __name__=='__main__':
    args,_,images=reloc_clock.inputs()
    for path,img,pins in images:
        print(pins['ELF'],flush=True)
        with patch.object(hand,'E',img.addr('Printer::extrusionOutput')):
            for row in ((4,140,25),(5,280,25),(6,560,25),(4,123,8),(4,140,7),(5,280,1)):
                check(img,*row)
