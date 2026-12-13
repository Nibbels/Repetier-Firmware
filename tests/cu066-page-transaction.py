#!/usr/bin/env python3
"""CU-066 stage A: actual private page core vs independent Python/zlib oracle.
No real bus, active backend, AVR timing or physical power-cut claim.
"""
import ctypes as C, hashlib, pathlib, struct, subprocess, tempfile, zlib, os, json
from collections import Counter
ROOT=pathlib.Path(__file__).resolve().parent
FW=ROOT.parent/'Repetier'
print('CRC header SHA256',hashlib.sha256((FW/'EepromZoneIntegrity.h').read_bytes()).hexdigest(),flush=True)
U=2**32-1; MARK=bytes.fromhex('a7586996'); FMT=bytes.fromhex('d603')
A=C.c_uint8; W=C.c_uint32; H=C.c_uint16; AP=C.POINTER(A)
counts=Counter()
def le(n): return struct.pack('<I',n)
def slot(seq):return (seq-1)&255
def payload(seed,key=26):return bytes((seed+7*i)&255 for i in range(25))+bytes([192+key])
def base(seq,p):
    body=FMT+le(seq)+p
    return MARK+body+le(zlib.crc32(struct.pack('<H',slot(seq))+body))
def cell(seq,bc,i,n):return le(n)+le(zlib.crc32(b'\xc6'+le(seq)+bc+bytes([slot(seq),i])+le(n)))
def page(seq,p,c0=0,c1=0):
    a=base(seq,p);return a+(cell(seq,a[36:40],0,c0) if c0>=2 else bytes(8))+(cell(seq,a[36:40],1,c1) if c1>=2 else bytes(8))
def parse(s,p):
    p=bytes(p)
    if p[:4]!=MARK or p[4:6]!=FMT or p[35]&63==0:return None
    seq=struct.unpack('<I',p[6:10])[0]
    if slot(seq)!=s or p[36:40]!=le(zlib.crc32(struct.pack('<H',s)+p[4:36])):return None
    ns=[1]
    for i in range(2):
        q=p[40+8*i:48+8*i];n=struct.unpack('<I',q[:4])[0]
        if n>=2 and q==cell(seq,p[36:40],i,n):ns.append(n)
    return (seq,max(ns))

def check_decode(lib,s,p):
    data=(A*56).from_buffer_copy(p);seq=W();count=W()
    r=lib.decode_page(s,data,C.byref(seq),C.byref(count));got=(seq.value,count.value) if r else None
    assert got==parse(s,p),(s,got,parse(s,p));counts['decode_comparisons']+=1
    return got

def begin(lib,seq,p):
    obj=(A*26).from_buffer_copy(p);assert lib.append(seq,obj)==1
    return obj # preserve borrowed source across operations

def repeat_from_media(lib,s,mem,n):
    # Same read lease as the production Writer: transport owns the buffer
    # until completion, the consumer owns the full verified page thereafter.
    assert lib.state()!=2
    if not lib.read_page(s,56):
        assert lib.repeat_read(n)==0
        return 0
    assert lib.repeat_read(n)==0
    op=req(lib);assert op[:3]==(2,s*64,56)
    assert lib.repeat_read(n)==0 and lib.release_read()==0
    execute(lib,mem,op)
    assert lib.state()==2 and req(lib) is None
    assert lib.read_page(s,56)==0
    seq=W();count=W()
    got=None
    if lib.read_record(C.byref(seq),C.byref(count)):
        got=(seq.value,count.value)
    assert got==parse(s,mem[s*64:s*64+56])
    result=lib.repeat_read(n)
    if result==0:
        assert lib.state()==2 and req(lib) is None
        assert lib.release_read()==1
    else:
        assert result in (1,2) and lib.state()==(0 if result==1 else 1)
        assert lib.release_read()==0
    return result

def req(lib):
    a=H();n=A();p=AP();mode=lib.request(C.byref(a),C.byref(n),C.byref(p))
    if not mode:return None
    assert mode in (1,2) and n.value and a.value+n.value<=0x4000
    assert a.value//64==(a.value+n.value-1)//64
    assert a.value%64+n.value<=56
    # an outstanding unit cannot be issued again, including while deferred
    assert lib.outstanding()==1
    assert lib.request(C.byref(H()),C.byref(A()),C.byref(AP()))==0
    return mode,a.value,n.value,p

def execute(lib,mem,op,damage=None,ok=True):
    mode,addr,n,p=op
    if mode==1:
        data=C.string_at(p,n)
        if damage is None:mem[addr:addr+n]=data
        else:
            for j in damage:mem[addr+j]=data[j]
    else:
        data=bytearray(mem[addr:addr+n])
        if damage is not None:
            j,bit=damage;data[j]^=1<<bit
        C.memmove(p,bytes(data),n)
    assert lib.outstanding()==1 and lib.complete(ok)==1
    assert lib.outstanding()==0 and lib.complete(ok)==0 # duplicate completion with no lease

