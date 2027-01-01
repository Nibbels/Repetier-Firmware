"""X44 #3002/#1438. Bridge Timer3 initialization to steady ADC publication."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from parallel.d import b_once, wrap_current as w


def timeline(own,slots,*,carry=262,conversion=14*128):
    if any(type(x) is not int or x<0 for x in (own,slots,carry,conversion)):
        raise ValueError('bad time')
    # OCR0B is static until its first service. Charge a complete
    # counter revolution here, not the later 4096-clock grid.
    first = own+slots*carry+w.WRAP
    warm = b_once.history(conversion=conversion)
    age = first+warm['testToEnd']
    if age>=warm['period']:
        raise ValueError('first warm window too long')
    return dict(own=own,slots=slots,throughClear=own+slots*carry,firstB=first,
                firstWindow=age,margin=warm['period']-age,**warm)


def steady():
    """Additional assumptions and proof inputs are listed in adc_start.md."""
    return {i:w.wrap.limits(price,price,95,ocr=3946,ack=ack)
            for i,price,ack in ((15,992,15063),(16,992,14962),(18,1132,15102))}


def startup(ins):
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    def sequence(pc,stop):
        seen = []
        while pc<stop:
            seen.append((pc,*op(pc)))
            pc += ins[pc][0]
        assert pc==stop
        return seen
    writes = {address:set() for address in (0x6e,0x6f,0x7a)}
    for pc in ins:
        if pc>=0x5094 and ins[pc][1]=='sts':
            adr = int(op(pc)[1].split(',')[0],0)
            if adr in writes:
                writes[adr].add(pc)
    assert writes=={
        0x6e:{0xd9de,0xdaf8,0x1ec6e,0x2ee0c,0x3597a,0x35a42,0x360d6,0x360e8,0x36e1c},
        0x6f:{0xe618,0xe786,0x3598c,0x360f6,0x36112,0x36e18},
        0x7a:{0xe13e,0x35a38,0x35ebe,0x35f00}}
    assert [op(pc) for pc in (0x35984,0x35986,0x3598c,0x35e68,0x36084,0x36086,
                                0x36088,0x360b8,0x360ba)]==[
        ('ldi','r24, 0x40'),('out','0x28, r24'),('sts','0x006f, r1'),
        ('sts','0x04cd, r1'),('in','r24, 0x3f'),('cli',''),
        ('sts','0x0071, r1'),('ldi','r25, 0x0f'),('out','0x18, r25')]
    # First dummy conversion is polled to completion and discarded.
    assert [op(p) for p in (0x35ebc,0x35ebe,0x35ec2,0x35ec6,0x35eca,0x35ece,
                             0x35efa,0x35efe,0x35f00)]==[
        ('ldi','r24, 0xd7'),('sts','0x007a, r24'),('lds','r24, 0x007a'),
        ('sbrc','r24, 6'),('lds','r24, 0x0078'),('lds','r25, 0x0079'),
        ('lds','r24, 0x007a'),('ori','r24, 0x50'),('sts','0x007a, r24')]
    assert op(0x35ec8)==('rjmp','.-8')
    path = sequence(0x360bc,0x360e2)
    assert [(a,b) for _,a,b in path]==[
        ('ldi','r25, 0x04'),('sts','0x0091, r25'),('ldi','r18, 0x01'),
        ('sts','0x088f, r18'),('out','0x3f, r24'),('out','0x24, r1'),
        ('ldi','r24, 0x03'),('out','0x25, r24'),('lds','r24, 0x006e'),
        ('andi','r24, 0xfd'),('sts','0x006e, r24'),('out','0x24, r1'),
        ('in','r18, 0x3f'),('cli',''),('out','0x15, r25')]
    assert [op(p) for p in (0x360e2,0x360e6,0x360e8,0x360ec,0x36112)]==[
        ('lds','r24, 0x006e'),('ori','r24, 0x04'),('sts','0x006e, r24'),
        ('out','0x3f, r18'),('sts','0x006f, r24')]
    own = sum(1+int(a in ('lds','sts')) for _,a,_ in path)
    slots = sum(0x360c8<p<=0x360de for p,_,_ in path)
    assert (own,slots)==(19,9)
    return timeline(own,slots)


def run(source,arduino,native):
    w.current.bind((arduino,native))
    _,(ctx,_,_) = w.source_tools(source)
    with ZipFile(arduino) as z, ZipFile(native) as n:
        arm,aliases,_ = w.images((z,n),ctx['fg'])
        shift = w.carry.ARM-arm
        assert shift==102
        ins = {(pc-shift if pc>=0x2d1f8+shift else pc):value
               for pc,value in aliases.items()}
        assert len(ins)==len(aliases)
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards'][w.BOARD]
        assert max(q[i]['ownCpuBodyCycles']+10 for i in ('21','23','25','26','32'))==262
        assert all(not q[i]['interruptOpenSites'] for i in ('21','23','25','26','32'))
        return dict(sha=w.current.CURRENT,conditional=True,releaseProof=False,
                    startup=startup(ins),steady=steady())


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
