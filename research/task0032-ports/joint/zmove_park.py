"""X44 #2995, distinguish the two pause failures from an E clock failure.

Requires the reviewed storage inventory, valid arithmetic and check().
Use zmove.check() as well when applying both proofs in the same pass.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack, unpack_from
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_faultclock as clock
import solo_irq_objects as objects
import solo_qual_startup as startup
import solo_qual_xzdirect as direct
from joint import zmove

fault = zmove.fault
PAIRS = {(0xe7f4,0x246d0),(0xe7f6,0x246ce)}
FILES = ('Configuration.h RF2000.h MotionNumericDomain.h EepromZoneValidation.h '
         'EepromZoneSession.h EepromZonePatch.h EepromZoneLayout.h EepromZoneCodec.h '
         'EepromZoneLive.cpp EepromZoneRuntime.cpp Extruder.cpp Extruder.h '
         'Printer.h Printer.cpp ZMotion.cpp PrintPause.h PrintPause.cpp GCodeMotion.cpp RMathBounds.h').split()
SOURCE = '5f515bddc301e20995afd235f550570d00f02b56e1a26ad8f9903a9a0670a460'


def bits(v):
    return unpack('<I',pack('<f',v))[0]


def f32(v):
    return unpack('<f',pack('<f',v))[0]


def envelope():
    # Bound accepted XY, Z and E independently. Use monotonicity at
    # powers of two to avoid precision assumptions near the true cut.
    assert f32(1*f32(0.1))<0.5 and f32((1<<20)*f32(0.1))>=65535.5
    assert f32(1*0.25)<0.5 and f32((1<<18)*0.25)>=65535.5
    # Z compares directly with 1 and 65536. A later calibration need
    # not preserve the old ratio, travel bound or even the same scale.
    maximum = f32((1<<31)-1)
    assert maximum==1<<31
    for axis,limit in enumerate((1<<20,1<<20,1<<16,1<<18)):
        for scale in (1,limit):
            assert 0<bits(scale)<0x7f800000
            if axis==3:
                for mm in (-0.0,0.0,1.0,5.0):
                    raw = bits(mm*scale)
                    assert raw<0x4f000000 or raw==0x80000000
            else:
                for mm in (-maximum,0,maximum):
                    assert bits(mm*scale)&0x7fffffff<0x7f800000
    return dict(maxE=5*(1<<18),maxXYZ=1<<51)


def source(root):
    data = b''.join((Path(root)/'Repetier'/f).read_bytes() for f in FILES)
    if not __debug__ or sha256(data).hexdigest()!=SOURCE:
        raise ValueError('Different parking or calibration source')
    # Reviewed publication paths in zmove_park.md.
    for token in (b'if(!validBlock(id,data,n))return false;',
                  b'if(read!=Result::Ok)return read;',b'if(!publish(id,data,n,alerts,edits,count))',
                  b'if (!deriveParkingSteps(axis, mm[axis], checked)) return false;',
                  b'parkMm_[axis] = mm[axis]',b'RMath::clamp(mm[axis], 0.0f, 5.0f)'):
        assert token in data,token
    return envelope()


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x1c862,0x1c9fe,0x1c9f8,0x2797a,0x2797c,0x27998,
                             0x2799a,0x279c8,0x279d4,0x279dc,0x279de,0x279e8,
                             0x279ec,0x279f2,0x279f4,0x27a08,0x27a0e,0x27a16,0x27a46)]==[
        ('cpse','r24, r1'),('cpse','r24, r1'),('ldi','r24, 0x03'),('subi','r30, 0x77'),
        ('sbci','r31, 0xfb'),('brcs','.+34'),('ldi','r24, 0x00'),('brcc','.-48'),
        ('call','0x3ba78'),('cpi','r28, 0x03'),('brne','.+44'),('ldi','r18, 0x4f'),
        ('brcs','.+8'),('sbci','r27, 0x80'),('brne','.-92'),('ldi','r24, 0x01'),
        ('call','0xd6c8'),('sbrc','r7, 7'),('brcs','.+2')]
    assert [op(p) for p in (0xd6c8,0xd6ca,0xd6de,0xd6e0,0xd6e6,0xd6e8,
                             0xba76,0xba7e,0xba80,0xbab0,0xbab2,0xbb74,0xbb76,0xbbfc)]==[
        ('cpi','r24, 0x02'),('brne','.+18'),('ldi','r25, 0x04'),('mul','r24, r25'),
        ('subi','r30, 0x4f'),('sbci','r31, 0xf9'),('ldi','r25, 0x04'),('ldi','r30, 0x6a'),
        ('ldi','r31, 0x0a'),('adiw','r30, 0x04'),('cpi','r24, 0x04'),('ldi','r20, 0xa0'),
        ('ldi','r21, 0x40'),('call','0x3bd46')]
    for j in range(4):
        assert op(0x1c9e2+4*j)==('lds',f'r{20+j}, 0x{0xa7d+j:04x}')
        assert op(0xd6cc+4*j)==('lds',f'r{22+j}, 0x{0x47e+j:04x}')
        assert op(0xbaa4+2*j)==('std',f'z+{7+j}, r{20+j}')
        assert op(0xa7ee+2*j)==('ldd',f'r{8+j}, y+{9+j}')
        assert op(0xa7f6+4*j)==('sts',f'0x{0x495+j:04x}, r{8+j}')
        assert op(0x350c0+2*j)==('st',f'z+, r{22+j}')
    for p in (0x271e2,0x2721a,0x27256):
        assert op(p)==('call','0x3ba78') and op(p+4)==('call','0x3be2a')


def inventory_check(archive,code,guard):
    """Optional independent replay of the foreground address inventory."""
    import json
    from joint import faultflags as flags
    inventory,st,mem = flags.inventory,flags.st,flags.mem
    graph = st.local.frame.fg.graph(code)
    owners = mem.axis.allocation(archive)
    def hits(rows):
        return {p:{a for _,a in row}&guard for p,row in rows.items()
                if st.word(code,p)&512 and any(a in guard for _,a in row)}
    y = flags.offsets.offsets(code,graph,set())
    assert not {p for p,(_,t) in y.items() if st.word(code,p)&512 and set(t)&guard}
    rows,_ = st.analyze(code,graph,owners,mem.queue.labels(code,graph))
    assert not hits(rows) and not hits(mem.axis.analyze(code,graph,owners))
    assert hits(mem.spill.analyze(code,graph,owners))=={
        0x350c0+2*j:{0x80a+4*i+j for i in range(3)} for j in range(4)}
    # The 1,641 verified groups cover the remaining X/Z sites after
    # the fixed queue, peripheral and local frame owners and direct.pause.
    job = archive,inventory.BASES[inventory.DURABLE],(inventory.DURABLE[0],*inventory.irq.PINS[0][1:])
    groups,remaining,*_ = inventory.inspect(job)
    rows = sorted((p,sorted(t)) for group,_ in groups for p,t in group.items())
    assert not remaining and len(rows)==len(dict(rows))==1641
    assert sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()==flags.audit.TARGETS
    assert hits(dict(rows))=={0x1c6ee+2*j:{0x2aa+j} for j in range(4)}


def writers(build,graph,op,replay):
    code = build.flash[:build.text_size]
    data = build.flash[build.text_size:]
    assert unpack_from('<4f',data,0x289)==(f32(152.38),f32(152.38),1280,1)
    assert unpack_from('<f',data,0xaa)==(280,) and unpack_from('<i',data,0x27e)==(0,)
    startup.startup(code,graph)
    assert 0xa7b6 not in startup.before(graph,False)
    # The source ownership argument is restricted to this exact inventory.
    # Check all direct stores and the indirect interrupt addresses here.
    expected = {0x35e86,0x35e8a}
    guard = {0x89a,0x89b}
    def store(p,addr):
        for j in range(4):
            q = p+4*j
            assert op(q)[0]=='sts' and op(q)[1].startswith(f'0x{addr+j:04x}, ')
            expected.add(q)
            guard.add(addr+j)
    def constants(p,addr,values):
        for i,value in enumerate(values):
            pc = p+24*i
            for j,b in enumerate(pack('<f',value)):
                assert op(pc+2*j)==('ldi',f'r{24+j}, 0x{b:02x}')
                assert op(pc+8+4*j)[1].endswith(f', r{24+j}')
            store(pc+8,addr+4*i)
    for p in (0x1350c,0x36296):
        store(p,0xa71)
        assert all(op(p+4*j)[1].endswith(', r1') for j in range(4))
        constants(p+16,0xa75,(200,30,1))
    constants(0x35c0e,0x80a,(230,245,200))
    for p in (0x129fe,0x1e0ba,0x3524e):
        store(p,0x2aa)
    for p in (0x1e0d8,0x3506c):
        store(p,0x48d)
        store(p+16,0x489)
    for p,a in ((0x35098,0x491),(0xa7f6,0x495),(0x271ea,0x6b1),(0x27222,0x6b5),(0x2728c,0x47e)):
        store(p,a)
    assert zmove.motors.stores(op,graph[1],guard)==expected
    for v in clock.raw.VECTORS:
        pcs = clock.raw.audit(code,v)[1]
        assert not zmove.motors.stores(op,pcs,guard)
        assert not any(t & guard for t in objects.walk(code,v).values())
    assert len(direct.pause(code,graph))==44
    if replay:
        inventory_check(replay,code,guard)
    return len(expected)


def graph_check(build,replay,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x1c862:'r24, r2',0x1c9f8:'r24, 0x04',0x2797a:'r30, 0x78',
        0x279e8:'r18, 0x4e',0x279f2:'r27, 0x81',0x27a08:'r24, 0x00',0x27a16:'r7, 6',
        0x27a46:'.+4',0xd6e8:'r31, 0xff',0xbaa4:'z+6, r20',0xbb76:'r21, 0x41',
        0xa7ee:'r8, y+10',0x350c0:'z+, r23',0x2725a:'0x3be38'})
    clock.check_graph(ins,irq,g,r,c,build.flash[:build.text_size])
    for p,caller in ((0x1c862,0x1c866),(0x1c9fe,0x1ca02)):
        assert r[caller]=={p} and g[p]=={p+2,caller} and r[p]=={p-4}
        assert c[p-4]==0x27952
    assert r[0x2799a]=={0x27998,0x279c8,0x279f4,0x27a18,0x27a48}
    assert r[0x2799c]=={0x2799a,0x27a0a} and r[0x27a0a]=={0x27a08}
    assert g[0x27a16]=={0x27a18,0x27a1a} and g[0x27a46]=={0x27a48,0x27a4a}
    assert g[0x279ec]=={0x279ee,0x279f6} and g[0x279f4]=={0x2799a,0x279f6}
    n = writers(build,(None,g,r,c),partial(fault.dms.axes.op,ins),replay)
    return dict(conditional=True,releaseProof=False,directStores=n,remainingCaller=hex(0xa9c8))


def check(archive,root,*,replay=False):
    bounds = source(root)
    task = partial(graph_check,fault.builds.inspect(archive),archive if replay else None)
    with patch.object(fault,'check_graph',task):
        return dict(**fault.prepare(archive,root),**bounds)


class Proof(zmove.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            if key in PAIRS and slots==1:
                # The only change is the first A before the long failure
                # path. Shorter paths retain every previous A position.
                assert when==(7,0) and times[:2]==(1 if key[0]==0xe7f4 else 506,1095)
                slots = 0
            yield prices,times,when,slots,a,o


if __name__=='__main__':
    if len(sys.argv) not in (3,4) or sys.argv[3:] not in ([],['--inventory']):
        raise SystemExit('zmove_park.py SOURCE 2995.zip [--inventory]')
    source_path,archive_path = (Path(s).resolve() for s in sys.argv[1:3])
    print(check(archive_path,source_path,replay=len(sys.argv)==4))
