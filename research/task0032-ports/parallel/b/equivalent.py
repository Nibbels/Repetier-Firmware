"""Rebind the X44 checks when all instruction and interpreter inputs match."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

from . import planned, revised
from .images import verified

SOURCE='137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3'
ZIP={3003:'3dac854bfd8642159b767793d1b2a0063f144e2d002dfe22d7842721815db69a',1439:'28df25934b4a5a5eb49fd27f35fb826e6ca476f13048c106884ff6849bc6439a'}
BODY={3003:'0c7b8a8d002f2377a2cbbfb1669f4fffba42c09f8defe71c49e66fc7da85fcf8',
      1439:'3b350f874de2204ff1c8be2450a781a3459519055947a2cee3d4826f07700011'}
SYMBOLS='5be563f058a175868aab5a508c6f4fd34b36d8eadb37cdf4d11a0bc15fce8bbc'


def load(path,number):
    if not __debug__:
        raise RuntimeError('Assertions required')
    pins=(ZIP[number],*revised.PINS[number-2][1:])
    img=verified(path,pins,SOURCE,0x31364,0x2ee4a)
    with ZipFile(path) as z:
        prefix='RF2000-X44/'
        assert sha256(z.read(prefix+'symbols.txt')).hexdigest()==SYMBOLS
        blank,heading,body=z.read(prefix+'disassembly.txt').split(b'\n',2)
        assert not blank and heading.endswith(b'/RF2000-X44/build/Repetier.ino.elf:     file format elf32-avr')
        assert sha256(body).hexdigest()==BODY[number]
    return img


def check(source,arduino,native,group=None):
    planned.fixtures(source)
    names=('irq-mask-cfg','timer1_exclusion','avr_constant','system_register_sites','pwm_event_cost')
    stamp=b''.join(sha256((Path(source)/'tools/task0034'/(s+'.py')).read_bytes()).digest()
                   for s in names)
    assert sha256(stamp).hexdigest()=='6b1bc44db2a325c285866c459998265fb72236a9e162e0af550b9cea68b08add'
    paths=[(3003,arduino),(1439,native)]
    if group=='credit':
        from . import x_credit
        for number,path in paths:
            x_credit.check(source,path,number,loader=load)
        return
    if group in ('mixed','dense'):
        from . import revised_mix
        runs=[revised_mix.suite(source,p,n,group=='dense',loader=load) for n,p in paths]
        assert runs[0]==runs[1]
        return

    from . import (deposition, final_arm, held, lines, pressure_limit, revised_capacity,
                   revised_check, revised_period, revised_span, span_end, onlyxy)
    probes={'service':revised_check.test, 'arm':final_arm.check, 'capacity':revised_capacity.check,
            'layers':revised_period.check, 'span':revised_span.check, 'held':held.check,
            'lines':lines.check, 'deposit':deposition.check, 'pressure':pressure_limit.check,
            'end':span_end.check, 'hop':lambda img,src: onlyxy.check(img,src,'before')}
    if group=='pressure':
        print(pressure_limit.limits())
    if group=='lines':
        lines.proof()
    for number,path in paths:
        img=load(path,number)
        print(number,img.board,len(img.code),len(img.symbols),flush=True)
        if group is not None:
            result=probes[group](img,source)
            print(number,group,result,flush=True)
            if number==3003:
                first=result
            else:
                assert first==result


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit('Use -m parallel.b.equivalent SOURCE 3003.zip 1439.zip [group]')
    check(*sys.argv[1:])
