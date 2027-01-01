"""Closed G1 pair and M400 dispatcher on the new X44. Inputs as in verify-crossing.py."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
from runpy import run_path
import struct
import zlib

cross=run_path(str(Path(__file__).with_name('verify-crossing.py')))
PAIR='eca57372ab6ed3050507422da81e3132ec2b7cd9aa6c334abef44e480971530e'


def replay(seed,plan,line,n,mm):
    c=plan.start(seed,(35.,30.,2.25),0,0,1,1)
    cross['measured_mesh'](c,128)
    mesh,=[k for k in c.img.symbols if 'workingMesh' in k]
    base=c.img.addr(mesh)
    words=[(j,0) for j in range(1,12)]+[(0,j) for j in range(1,12)]
    words.extend((x,y) for x in range(1,12) for y in range(1,12))
    payload=b''.join(c.mem[base+24*x+2*y:base+24*x+2*y+2] for x,y in words)
    c.put(base+294,zlib.crc32(payload)^0xffffffff,4)
    layers=(0,2880,2560,320,2560,2880)
    struct.pack_into('<6i',c.mem,c.img.addr(cross['LAYERS']),*layers)
    def settled(number,x,ratio):
        # Actual M400 through the dispatcher on the same live state.
        assert not c.get(plan.COUNT) and not c.get(plan.ACTIVE,2)
        assert c.state()[:2]==(0,0) and c.get(0x6e)==5
        assert [c.symget('Printer::xyMotion',4,k) for k in (0,4,8,12)]==[x,4571,x,4571]
        assert [c.symget('Printer::zMotion',4,k) for k in (0,4,12,16)]==[2880,2880,0,0]
        struct.pack_into('<HHHHH35x',c.mem,plan.PTR,0x83,0,number,400,0)
        c.edges.clear()
        c.setpair(24,plan.PTR)
        c.execute(c.img.symbols['Commands::executeGCode(GCode*)'])
        assert not c.edges and c.sp==0x21ff and not c.return_stack
        seen={pc for pc,_,_ in c.trace}
        assert {c.img.find(prefix) for prefix in ('ExtrusionOutput::drain(','recalculateZCompensation(')}<=seen
        assert c.state()[:2]==(0,0) and c.get(0x6e)==5
        assert cross['layers'](c)==layers and cross['ledger'](c)==(ratio,0)
    settled(74,5333,0)
    assert line(c,75,None,-mm,-n)==-n
    settled(76,5333,0)
    assert line(c,77,55,-mm,3048)==3048
    settled(78,8381,cross['RATIO'])
    assert line(c,79,None,0,n)==n
    settled(80,8381,cross['RATIO'])
    assert line(c,81,35,0,-3048)==-3048
    settled(82,5333,0)
    assert c.symget('Printer::extrusionPlanner',12)==0
    return dict(xEachWay=3048,nominalE=0,reverse=-n,forward=n,net=0,remainder=0)


if __name__=='__main__':
    args=cross['arguments']()
    seed,meta=cross['setup'](args)
    assert sha256((args.partner/'mesh_pair.py').read_bytes()).hexdigest()==PAIR
    pair=importlib.import_module(args.partner.name+'.mesh_pair')
    plan=importlib.import_module(args.partner.name+'.planned')
    assert (pair.ACTIVE,pair.COUNT,pair.E)==(plan.ACTIVE,plan.COUNT,plan.E)
    for n,mm in ((280,1.),(112,0.4)):
        print(json.dumps(dict(mm=mm,image=meta['ELF'],result=replay(seed,plan,pair.line,n,mm),
                              releaseProof=False),sort_keys=True),flush=True)