def full(lib,mem,seq,kind):
    phases=[]
    while True:
        op=req(lib)
        if op is None:break
        assert lib.state()==0
        phases.append((op[0],op[1]%64,op[2]));assert len(phases)<=6 and op[1]//64==slot(seq)
        execute(lib,mem,op)
    assert lib.state()==1
    assert phases==([(1,0,4),(2,0,4),(1,4,52),(2,4,52),(1,0,4),(2,0,56)] if kind=='append' else [(1,kind,8),(2,kind,8)])

def setup(seq,old):
    mem=bytearray([255])*32768;pos=slot(seq)*64;mem[pos:pos+56]=old
    # Preserve reserved bytes in the selected page and every upper region byte.
    mem[pos+56:pos+64]=b'reserved';mem[0x4000:]=bytes([0x5a])*0x4000
    return mem,pos

def cut_masks(n):
    if n<=8:return [tuple(i for i in range(n) if m&(1<<i)) for m in range(1<<n)]
    return [tuple(range(k)) for k in range(n+1)]+[(k,) for k in range(n)]+[tuple(i for i in range(n) if i!=k) for k in range(n)]

def guard(mem,pos,oldmem):
    assert mem[:pos]==oldmem[:pos] and mem[pos+56:]==oldmem[pos+56:]

