"""Feed Solo host admissions to the linked RF2000-X44 supply ceiling and filter in #2995."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import Struct
import sys
from unittest.mock import patch

import solo_space_host as host
from solo_transitions import shifted,start_e,REFERENCE

CAP,DONE=0x21018,0x21030
START,STOP=0x2308e,0x23108
FRAME=0x2100
SUPPLY,QUEUE,CLOCK=0x4c0,0xc63,0x4a9
STATE=Struct('<IHHBB')


def observe(text):
    text=host.replace(text,'} supply;','} supply;\nstatic unsigned soloCap, soloDepth, soloTime;')
    mark='        refill=supply.ceiling(uint16_t(primarySteps),queuedEntries);'
    return host.replace(text,mark,mark+r"""
    if (admitDetail) {
        assert(ordinaryHost);
        soloCap=refill;
        soloDepth=queuedEntries;
        soloTime=HAL::timeInMilliseconds();
    }
""")


WATCH=r"""
    assert(&move==&PrintLine::queue.writeSlot());
    assert(!admitDetail || (soloTime==HAL::timeInMilliseconds() && soloDepth==queued));
    if (admitDetail)
        std::printf("window %u %u %u %u %u %u %u %u %u %u %u %u %u %u",
            unsigned(HAL::timeInMilliseconds()), unsigned(n), unsigned(move.stepProfile.vMax),
            unsigned(queued), unsigned(supply.rate), unsigned(supply.count),
            unsigned(HAL::timeInMilliseconds()-supply.windowStart), unsigned(supply.steps),
            unsigned(supply.axis), unsigned(PrintLine::queue.writeIndex()), unsigned(move.joinFlags),
            unsigned(motor), unsigned(move.dir), soloCap);
    struct RecordExit {
        ~RecordExit() {
            if (admitDetail)
                std::printf(" %u %u %u %u %u\n", unsigned(supply.windowStart), unsigned(supply.rate),
                    unsigned(supply.steps), unsigned(supply.axis), unsigned(supply.count));
        }
    } recordExit;
