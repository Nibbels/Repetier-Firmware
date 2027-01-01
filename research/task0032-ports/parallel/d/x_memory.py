"""X44 #3002 to another linked X44 image. Compare memory operands by owner.

check(old,new,pc=None,pcs=None) accepts two open ZipFiles. pc(old_pc) is
an optional, independent map for the old byte addresses listed in pcs.
The covered code is vector 17, 21, 23, 25 and 26 plus setHeaterDuty.
This is not a reachability proof for dynamic pointer values or register state.
"""
from bisect import bisect_right
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
import json
import re
import struct
import sys
from zipfile import ZipFile

import solo_irq_preserve as raw

BOARD = 'RF2000-X44'
REFERENCE = '64311861453194c9152fe40a71436efdc292c5ccc57d1eddbdd4902778730b78'
VECTORS = (17,21,23,25,26)
GRANT = 0xe438
ANCHORS = {
    0xe436:('in','r10, 0x3f'), GRANT:('cli',''), 0xe802:('cli',''),
    0xe7a4:('nop',''), 0xe7a6:('nop',''), 0xe7a8:('cli',''), 0xe7ba:('cli',''),
    0x2d216:('cli',''), 0x2d2cc:('sei',''), 0x2d5f8:('sbi','0x11, 0'),
    0x2d454:('lds','r22, 0x006e'), 0x2d458:('sbrs','r22, 1'),
    0x2d4f8:('lds','r22, 0x006e'), 0x2d4fc:('sbrc','r22, 1'),
    0x2edaa:('out','0x15, r24'), 0x2edac:('in','r18, 0x26'),
    0x2ee04:('out','0x27, r24'), 0x2ee08:('out','0x15, r24'),
    0x2ee0a:('ori','r19, 0x02'), 0x2ee0c:('sts','0x006e, r19'),
    0xdb60:('st','z, r1'), 0xdb62:('std','z+1, r1'),
    0xda46:('std','z+1, r25'), 0xda48:('st','z, r24'),
    0x29f80:('lds','r18, 0x00c6'), 0x29fca:('st','z, r18')}
# Only these paired immediates are addresses. Never rebase coincident
# numerical constants such as 512, 1000 or 6002.
LOADS = {0xda40:0xa35,0xdb5c:0x7ec,0x16b2e:0x70f,0x1ec88:0xa35,
         **dict.fromkeys((0xe89c,0xe988,0xe998,0xeb4e,0xeb78,0xeb86,
                          0x28900,0x29502,0x298de,0x29900),0x816)}
OFFSETS = {0xdc48:0x88c,0xdc76:0x7ec,0xe486:0x88c,0xe4b8:0x88c,0xe4cc:0x7ec,
           0xea70:0x81a,0x29f36:0x62a,0x29fc6:0x526,0x2d1a0:0xc63,
           0x30d8a:0xc63,0x3139a:0xc63}
FLASH = {0xd334:0x18b5,0x2ca68:0x2e77,0x2cae4:0x3039}
DIRECT = {'lds','sts','in','out','sbi','cbi','sbic','sbis'}
INDIRECT = {'st','std','ld','ldd','xch','lac','las','lat','lpm','elpm'}


def canonical(name):
    return re.sub(r'(\.(?:lto_priv|isra|constprop|part))\.\d+\b',r'\1',name)


