from types import SimpleNamespace
from warmup_observer import WarmQueue

def attempt(fault):
    p=WarmQueue.__new__(WarmQueue)
    p.queue=q=0x1688
    p.base=0xc60
    slot=11
    h=dict(flags=1,joinFlags=7,direction=0,task=0,primaryAxis=3)
    p.snapshot=lambda s:dict(h,flags=0 if fault=='header' else 1)
    p.generations={-4:dict(latest=h,activationCycle=1 if fault=='activated' else None)}
    p.vector_before=dict(generation=None)
    p.reservation=15
    p.pending_read=11 if fault=='retiring' else None
    p.pending_tail_commit=None
    p.warm_slots=[11,12,13,14]
    p.published=[1,2]
    p.retired=[]
    p.read_index=slot
    p.active_generation=p.last_selected_generation=-4
    p.count=4 if fault=='threshold' else 2
    p.fifo=[-4-i for i in range(p.count)]
    p.slots={slot+i:g for i,g in enumerate(p.fifo)}
    p.selections=[dict(generation=-4,slot=slot)]
    p.active_bytes=set()
    p.releases=[]
    p.clock=SimpleNamespace(vector=22 if fault=='vector' else 17,instruction_pc=0x1c0e4,now=lambda:100)
    name='StepExecutor::performQueueMove()'
    img=SimpleNamespace(symbols={name:0x1c08c},sizes={name:0x13c},flash=bytearray(0x20000))
    img.flash[0x1c0e4:0x1c0ec]=bytes.fromhex('1092891610928816')
    if fault=='opcode':
        img.flash[0x1c0eb]^=1
    data={q+2:slot,q+4:p.count,q:0x2b}
    p.c=SimpleNamespace(flag=lambda n:fault!='mask',img=img,get=lambda a,n=1:data[a])
    p.warm_wait(q if fault=='order' else q+1,int(fault=='high'))
    p.clock.instruction_pc+=6 if fault=='pc' else 4
    p.clock.now=lambda:103 if fault=='nested' else 102
    data[q]=0
    p.warm_wait(q+1 if fault=='dup' else q,int(fault=='low'))
    if fault:
        return
    assert p.releases==[dict(cycle=102,generation=-4)] and p.active_generation is None
    assert not p.active_bytes and p.waiting is None
    assert len(p.fifo)==2 and p.count==2

if __name__=='__main__':
    attempt(None)
    for fault in ('threshold','vector','retiring','activated','header','opcode','order','high','low','dup','nested','pc','mask'):
        try:
            attempt(fault)
        except AssertionError:
            continue
        raise AssertionError(('accepted damaged warmup release',fault))
    print('13 mutations rejected')
