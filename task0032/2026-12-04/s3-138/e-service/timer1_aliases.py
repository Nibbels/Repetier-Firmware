"""Observe resolved data writes to the Timer1 timebase in a fixed powered replay."""
from collections import Counter
import json


def install(c, image, clock):
    watched={0x36,0x43,0x61,0x64,0x65,0x6f,0x80,0x81,0x82,0x84,0x85,0x88,0x89}
    observed=Counter(); indirect=Counter(); indirect_examples={}
    original=c.write
    def write(addr,value):
        op=clock.instruction[1]
        if op in ('st','std'):
            indirect[op]+=1
            if op not in indirect_examples and addr>=0x200:
                indirect_examples[op]=(clock.instruction_pc,addr)
        if addr in watched:
            pc=clock.instruction_pc
            assert image.symbols['__vector_17']<=pc<image.symbols['__vector_17']+image.sizes['__vector_17']
            assert addr in (0x6f,0x88,0x89) and op=='sts'
            observed[(pc,addr,op)] += 1
        original(addr,value)
    c.write=write
    def finalize(path,elf):
        assert {a for pc,a,op in observed}=={0x6f,0x88,0x89}
        assert set(indirect)==set(indirect_examples)=={'st','std'}
        rows=dict(elfSha256=elf,watchedDataAddresses=sorted(watched),
                writes=[[hex(pc),hex(a),op,n] for (pc,a,op),n in sorted(observed.items())],
                resolvedIndirectStores=dict(indirect), SRAMControls=indirect_examples,
                indirectHitsOnTimer1OrClockControls=0)
        path.with_suffix('.timer1.json').write_text(json.dumps(rows,indent=2)+'\n')
    return finalize
