"""X44 #2997/#1433 actual scan-point selection. Run with both ZIPs in order.

No peripheral time model. Stop before persist, moveXY or after requestAbort.
Use the positionProbe block of dispatchScanWork in each original listing.
"""
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
from struct import pack, unpack, unpack_from
import sys
from zipfile import ZipFile

import cold_boot
from cold_boot import linked
import solo_irq_preserve as raw

SPREAD, VALID, SELECT, NEAR = 0x29e6a, 0x29a8a, 0x38076, 0x29b4a
POSITION, MOVE, ABORT = 0x257a2, 0x25844, 0x256b0
CONFIG, INVALID, MISSING, PERSIST = 0xc1f4, 0xc248, 0xc324, 0xd090
MESH, LAST, POINT, STATUS = 0xaa3, 0xbc3, 0x44e, 0x91d
TIME, LENGTH, FEED = 0x4a9, 0x80a, 0x2ff
FACTORY = (tuple(range(15,226,20)),tuple(range(30,241,20)))
LIMIT = (230.,245.)
# Entries are real signed coordinate words at column 0 or row 0. Some
# intentionally exercise malformed headers after the profile's load gate.
SCENES = {
    'automatic': (FACTORY, LIMIT, (0,0)),
    'fixed': (FACTORY, LIMIT, (5,8)),
    'ends': (FACTORY, LIMIT, (1,255)),
    'trimmed': (((5,14,15,34,225,226), (8,29,30,54,240,241)), (230.875,245.5), (1,250)),
    'gap': (((15,20,56,93), (30,66,103,144)), LIMIT, (2,2)),
    'isolated': (((15,52,89), (32,70,108)), LIMIT, (2,2)),
    'overlap': (((15,16,18,22,25), (30,32,34,38,47)), LIMIT, (2,3)),
    'single': (((1,17,200), (30,)), (22,35), (3,0)),
    'wide': (((15,225,32766,32767), (30,32765,32767)), (32772,65536), (4,3)),
    'short': (FACTORY, (19.999,245), (3,4)),
    'empty': ((FACTORY[0], ()), LIMIT, (3,4)),
    'negative': (((-1,15,35), FACTORY[1]), LIMIT, (2,4)),
    'duplicate': ((FACTORY[0], (30,50,245,245)), LIMIT, (6,2)),
    'unordered': (((15,90,80), FACTORY[1]), LIMIT, (1,5)),
    'nan': (FACTORY, (float('nan'),245), (1,3)),
    'infinite': (FACTORY, (230,float('inf')), (2,1)),
}


