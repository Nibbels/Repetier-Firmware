"""Independent format-10 EEPROM/RAM inputs for live measured-profile edits.

A verified warm snapshot is an explicit premise, not a simulated firmware
load or a proof of boot reachability. All actual timed writes still belong to
the linked code. The byte oracle is independent of its C++ representation.
"""
import math
import struct
import zlib

FIRST = 0x4000
SECTOR = 1536
SELECTOR = 0x7c00
PAGE = 64
DIMS = {'RF1000': (13, 12), 'RF2000': (12, 12),
        'RF2000v2': (11, 14), 'RF2000-X44': (12, 12)}


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def fine_steps(fine, scale):
    assert 1 <= scale < 65536
    value = f32(f32(f32(fine)*f32(scale))/128000)
    return math.floor(value+0.5) if value >= 0 else math.ceil(value-0.5)


class ProfileSeed:
    def __init__(self, *, slot, xs=(), ys=(), depths=(), reference=0,
                 manual=0, sense=0, delta=5):
        assert 0 <= slot <= 9 and delta in (-5, 5) and 0 <= sense <= 32767
        assert -10000 <= manual <= 10000
        if slot:
            assert len(xs) >= 2 and len(ys) >= 2
            assert all(-32768 <= p <= 32767 for p in (*xs, *ys))
            assert all(a < b for axis in (xs, ys) for a,b in zip(axis,axis[1:]))
            assert len(depths)==len(xs)*len(ys) and min(depths)==0 and max(depths)<=65535
        else:
            assert not xs and not ys and not depths and reference==0
        self.slot=slot;self.xs=tuple(xs);self.ys=tuple(ys);self.depths=tuple(depths)
        self.reference=reference;self.manual=manual;self.sense=sense;self.delta=delta
        self.address=FIRST+slot*SECTOR
        self.payload=b''.join(struct.pack('<H', v & 65535) for v in (*xs,*ys,*depths))
        assert len(self.payload)<=SECTOR-PAGE
        self.payload_crc=zlib.crc32(self.payload)^0xffffffff
        # Directed cases only, deliberately away from saturation/zero-snap.
        assert (manual==0 and delta==5) or manual>abs(delta)
        taken=min(sense,-delta) if delta<0 else 0
        self.next_manual=manual+delta+taken
        self.next_sense=sense-taken
        assert -10000 <= self.next_manual <= 10000

    def header(self, after=False):
        manual=self.next_manual if after else self.manual
        data=struct.pack('<HBBBBii',10,self.slot,len(self.xs),len(self.ys),0,self.reference,manual)
        return data+struct.pack('<I',zlib.crc32(self.payload+data))

    def image(self, after=False):
        image=bytearray((i*13+19)&255 for i in range(32768))
        image[self.address:self.address+18]=self.header(after)
        start=self.address+PAGE
        image[start:start+len(self.payload)]=self.payload
        selector=struct.pack('<HBB',10,self.slot,0)
        image[SELECTOR:SELECTOR+8]=selector+struct.pack('<I',zlib.crc32(selector))
        return bytes(image)

    def mesh_bytes(self,board,scales):
        nx,ny=DIMS[board]
        assert len(self.xs)<nx and len(self.ys)<ny
        grid=bytearray(2*nx*ny)
        def put(x,y,v):struct.pack_into('<H',grid,2*(x*ny+y),v&65535)
        put(0,0,10)
        for axis,scale in zip((self.xs,self.ys),scales[:2]):
            assert 1<=scale<65536
            steps=[int(f32(f32(p)*f32(scale))) for p in axis]
            assert all(-2**31<=v<2**31 for v in steps)
            assert all(a<b for a,b in zip(steps,steps[1:]))
        for i,v in enumerate(self.xs,1):put(i,0,v)
        for j,v in enumerate(self.ys,1):put(0,j,v)
        for k,v in enumerate(self.depths):put(k//len(self.ys)+1,k%len(self.ys)+1,v)
        ref=fine_steps(self.reference,scales[2]);relief=max(self.depths,default=0)
        assert -32768 <= ref-relief <= ref < 32767
        return bytes(grid)+struct.pack('<BBhHIB',len(self.xs),len(self.ys),ref,relief,self.payload_crc,self.slot)

    def offset_bytes(self,scale,after=False):
        manual,sense=(self.next_manual,self.next_sense) if after else (self.manual,self.sense)
        steps=fine_steps(self.reference+128*(manual+sense),scale)
        return struct.pack('<iihi',self.reference,manual,sense,steps)


def off_seed():
    return ProfileSeed(slot=0)


def measured_seed(delta):
    # The minus starts from the independent expected state after the plus.
    # These are fresh warm cases; not a claim of a continuous button pair.
    return ProfileSeed(slot=2,xs=(-4,17,33),ys=(3,21),depths=(0,19,37,5,21,33),
        reference=16000,manual=10 if delta>0 else 15,sense=15,delta=delta)
