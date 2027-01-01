"""X44. Linked G1 layer detection and independent compensation snapshots.
No step execution or elapsed time. The caller verifies each linked image.
"""
import struct
from . import planned as plan

LAYERS = 'Printer::layers'
ZM = 'Printer::zMotion'
ECMP = 'Printer::extrusionCompensation'


def start(seed):
    c = plan.start(seed,(65.,40.,.125),0,0,0,1)
    assert layers(c)==(0,0,0,1280)
    # Format 10, flat bottom -16 at X >=55, top zero at X <=35.
    mesh, = [s for s in seed.symbols if 'workingMesh' in s]
    m = seed.addr(mesh)
    assert seed.sizes[mesh]==299
    c.put(m,10,2)
    for i in range(1,12):
        c.put(m+24*i,15+20*(i-1),2)
        c.put(m+2*i,30+20*(i-1),2)
        for j in range(1,12):
            c.put(m+24*i+2*j,16 if i>=3 else 0,2)
    c.put(m+288,0x0b0b,2)
    c.put(m+292,16,2)
    c.put(m+298,1)
    c.symput(ZM,1,offset=42)
    return c


def layers(c):
    return struct.unpack_from('<4i',c.mem,c.img.addr(LAYERS))


def g1(c,x=0,y=0,z=0,e=0):
    # z and e in units of 1/1280 and 1/8 mm. Absent fields are zero.
    import planner_foreground as planner
    count,old = c.get(plan.COUNT),planner.tx_state(c)
    previous_e = planner.fget(c,'Printer::extrusionPlanner')
    flags = 0x185 | (8 if x else 0) | (16 if y else 0) | (32 if z else 0) | (64 if e else 0)
    struct.pack_into('<HHHHHfffff15x',c.mem,plan.PTR,flags,0,100+count,0,1,x,y,z/1280,e/8,300)
    cpu = plan.linked.CPU(c.img)
    cpu.mem = c.mem
    cpu.setpair(24,plan.PTR)
    cpu.sreg = 128
    cpu.run(c.img.symbols['Commands::executeGCode(GCode*)'],300000)
    assert not cpu.edges and cpu.minsp>plan.PTR+45 and planner.tx_state(c)==old
    assert c.get(plan.COUNT)==(count+1 if count else 5)
    slot = plan.Q+65*((c.get(plan.COUNT-1)-1)%40)
    delta = struct.unpack_from('<4I',c.mem,slot+4)
    assert [bool(n) for n in delta]==[bool(n) for n in (x,y,z,e)]
    if z:
        assert c.symget('Printer::cartesianPlanner',4,8)==z
    if e:
        assert delta[3]==35 and bool(c.get(slot+3)&8)==(e/8>previous_e)


def sample(c,z):
    # Probe the executing coordinate on a copy. Leave the planner untouched.
    p = plan.hand.Cpu(c.img)
    p.mem[:] = c.mem
    p.symput(ZM,z,4,0)
    p.symput(ZM,z,4,4)
    p.execute(c.img.find('recalculateZCompensation('))
    assert layers(p)==layers(c) and not p.edges and not p.symget(ECMP,4,4)
    assert p.symget(ZM,4,16,signed=True)==0  # appliedCorrection remains unchanged
    return p.symget(ZM,4,12,signed=True),p.symget(ECMP,4)


def run(seed, mode, old):
    c = start(seed)
    g1(c,z=256)
    g1(c,x=65.25,e=1)
    assert layers(c)==(0,256,0,256)
    g1(c,z=512)
    g1(c,y=40.25,e=2)
    assert layers(c)==(0,512,256,256)
    g1(c,e=1)  # retract
    g1(c,z=768,x=65.5 if mode=='xyz' else 0,y=40.375 if mode=='xyz' else 0,
       e=2 if mode in ('ze','xyz') else 0)
    if mode=='up':
        g1(c,e=2)
    if mode=='xy':
        g1(c,x=65.5,y=40.375,e=2)
    confirmed = mode in ('xy','xyz') or (old and mode in ('up','ze'))
    assert layers(c)==((0,768,512,256) if confirmed else (768,512,256,256))
    g1(c,z=512)
    if mode=='down':
        g1(c,e=2)
    g1(c,x=65.75,e=3)
    s = 512 if confirmed else 256
    assert layers(c)==(0,512,0 if confirmed else 256,s)
    low = sample(c,512)
    assert low==((-16,0) if confirmed else (-3,419430))
    # Boundaries in isolation before the next layer is planned.
    assert [sample(c,t)[1] for t in (s,s+1,s+319,s+320)]==[0,419430,419430,0]
    g1(c,z=768)
    g1(c,y=40.5,e=4)
    assert layers(c)==(0,768,512,s)
    high = sample(c,768)
    assert high==((-3,419430) if confirmed else (0,104858))
    return dict(fade=(s,s+320),z512=low,z768=high)


def check(img,source,mode):
    assert mode in ('before','after')
    assert (img.sizes[LAYERS],img.sizes[ZM],img.sizes[ECMP])==(16,43,8)
    seed = plan.seed(img,source)
    return {name:run(seed,name,mode=='before') for name in ('down','up','ze','xy','xyz')}


if __name__=='__main__':
    import sys
    from .deposition import load
    source,a,b=sys.argv[1:]
    result=check(load(a,3002),source,'before')
    print(result,flush=True)
    assert check(load(b,1438),source,'before')==result