"""


class Complete(Exception):
    pass


class Fetch(dict):
    def __getitem__(self,pc):
        if pc in (STOP,DONE):
            raise Complete
        return super().__getitem__(pc)


def linked(root,archive):
    module=root/'tools/avr-motion-diagnostics'
    sys.path.insert(0,str(module))
    from linked_motion import Image,CPU
    assert sha256((module/'linked_motion.py').read_bytes()).hexdigest()==(
        'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e')
    img=Image(archive,'RF2000-X44')
    assert img.addr('PrintLine::queue')==QUEUE and img.addr('(anonymous namespace)::elapsedMs')==CLOCK
    name='(anonymous namespace)::supply'
    assert img.addr(name)==SUPPLY and img.sizes[name]==STATE.size==10
    assert img.code[CAP][:3]==(4,'lds',('r24','0x04C4'))
    assert img.code[DONE][:3]==(2,'and',('r17','r17'))
    assert img.code[START][:3]==(4,'lds',('r14','0x168F'))
    assert img.code[STOP][:3]==(2,'adiw',('r28','0x1f'))
    img.code=Fetch(img.code)
    return lambda:CPU(img)


def state(cpu):
    return STATE.unpack_from(cpu.mem,SUPPLY)


def section(cpu,start,end):
    cpu.setpair(28,FRAME)
    cpu.sreg=128
    cpu.sp=FRAME
    cpu.cy=0
    assert not cpu.r[1] and not cpu.return_stack
    try:
        cpu.run(start,2000)
    except Complete:
        assert cpu.pc==end and cpu.sreg&128 and cpu.sp==FRAME-3
        assert cpu.popreturn()==0x3fffe
    else:
        raise AssertionError('missing exit')


def execute(cpu,now,n,v,q,index,flags,motor,direction,delay=0,planner_depth=None):
    assert 0<=index<40 and 0<=q<40
    slot=QUEUE+65*index
    cpu.put(slot,flags)
    cpu.put(slot+2,motor)
    cpu.put(slot+3,direction)
    cpu.put(slot+52,v,2)
    cpu.put(slot+60,n,4)
    cpu.put(0x168f,q)
    cpu.put(CLOCK,now,4)
    cpu.calls.clear()
    # Ordinary host path. In prepareCheckedMove r3:r2 is the address.
    cpu.setpair(2,slot)
    cpu.r[4:8]=n.to_bytes(4,'little')
    cpu.r[16]=q if planner_depth is None else planner_depth
    cpu.put(FRAME+1,0xffff,2)
    before=state(cpu)
    section(cpu,CAP,DONE)
    ceiling=cpu.get(FRAME+1,2)
    assert ceiling!=0xffff and state(cpu)==before
    # In prepareQueueMove r3:r2 is the slot index.
    cpu.setpair(2,index)
    cpu.put(CLOCK,now+delay,4)
    section(cpu,START,STOP)
    return (ceiling,*state(cpu))


def check(make,job,rows):
    host.validate([(event,w[:8]) for event,w in rows],job)
    cpu=make()
    slots=set()
    calls=Counter()
    for event,w in rows:
        line=event[0]
        now,n,v,q,rate,count,age,steps,axis,index,flags,motor,direction=w[:13]
        assert state(cpu)==(now-age,rate,steps,axis,count),line
        got=execute(cpu,now,n,v,q,index,flags,motor,direction)
        assert got==w[13:],(line,got,w)
        calls.update(label for label,_ in cpu.calls)
        slots.add(index)
    assert slots==set(range(40))
    return calls


def controls(make,w):
    # Reuse the pre-state of G1 1209. Set the two clocks independently.
    now,n,v,q,rate,count,age,steps,axis,index,flags,motor,direction=w[:13]
    start=now-age
    assert (n,v,q,rate,count,age,steps,axis)==(4,54,39,48,8,593,28,0)
    def trial(at,delay=0,width=n,limit=v,depth=q,join=flags,primary=motor,mask=direction):
        cpu=make()
        STATE.pack_into(cpu.mem,SUPPLY,start,rate,steps,axis,count)
        return execute(cpu,start+at,width,limit,depth,index,join,primary,mask,delay)
    assert trial(1000)==(54,start+1000,48,0,0,1)
    assert trial(1000,delay=1)==(54,start+1001,0,0,0,1)
    assert trial(1001,limit=14939)==(0,start+1001,0,0,0,1)
    assert trial(1000,depth=31)==(48,start+1000,44,0,0,1)
    invalid=(start,48,28,0,0)
    assert trial(593,limit=48)==trial(593,join=flags & 127)==(54,*invalid)
    assert trial(593,width=65)==trial(593,primary=2)==trial(593,mask=direction|64)==(0,*invalid)


def main(root,archive):
    with patch.object(host,'WINDOW',WATCH),host.build(root,archive,observe) as binary:
        jobs=[shifted(j) for j in range(4)]+[start_e()]
        cases=[host.run(binary,job) for job in jobs]
    make=linked(root,archive)
    controls(make,cases[0][0][1208][1])
    for j,(job,(rows,total)) in enumerate(zip(jobs,cases,strict=True)):
        ticks,age,vmax,back,expired=REFERENCE[j]
        assert total==(20000,1746 if j==4 else 0,back,9,14 if j==4 else 13,1699905,ticks)
        assert len(rows)==5000 and rows[1208][1][2:7:4]==(vmax,age)
        assert [i for i,(_,w) in enumerate(rows,1) if w[5] and w[6]>1000]==([expired] if expired else [])
        w=rows[(expired or 1209)-1][1]
        assert (w[13],w[15])==((0,0) if expired else (54,48))
        calls=check(make,job,rows)
        divisions=(624,624,624,610,150)[j]
        assert calls==Counter(millis=(9991,9991,9991,9764,2407)[j],
                              __umulhisi3=divisions,__udivmodsi4=divisions)
        print(j,len(rows),'age',w[6],'cap',w[13],'new rate',w[15],calls)
    print('25000 linked decisions, 9 controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply clean-source-at-1b16d032 2995.zip')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
