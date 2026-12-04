"""Common IEEE binary32 and ordinary-motion framing for a private Task0032 input."""
from hashlib import sha256
import struct

JOB_SHA='6b78cdcd48d4af3a3ea9d71225803a91c906d0b6210e2a3584748e5af95fa326'
SOURCE_SHA='e8d5f4d65f8536201630191dd2701c8bb6e4417d'
ELF_SHA='8df15b9ae1cde1161d5fd3b3337431da3dcc240665d13459708da71d6ba9cc9f'

def f32(value):
    return struct.unpack('<f',struct.pack('<f',value))[0]

def host(field):
    return f32(float(field))

def read_job(path):
    raw=path.read_bytes()
    assert sha256(raw).hexdigest()==JOB_SHA
    return raw

def records(raw):
    for lino,line in enumerate(raw.splitlines(),1):
        words=line.partition(b';')[0].split()
        if not words:continue
        fields={w[:1]:w[1:] for w in words[1:]}
        assert len(fields)==len(words)-1
        yield lino,words[0],fields

def sample_e(current,target,remainder):
    requested=f32(f32(target-current)*280.)
    steps=int(abs(requested)+.5)*(1 if requested>=0 else -1)
    rem=f32(f32(requested-f32(steps))+remainder)
    if rem>=.5:steps+=1;rem=f32(rem-1.)
    elif rem<-.5:steps-=1;rem=f32(rem+1.)
    assert -.5<=rem<.5
    return steps,rem

def pack_g1(fields,n):
    bits={b'X':8,b'Y':16,b'E':64,b'F':256}
    assert set(fields)<=bits.keys() and 0<=n<65536
    head=0x1085+sum(bits[k] for k in fields)
    body=struct.pack('<HHHH',head,0,n,1)+b''.join(struct.pack('<f',host(fields[k])) for k in (b'X',b'Y',b'E',b'F') if k in fields)
    a=b=0
    for byte in body:
        a=(a+byte)%255;b=(b+a)%255
    return body+bytes((a,b))