class Owners:
    def __init__(self,lines):
        self.by_name = defaultdict(set)
        # A linker alias may repeat exactly the same range and canonical name.
        self.rows = sorted({(base,n,canonical(k)) for base,n,k in lines if n>0})
        self.starts,self.ends = [],[]
        for start,size,key in self.rows:
            self.by_name[key].add((start,size))
            self.starts.append(start)
            self.ends.append(max(self.ends[-1] if self.ends else 0,start+size))

    def owner(self,address):
        lo = bisect_right(self.ends,address)
        hi = bisect_right(self.starts,address)
        options = [row for row in self.rows[lo:hi] if address<row[0]+row[1]]
        if len(options)!=1:
            raise ValueError(f'no unique owner at {address:#x}: {options}')
        base,size,key = options[0]
        if len(self.by_name[key])!=1:
            raise ValueError(f'non-unique owner {key}')
        return base,size,key

    def translate(self,address,other):
        base,size,key = self.owner(address)
        matches = other.by_name.get(key,set())
        if len(matches)!=1:
            raise ValueError(f'no unique destination for {key}')
        dest,width = next(iter(matches))
        mapped = dest+address-base
        if width!=size or other.owner(mapped)!=(dest,width,key):
            raise ValueError(f'owner changed at {address:#x}: {key} {size} -> {width}')
        return mapped


class Image:
    def __init__(self,z):
        path = BOARD+'/'
        data = z.read(path+'build/Repetier.ino.elf')
        self.digest = sha256(data).hexdigest()
        assert self.digest == json.loads(z.read('summary.json'))['targets'][BOARD]['elf_sha256']
        kind,pos,va,pa,size,used,flags,align = struct.unpack_from('<8I',data,52)
        assert (kind,va,pa,size,flags)==(1,0,0,used,5)
        self.code = data[pos:pos+size]
        sy = z.read(path+'symbols.txt').decode()
        symbols = [(int(a,16),int(n,16),name) for a,n,name in
                   re.findall(r'^([0-9a-f]{8}) ([0-9a-f]{8}) \w (.+)$',sy,re.M)]
        self.flash = Owners((a,n,k) for a,n,k in symbols if a<size)
        self.ram = Owners((a-0x800000,n,k) for a,n,k in symbols if 0x800200<=a<0x802200)
        dis = z.read(path+'disassembly.txt').decode()
        self.ins = {}
        for match in re.finditer(r'^[ \t]*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)[ \t]*\t([.a-z][a-z0-9.]*)[ \t]*(.*)$',dis,re.M):
            pc = int(match[1],16)
            data = bytes.fromhex(match[2])
            if not 0x5094<=pc<size:
                continue
            assert pc not in self.ins and data == self.code[pc:pc+len(data)],hex(pc)
            self.ins[pc] = (match[3],match[4].split(';')[0].strip().lower())

    def opcode(self,pc):
        return raw.word(self.code,pc)


def immediate(low,high,load):
    """Decode consecutive LDI/LDI or SUBI/SBCI addressing one register pair."""
    expected = (0xe,0xe) if load else (5,4)
    if (low>>12,high>>12)!=expected or (low>>4&15)+1!=high>>4&15:
        raise ValueError('bad immediate pair')
    def byte(op):
        return (op&15) | (op>>4&240)
    value = byte(low)+256*byte(high)
    return value if load else (-value)&65535


def address(op,arg):
    operand = int(arg.split(',')[int(op in ('lds','in'))],0)
    return operand if op in ('lds','sts') else operand+32