def replay(lib):
    # Normal appends and counted runs, including uint32 wrap and real 256-slot rollover.
    for first in (1,0xffffff00,0xffffffff):
        mem=bytearray([255])*0x4000+bytearray([0x5a])*0x4000;lib.reset_txn()
        oracle=[]
        for k in range(600):
            seq=(first+k)&U;s=slot(seq);pos=s*64;p=payload(k,k%20+12)
            keep=begin(lib,seq,p);full(lib,mem,seq,'append');assert keep[25]==p[25]
            assert bytes(mem[pos:pos+56])==page(seq,p)
            n=1
            for delta in (1,2,7,65536) if k%4==0 else (1,):
                before=bytes(mem[pos:pos+56]);a=struct.unpack('<I',before[40:44])[0];b=struct.unpack('<I',before[48:52])[0];dest=0 if a<=b else 1
                assert repeat_from_media(lib,s,mem,delta)==1;full(lib,mem,seq,40+8*dest);n=min(U,n+delta)
                expect=bytearray(before);expect[40+8*dest:48+8*dest]=cell(seq,before[36:40],dest,n)
                assert mem[pos:pos+56]==expect
                counts['successful_count_updates']+=1
            assert check_decode(lib,s,mem[pos:pos+56])==(seq,n)
            oracle=(oracle+[(seq,n)])[-256:];counts['successful_appends']+=1
            if k%31==0 or k==599:
                observed=[parse(slot(q),mem[slot(q)*64:slot(q)*64+56]) for q,_ in oracle]
                assert observed==oracle
                valid=[parse(s,mem[s*64:s*64+56]) for s in range(256)];assert sum(x is not None for x in valid)==len(oracle)
                counts['ring_window_checks']+=1
            assert mem[0x4000:]==bytes([0x5a])*0x4000
    # Power cuts at every write phase, ordinary subset tear model.
    for seq in (0,1,255,256,0x80000000,U):
        oldseq=(seq-256)&U;p=payload(71);old=page(oldseq,payload(9),21,24);new=page(seq,p)
        for cutphase,n in ((0,4),(2,52),(4,4)):
            for mask in cut_masks(n):
                lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem);keep=begin(lib,seq,p)
                for i in range(cutphase):execute(lib,mem,req(lib))
                op=req(lib);assert op[0]==1 and op[2]==n
                data=C.string_at(op[3],n)
                for j in mask:mem[op[1]+j]=data[j]
                lib.reset_txn();guard(mem,pos,prior)
                got=check_decode(lib,slot(seq),mem[pos:pos+56])
                assert got in ((oldseq,24),None,(seq,1))
                if got==(oldseq,24):assert mem[pos:pos+56]==old
                if got==(seq,1):assert mem[pos:pos+56]==new
                counts['append_power_cuts']+=1
        # All six transport failures: no next unit after ambiguous completion.
        for phase in range(6):
            lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem);keep=begin(lib,seq,p)
            for i in range(phase):execute(lib,mem,req(lib))
            execute(lib,mem,req(lib),ok=False);assert lib.state()==-1 and req(lib) is None
            assert lib.append(seq,keep)==0;guard(mem,pos,prior);counts['append_io_failures']+=1
        # Every single bit of every readback must be rejected before another unit.
        for phase,n in ((1,4),(3,52),(5,56)):
            for bit in range(n*8):
                lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem);keep=begin(lib,seq,p)
                for i in range(phase):execute(lib,mem,req(lib))
                execute(lib,mem,req(lib),(bit//8,bit%8));assert lib.state()==-1 and req(lib) is None
                guard(mem,pos,prior);counts['append_readback_corruptions']+=1
    # Batch checkpoints, including stale parity, invalid cell and saturation.
    for seq in (0,1,256,0x80000000,U):
        for a,b in ((0,0),(2,0),(0,3),(8,7),(9,9),(65535,65536),(U-1,U-2)):
            old=page(seq,payload(31),a,b);prev=max(1,a,b);dest=0 if a<=b else 1
            for delta in (1,2,7,65536,U):
                target=min(U,prev+delta)
                for mask in cut_masks(8):
                    lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem)
                    assert repeat_from_media(lib,slot(seq),mem,delta)==1
                    op=req(lib);assert (op[0],op[1]%64,op[2])==(1,40+dest*8,8)
                    expect=cell(seq,old[36:40],dest,target);assert C.string_at(op[3],8)==expect
                    for j in mask:mem[op[1]+j]=expect[j]
                    lib.reset_txn();guard(mem,pos,prior)
                    got=check_decode(lib,slot(seq),mem[pos:pos+56]);assert got in ((seq,prev),(seq,target))
                    assert mem[pos:pos+40]==old[:40]
                    assert mem[pos+40+8*(1-dest):pos+48+8*(1-dest)]==old[40+8*(1-dest):48+8*(1-dest)]
                    counts['count_power_cuts']+=1
                for phase in (0,1):
                    lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem)
                    assert repeat_from_media(lib,slot(seq),mem,delta)==1
                    if phase:execute(lib,mem,req(lib))
                    execute(lib,mem,req(lib),ok=False);assert lib.state()==-1 and req(lib) is None
                    guard(mem,pos,prior);counts['count_io_failures']+=1
                for bit in range(64):
                    lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem)
                    assert repeat_from_media(lib,slot(seq),mem,delta)==1;execute(lib,mem,req(lib))
                    execute(lib,mem,req(lib),(bit//8,bit%8));assert lib.state()==-1 and req(lib) is None
                    guard(mem,pos,prior);counts['count_readback_corruptions']+=1
        lib.reset_txn();p=page(seq,payload(17),U,U-1);mem,pos=setup(seq,p)
        prior=bytes(mem);assert repeat_from_media(lib,slot(seq),mem,1)==2 and req(lib) is None
        assert mem==prior # no count write/readback after the mandatory page read
        counts['saturation_no_io']+=1
        lib.reset_txn();wrong=slot(seq)^1;mem[wrong*64:wrong*64+56]=p
        prior=bytes(mem);assert repeat_from_media(lib,wrong,mem,1)==0 and req(lib) is None
        assert mem==prior
        counts['wrong_slot_rejected']+=1
    # Negative controls for prior protocol gaps: invalidation ignored, stale cells not cleared,
    # and count update with identical epoch. Verify the actual proposed readback gate catches
    # ignored writes rather than trusting a successful transport acknowledgement.
    seq=17;p=payload(17);old=page(seq,p,27,26)
    for phase in (0,2,4):
        lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem);keep=begin(lib,seq,p)
        for i in range(phase):execute(lib,mem,req(lib))
        execute(lib,mem,req(lib),damage=());execute(lib,mem,req(lib))
        assert lib.state()==-1 and req(lib) is None;guard(mem,pos,prior);counts['ack_without_program_rejected']+=1
    lib.reset_txn();mem,pos=setup(seq,old);keep=begin(lib,seq,p);full(lib,mem,seq,'append')
    assert check_decode(lib,slot(seq),mem[pos:pos+56])==(seq,1);counts['same_identity_reuse_cleared']+=1
    # Negative witness from the first detached draft: cached base CRC can become
    # inconsistent if the caller violates the immutable source contract before
    # the body is constructed. Do not publish success or a bad committed page.
    for cut in (0,1,2,3,4,5):
        seq=0x100;p=payload(52);old=page(0,payload(9),21,24)
        lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem);keep=begin(lib,seq,p)
        for phase in range(cut):execute(lib,mem,req(lib))
        keep[0]^=1
        for _ in range(7):
            op=req(lib)
            if op is None:break
            execute(lib,mem,op)
        else: raise AssertionError("unbounded transaction")
        got=check_decode(lib,slot(seq),mem[pos:pos+56]);guard(mem,pos,prior)
        assert lib.state()==-1,('mutated source false success',cut,got)
        assert got is None or got==(seq,1),('unexpected visible record',cut,got)
        counts['mutated_source_rejected']+=1
    # Admission and buffer lifetime: a competing start never changes the
    # in-flight unit, and failure stays terminal until mock power loss.
    for phase in range(6):
        seq=0x100;p=payload(52);old=page(0,payload(9),21,24)
        lib.reset_txn();mem,pos=setup(seq,old);prior=bytes(mem)
        keep=begin(lib,seq,p)
        other=(A*26).from_buffer_copy(payload(10))
        for _ in range(phase):execute(lib,mem,req(lib))
        op=req(lib);saved=C.string_at(op[3],op[2])
        assert lib.append(seq+1,other)==0
        assert repeat_from_media(lib,slot(0),mem,3)==0
        assert lib.append(seq,None)==0
        assert C.string_at(op[3],op[2])==saved
        assert lib.state()==0 and lib.outstanding()==1
        execute(lib,mem,op,ok=False)
        assert lib.state()==-1 and req(lib) is None
        assert lib.append(seq,keep)==0 and repeat_from_media(lib,slot(0),mem,1)==0
        guard(mem,pos,prior);counts['lease_admission_checks']+=1
    # Decode rejects every single bit of the immutable 40-byte base;
    # a torn/corrupt counter falls back to the other valid count, not a
    # new base. The oracle independently computes expected validity.
    for seq in (0,1,255,256,U):
        valid=page(seq,payload(37),21,24)
        for bit in range(56*8):
            x=bytearray(valid);x[bit//8]^=1<<(bit%8)
            got=check_decode(lib,slot(seq),x)
            assert got==(None if bit<40*8 else (seq,24 if bit<48*8 else 21))
            counts['decode_single_bit_checks']+=1
        lib.reset_txn();mem,pos=setup(seq,valid);prior=bytes(mem)
        assert repeat_from_media(lib,slot(seq),mem,0)==2 and req(lib) is None
        assert mem==prior # no count write/readback after the mandatory page read
        counts['zero_increment_no_io']+=1
        invalid=bytearray(valid);invalid[5]^=1
        lib.reset_txn();mem,pos=setup(seq,invalid);prior=bytes(mem)
        assert repeat_from_media(lib,slot(seq),mem,1)==0 and req(lib) is None
        assert mem==prior
        counts['foreign_version_rejected']+=1
    # A base-only read is not a full repeat lease; a failed full read never
    # becomes readable and cannot be reused until simulated power loss.
    seq=17;s=slot(seq);mem,pos=setup(seq,page(seq,payload(11),5,7));prior=bytes(mem)
    other=(A*26).from_buffer_copy(payload(10))
    for length,ok in ((40,True),(56,False)):
        lib.reset_txn()
        assert lib.repeat_read(1)==0 and lib.read_page(s,55)==0
        assert lib.read_page(s,length)==1
        op=req(lib);assert op[:3]==(2,s*64,length)
        assert lib.repeat_read(1)==0 and lib.release_read()==0
        assert lib.append(seq+1,other)==0 and lib.read_page(s,56)==0
        execute(lib,mem,op,ok=ok)
        assert lib.state()==(2 if ok else -1) and req(lib) is None
        assert lib.read_record(C.byref(W()),C.byref(W()))==0
        assert lib.repeat_read(1)==0 and lib.append(seq+1,other)==0
        assert lib.read_page(s,56)==0
        assert lib.release_read()==int(ok)
        assert lib.release_read()==0
        assert mem==prior
        counts['read_lease_rejection_checks']+=1
    print(json.dumps(dict(sorted(counts.items())),indent=2))
    print('PASS: CU-066 private append/count transaction against independent zlib oracle')

with tempfile.TemporaryDirectory() as t:
    so=pathlib.Path(t)/'candidate.so'
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-shared','-fPIC','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(FW),str(ROOT/'cu066-page-transaction.cpp'),'-o',str(so)],check=True)
    lib=C.CDLL(str(so));lib.reset_txn.restype=None;lib.append.argtypes=[W,AP];lib.read_page.argtypes=[A,A];lib.read_record.argtypes=[C.POINTER(W),C.POINTER(W)];lib.repeat_read.argtypes=[W];lib.release_read.restype=C.c_int;lib.request.argtypes=[C.POINTER(H),C.POINTER(A),C.POINTER(AP)];lib.complete.argtypes=[C.c_int];lib.complete.restype=C.c_int;lib.outstanding.restype=C.c_int;lib.decode_page.argtypes=[A,AP,C.POINTER(W),C.POINTER(W)]
    replay(lib)