def model(axis, sample, requested, coords, length):
    """Independent enumeration of permitted supports and physical mm bins."""
    length, = unpack('<f',pack('<f',length))
    if not isfinite(length) or any(x < 0 for x in coords) or tuple(sorted(set(coords))) != coords:
        return None
    supports = {i:x for i,x in enumerate(coords,1) if (15,30)[axis] <= x <= length-5}
    if not supports:
        return None
    if requested:
        anchor = min(supports,key=lambda i: abs(i-requested))
    else:
        anchor = list(supports)[sample*len(supports)//256]
    selected = [supports[anchor]]
    for i in (anchor+1,anchor-1):
        if i in supports and abs(supports[i]-supports[anchor])+4 <= 40:
            selected.append(supports[i])
            break
    allowed = sorted({x+j for x in selected for j in range(-2,3)
                      if min(supports.values()) <= x+j <= max(supports.values())})
    assert allowed and max(allowed)-min(allowed) <= 40
    return anchor,allowed[sample*len(allowed)//256]


def interleave(x,y):
    # Inverse of the expected even/odd bit extraction. Choose clock words
    # independently of the linked forward computation.
    return sum(((x >> i & 1)+2*(y >> i & 1)) << (2*i) for i in range(8))


def install(c, scene):
    grids,lengths,anchors = SCENES[scene]
    c.put(MESH,10,2)  # admitted format, not a replay of profile loading
    c.put(MESH+298,1)
    for axis,grid in enumerate(grids):
        assert len(grid) <= 11
        for i,mm in enumerate(grid,1):
            c.put(MESH+(24,2)[axis]*i,mm,2)
        c.put(LAST+axis,len(grid))
    c.mem[LENGTH:LENGTH+8] = pack('<2f',*lengths)
    c.mem[POINT:POINT+2] = bytes(anchors)


class Probe(cold_boot.boot_cpu()):
    def boundary(self,pc):
        if pc in (MOVE,ABORT):
            raise cold_boot.Done
        if pc in (SPREAD,NEAR,0x16a74):
            self.inputs.append((pc,bytes(self.r[20:26])))
        assert pc != 0x31b5e
        return False

    def write(self,a,v):
        # The selection may only store the admitted indices or flag abort.
        if a < 0x2100 and a != 0x5f:
            assert a in (POINT,POINT+1,STATUS,STATUS+1,STATUS+2)
            self.writes.append((a,v))
        super().write(a,v)


def position(img,scene,x,y,anchors=None):
    c = Probe(img)
    install(c,scene)
    grids,lengths,previous = SCENES[scene]
    if anchors is None:
        anchors = previous
    c.mem[POINT:POINT+2] = bytes(anchors)
    c.put(POINT-2,3)  # position phase
    c.mem[STATUS:STATUS+3] = bytes([0,5,7])
    feeds = (80.,100.) if x%2 else (85.,60.)
    c.mem[FEED:FEED+8] = pack('<2f',*feeds)
    high = 0x55aa
    when = high<<16 | (interleave(x,y)^high)
    c.put(TIME,when,4)
    c.inputs,c.writes = [],[]
    c.sreg = 128
    try:
        c.run(POSITION,10000)
    except cold_boot.Done:
        pass
    assert c.sp == 0x21ff and not c.return_stack and c.flag(7) and not c.r[1]
    assert [pc for pc,r in c.inputs[:3]] == [SPREAD,NEAR,NEAR]
    assert c.inputs[0][1][2:] == pack('<I',when)
    for axis,s in enumerate((x,y)):
        assert c.inputs[axis+1][1][::2] == bytes([anchors[axis],s,axis])
    expected = [model(k,s,anchors[k],grids[k],lengths[k]) for k,s in enumerate((x,y))]
    actual = tuple(c.mem[POINT:POINT+2])
    if None in expected:
        assert c.pc == ABORT and actual == anchors and len(c.inputs) == 4
        assert c.inputs[-1][0] == 0x16a74 and c.inputs[-1][1][4] == 8
        assert c.writes == [(STATUS,8),(STATUS+1,0),(STATUS+2,0)]
        result = None
    else:
        assert c.pc == MOVE and len(c.inputs) == 3
        assert actual == tuple(a for a,p in expected)
        assert c.writes == list(enumerate(actual,POINT))
        feed,gy,gx = unpack_from('<3f',c.r,14)
        assert (gx,gy,feed) == (expected[0][1],expected[1][1],min(feeds))
        result = (actual,gx,gy)
    return result,c.cy


class Command(cold_boot.boot_cpu()):
    def boundary(self,pc):
        if pc in (INVALID,MISSING,PERSIST):
            raise cold_boot.Done
        if pc in (VALID,SELECT,NEAR):
            self.inputs.append(pc)
        return False

    def write(self,a,v):
        assert a >= 0x2100 or a == 0x5f
        super().write(a,v)


def setting(img,scene,xb,yb,sample):
    # Entry after dispatch to configureZOffsetScan. One GCode object in SRAM,
    # pointer in r24:r25 and r16:r17, frame for the actual patch records.
    c = Command(img)
    install(c,scene)
    grids,lengths,previous = SCENES[scene]
    c.sp = frame = 0x2170
    c.setpair(28,frame)
    c.sreg = 128
    c.put(0x7c3,1)  # outputsAdmitted, no active scan, no job termination
    ptr = 0x1690
    c.setpair(16,ptr)
    c.setpair(24,ptr)
    c.put(ptr,8*int(xb is not None)+16*int(yb is not None),2)
    c.put(ptr+10,xb or 0,4)
    c.put(ptr+14,yb or 0,4)
    samples = (sample,255-sample)
    c.put(TIME,interleave(*samples),4)
    c.inputs = []
    try:
        c.run(CONFIG,12000)
    except cold_boot.Done:
        pass
    assert c.sp == frame and not c.return_stack and c.flag(7) and not c.r[1]
    assert tuple(c.mem[POINT:POINT+2]) == previous
    expected = list(previous)
    axes = []
    for axis,bits in enumerate((xb,yb)):
        if bits is None:
            continue
        axes.append(axis)
        value, = unpack('<f',pack('<I',bits))
        if not 0 <= value < 256:
            assert c.pc == INVALID and c.inputs == [VALID]*len(axes)
            return c.pc,b'',c.cy
        chosen = model(axis,samples[axis],int(value),grids[axis],lengths[axis])
        expected[axis] = chosen[0] if chosen else 0
    assert c.inputs == [VALID]*len(axes)+[SELECT,NEAR]*len(axes)
    assert list(c.r[14:16]) == expected
    if any(not expected[i] for i in axes):
        assert c.pc == MISSING
        return c.pc,b'',c.cy
    assert c.pc == PERSIST and c.pair(24) == frame+1 and c.r[22] == len(axes)
    patches = b''.join(pack('<HBI',0xa03+i,1,expected[i]) for i in axes)
    assert c.mem[frame+1:frame+1+len(patches)] == patches
    return c.pc,patches,c.cy


def clock(img,when,word):
    c = linked.CPU(img)
    c.r[22:26] = pack('<I',when)
    c.run(SPREAD,150)
    assert c.pair(24) == word
    return c.cy


def sweep(img):
    times = []
    for word in range(65536):
        high = word*40503 & 65535
        when = high<<16 | (interleave(word&255,word>>8)^high)
        times.append(clock(img,when,word))
    for when,word in ((0,0),(65535,65535),(65536,1),(0xffffffff,0)):
        times.append(clock(img,when,word))
    assert len(times) == 65540 and set(times) == {105}
    print('CLOCK',len(times),times[0],flush=True)
    samples = [unpack('<I',pack('<f',i+fraction))[0] for i in range(256) for fraction in (0.,0.75)]
    samples += [1,0x80000000,0x80000001,0x437fffff,0x43800000,0xbf800000,
                0x7f7fffff,0x7f800000,0xff800000,0x7fc00000,0xffc00001]
    commands = [setting(img,'trimmed',x,y,j%256) for j,u in enumerate(samples) for x,y in ((u,None),(None,u))]
    commands += [setting(img,scene,x,y,s) for scene in SCENES
                 for u in (0,0x40100000,0x437fffff) for s in (0,127,255)
                 for x,y in ((u,None),(None,u),(u,u))]
    commands += [setting(img,'fixed',x,y,1) for x,y in ((0,0x43800000),(0xbf800000,0),(0x7fc00000,0x7fc00000))]
    counts = [sum(pc == addr for pc,_,_ in commands) for addr in (INVALID,MISSING,PERSIST)]
    assert counts == [19,126,1336] and len(commands) == sum(counts)
    print('SETTINGS',len(commands),'invalid, missing, persist',counts,flush=True)
    runs = []
    for scene in SCENES:
        for x in range(256):
            y = (73*x+51)%256
            result,t = position(img,scene,x,y)
            runs.append((result,t))
            if result is not None:
                saved = result[0]
                repeated,t = position(img,scene,255-x,255-y,saved)
                assert repeated[0] == saved
                runs.append((repeated,t))
    denied = sum(r is None for r,t in runs)
    assert len(runs) == 6400 and denied == 1792
    print('POSITION',len(runs),'abort',denied,flush=True)
    return times,commands,runs


def image(path,pins):
    text = raw.image(path,pins)
    img = linked.Image(path,raw.BOARD)
    assert img.flash[:len(text)] == text
    with ZipFile(path) as z:
        listing = z.read(raw.BOARD+'/disassembly.txt').decode()
    checked = set()
    for line in listing.splitlines():
        m = re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*([a-z]+)',line)
        if m and int(m[1],16) >= 0x5094:  # Skip the pre-CRT string pool.
            at = int(m[1],16)
            size = img.code[at][0]
            assert bytes.fromhex(m[2]) == text[at:at+size]
            checked.add(at)
    assert checked == {pc for pc in img.code if pc >= 0x5094}
    for name,address in [('millis',0x8b54),('ScanPointSpread::fromMillis(',SPREAD),
                         ('Calibration::validIndex(',VALID),('Calibration::selectIndex(',SELECT),
                         ('ScanSession::requestAbort(',0x16a74),('Calibration::moveXY(',0x31b5e),
                         ('dispatchScanWork(',0x24802),('scanNeighborhood(unsigned char, unsigned char, unsigned char) [',NEAR)]:
        assert img.find(name) == address
    for name,address in [('Printer::axisLengthMM_',LENGTH),('Printer::homingFeedrate_',FEED),
                         ('Calibration::scanSession',STATUS),('(anonymous namespace)::elapsedMs',TIME)]:
        assert img.addr(name) == address
    for key,address,size in [('11workingMeshE.',MESH,299),('11zOffsetScanE.',POINT-2,16),
                             ('15outputsAdmittedE.',0x7c3,1),('12commandQueueE.',0x1690,93)]:
        symbol, = [name for name in img.symbols if key in name]
        assert img.addr(symbol) == address and img.sizes[symbol] == size
    assert img.code[PERSIST][1:3] == ('call',('0x11d34',))
    assert img.code[MOVE][1:3] == ('call',('0x31b5e',))
    return img


def controls(img):
    # Mutate one decoded operand in memory after archive verification.
    # Each unchanged call must succeed before its changed version fails.
    rows = [
        (0x29e76,'r1', clock,(0x5555,0x00ff)),
        (0x29a94,'0x44', setting,('fixed',0x43800000,None,0)),
        (0x38086,'r1', setting,('fixed',0x40100000,None,0)),
        (0xd070,'0x03', setting,('fixed',0,0,124)),
        (0xc312,'r1', setting,('fixed',0,0,0)),
        (0x29b82,'0x10', position,('ends',0,0)),
        (0x29b78,'0x1F', position,('automatic',0,0)),
        (0x29bce,'0xC0', position,('trimmed',255,255)),
        (0x29ce2,'0x24', position,('gap',255,0)),
        (0x29ce2,'0x26', position,('isolated',255,0)),
        (0x29d1a,'0x24', position,('gap',255,0)),
        (0x28092,'0x16', position,('fixed',140,170)),
        (0x257c4,'r1', position,('fixed',13,17)),
        (0x257e0,'r16', position,('fixed',13,17)),
        (0x257d4,'r25', position,('automatic',0,0)),
        (0x257d8,'0x07', position,('empty',13,17)),
    ]
    for pc,replacement,fn,args in rows:
        fn(img,*args)
        prior = img.code[pc]
        size,op,operands,note = prior
        assert operands[-1] != replacement
        img.code[pc] = (size,op,operands[:-1]+(replacement,),note)
        try:
            fn(img,*args)
        except AssertionError:
            continue
        finally:
            img.code[pc] = prior
        raise AssertionError(('accepted changed operand',hex(pc)))
    print('CONTROLS',len(rows),flush=True)


def main():
    assert sha256(Path(linked.__file__).read_bytes()).hexdigest() == 'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e'
    assert sha256(Path(cold_boot.__file__).read_bytes()).hexdigest() == 'ba7d56792e27ccfd9d0d417a67a7a3d6ce9370eced1f5063c844eb704e0f5f80'
    results = []
    for path,pins in zip(sys.argv[1:],raw.PINS,strict=True):
        img = image(Path(path),pins)
        print(Path(path).name,raw.BOARD,raw.REV,flush=True)
        controls(img)
        results.append(sweep(img))
    assert results[0] == results[1]
    print('X44 scan pair matched, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main()