def check(old,new,pc=None,pcs=None):
    if not __debug__:
        raise ValueError('enable assertions')
    a,b = Image(old),Image(new)
    assert a.digest == REFERENCE
    selected = set() if pcs is None else set(pcs)
    vector = {v:raw.audit(a.code,v)[1] for v in VECTORS}
    assert [len(vector[v]) for v in VECTORS]==[7485,224,45,47,48]
    covered = set().union(*vector.values())
    start,n,key = a.flash.owner(GRANT)
    assert key.startswith('HAL::setHeaterDuty(')
    covered.update(p for p in a.ins if start<=p<start+n)
    assert selected <= covered,sorted(selected-covered)[:8]
    assert set(ANCHORS) <= covered and len(covered)==8032
    for p,item in ANCHORS.items():
        assert a.ins[p]==item,(hex(p),a.ins[p])

    @cache
    def move(p):
        dest = a.flash.translate(p,b.flash)
        if pc is not None and p in selected:
            assert pc(p)==dest,(hex(p),hex(dest))
        return dest

    for v in VECTORS:
        assert a.opcode(4*v)&0xfe0e == b.opcode(4*v)&0xfe0e == 0x940c
        assert move(raw.direct(a.code,4*v))==raw.direct(b.code,4*v)
    counts = Counter()
    targets,ram,backing = {},{},{}
    def locate(p,addr):
        base,size,key = a.ram.owner(addr)
        dest = a.ram.translate(addr,b.ram)
        ram[base] = dest-(addr-base)
        assert 0x200<=ram[base]<ram[base]+size<=0x2200
        targets[p] = (key,addr-base)
        return dest

    for p,oldaddr in (LOADS|OFFSETS|FLASH).items():
        assert {p,p+2}<=covered
        q = move(p)
        assert move(p+2)==q+2
        for img,k in ((a,p),(b,q)):
            addr = immediate(img.opcode(k),img.opcode(k+2),p in LOADS)
            if img is a:
                assert addr==oldaddr,hex(p)
            elif p in FLASH:
                assert addr==move(oldaddr)
                base,width,key = a.flash.owner(oldaddr)
                assert base==oldaddr and a.code[base:base+width]==b.code[addr:addr+width]
                targets[p] = (key,0)
            else:
                assert addr==locate(p,oldaddr),(hex(p),hex(q),hex(addr))
        for k in (p,p+2):
            assert a.opcode(k)&0xf0f0 == b.opcode(move(k))&0xf0f0
            backing[k] = p

    for p in sorted(covered):
        q = move(p)
        op,arg = a.ins[p]
        newop,newarg = b.ins[q]
        assert op==newop,(hex(p),hex(q),op,newop)
        x,y = a.opcode(p),b.opcode(q)
        if op in DIRECT:
            counts[op] += 1
            addr = address(op,arg)
            if addr>=0x200:
                assert op in ('lds','sts') and x==y
                dest = locate(p,addr)
                assert address(op,newarg)==dest and a.opcode(p+2)==addr and b.opcode(q+2)==dest,(hex(p),hex(q),targets[p])
            else:
                targets[p] = ('IO',addr)
                assert (arg,x)==(newarg,y)
                if op in ('lds','sts'):
                    assert a.opcode(p+2)==b.opcode(q+2)==addr
        elif op in ('jmp','call'):
            addr = raw.direct(a.code,p)
            assert raw.direct(b.code,q)==move(addr),(hex(p),hex(q),hex(addr))
            counts[op] += 1
        elif p not in backing:
            assert x==y and arg==newarg,(hex(p),hex(q),a.ins[p],b.ins[q])
            if op in INDIRECT:
                counts[op] += 1
    assert len(set(ram.values()))==len(ram)
    assert {p for p,t in targets.items() if t==('IO',0x6e) and a.ins[p][0]=='sts'} == {
        0xd9de,0xdaf8,0x1ec6e,0x2ee0c}
    assert a.ram.owner(0xa35)==(0xa35,17,'Printer::extrusionOutput')
    assert a.ram.owner(0x7ec)==(0x7ec,4,'_ZN12_GLOBAL__N_113requestedDutyE.lto_priv')
    assert targets[0x2d450]==targets[0x2d4f4]==targets[0xda40]==('Printer::extrusionOutput',0)
    assert targets[0xdb5c]==targets[0xe4cc] and targets[0x2d44c]==('Printer::extrusionOutput',1)
    sites = {p:move(p) for p in ANCHORS.keys()|{0x2d450,0x2d4f4,0x2d2d2,0xdb5c,0xda40}}
    return dict(counts=dict(counts),sites=sites,targets=targets,ram=ram,
                checked=len(covered),reference=a.digest,candidate=b.digest)


if __name__ == '__main__':
    if len(sys.argv)!=3:
        raise SystemExit('python3 -B -m parallel.d.x_memory 3002.zip CANDIDATE.zip')
    with ZipFile(sys.argv[1]) as old, ZipFile(sys.argv[2]) as new:
        row = check(old,new)
    print(json.dumps({**row,'targets':len(row['targets'])},sort_keys=True))
