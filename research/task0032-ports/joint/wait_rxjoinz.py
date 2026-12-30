"""X44 #2995. N16 moves from X30 to X61 without a Z correction or cadence scaling."""
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxjoincut as j, wait_rxwakez as z, wait_rxsettle as proof

CUT = 'da3736bb11c3db74274e205bcfae8a8255279462853e92a7105a043e99897dee'
SCALE = 'bdb7dbb382844548713c85c0c95ae83ca5499334eeb78ee33303bcd9cb7b60c2'


def fields(mem):
    if (len(mem)!=8704 or struct.unpack_from('<iiii',mem,0xa46)!=(30,0,30,0)
            or struct.unpack_from('<iiiii',mem,0x45e)!=(256,256,0,0,0)
            or any(mem[0x790:0x792]) or any(mem[0x7da:0x7e2]) or any(mem[0xa66:0xa6a])):
        raise ValueError('Expected settled X30 Y0 Z256 and a neutral cadence cache')
    j.cut.scale.fields(mem)
    return dict(x=30,y=0,z=256,correction=0,scale=0,cache=0)


def initial(args):
    """Use the pinned private observation or regenerate it in the same software model."""
    if len(args)==2:
        mem,regs = [p.read_bytes() for p in args]
        j.sample(j.META,mem,regs)
        return fields(mem)
    if len(args)!=6:
        raise ValueError('Expected memory and registers or all six simulation inputs')
    seen = []
    check = j.sample
    def capture(meta,mem,regs):
        row = check(meta,mem,regs)
        seen.append(fields(mem))
        return row
    with patch.object(j,'sample',capture):
        j.observe(args)
    row, = seen
    return row


def geometry(slot):
    if (len(slot)!=65 or slot[0]!=0xcf or slot[0]&z.FIRST or slot[3]!=0x9f
            or struct.unpack_from('<IIII',slot,4)!=(31,0,0,3) or slot[60:]!=b'\x1f\0\0\0\0'):
        raise ValueError('Expected the published N16 direction, geometry and flags')
    xs = z.job.moves()[1:3]
    assert xs==(30,61) and z.job.Z==256
    profile = z.job.profile()
    assert profile.reference==profile.manual==0
    assert z.job.local.targets(profile,xs,(0,0),(256,256),live=(0,0))==(0,0)
    assert list(z.job.heights(profile,xs))==[0]*32
    return xs


def controls(img):
    """Check all N16 positions under a favorable minimum, including the first one."""
    cpu = z.batch.Piece(img)
    slot = j.B+65
    cpu.mem[slot:slot+65] = j.join.N16
    for addr,val,size in ((z.batch.FRONT,slot,2),(0x78b,1,1),(0x78c,987,2),(0x428,256,4),
                          (0x462,256,4),(0x430,0,1)):
        cpu.put(addr,val,size)
    counts = [0,0]
    for k in range(32):
        cpu.put(slot+60,31-k,4)
        cpu.put(0xa46,30+k,4)
        cpu.put(0xa4e,30+k,4)
        for require,executed in ((0,0),(1,0),(1,1)):
            for positive in (0,1):
                cpu.put(slot,j.join.N16[0]|(positive*z.FIRST))
                cpu.r[24],cpu.r[22] = require,executed
                cpu.pushreturn(0x91ce)
                cpu.part(0x2064a,0x91ce)
                assert {0x206b2,0x1ee30,0x20a42,0x20a44}<=set(cpu.steps)
                assert (0x20a46 in cpu.steps)==(not positive)
                expected = positive and (not require or executed or 0<k<31)
                assert cpu.r[24]==expected
                counts[positive]+=int(cpu.r[24]==positive)
    assert counts==[96,94]
    return counts


def run(archive,sources,report,scale,*args):
    if not __debug__:
        raise ValueError('Enable assertions')
    a = proof.load('JOINCUT',report.read_bytes(),CUT)
    b = proof.load('FIRSTSCALE',scale.read_bytes(),SCALE)
    assert a['cut']['memory']==j.PIN and a['motion']==j.join.motion() and a['head']==21
    assert b['cut']==j.cut.scale.ROW and b['scale']==0 and b['setterCalls']==5
    start = initial(args)
    files = z.job.sense.sources(sources)
    z.writers(files)
    z.job.sense.writes(files)
    z.job.sense.anchors(files)
    z.job.gate.anchors(files)
    z.job.anchors(files)
    assert j.cut.scale.source(files)==b['calls']
    xs = geometry(j.join.N16)
    img = z.batch.a.tx.w.cold_boot.linked.Image(archive,z.batch.a.tx.w.image.BOARD)
    negative,positive = controls(img)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=CUT,scaleProof=SCALE,at=j.AT,start=start,x=xs,positions=32,
                join=j.join.N16[0],rejected=negative,control=positive)


if __name__=='__main__':
    args = [Path(s).resolve() for s in sys.argv[1:]]
    print('WAIT_RXJOINZ',json.dumps(run(*args),sort_keys=True))
