"""Bind local X44 proofs to the check-only revision 137bd167."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from parallel.d import current, first_e

SHA = '137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3'
PINS = ('3dac854bfd8642159b767793d1b2a0063f144e2d002dfe22d7842721815db69a',
        '28df25934b4a5a5eb49fd27f35fb826e6ca476f13048c106884ff6849bc6439a')
SIMULATION = ('931c588af4fd193449f8e204f3aaab3dc307adca48ce47de2ff975984874844d',
              'ae9fbc0717ec257f38e1b7ee5df2d001007799ffa4e2b5ca9294a6805f165ca6')
BOARD = first_e.BOARD
PREFIX = BOARD+'/'


def listing(data):
    lines = data.splitlines(keepends=True)
    assert lines[0]==b'\n' and re.fullmatch(
        rb'/tmp/rfx(?:000-p0|-native)-[\w-]+/RF2000-X44/build/Repetier\.ino\.elf: +file format elf32-avr\n',
        lines[1])
    return lines[2:]


def evidence(z,sha):
    def read(name):
        return json.loads(z.read(name+'.json'))
    cpu,service,audit = [read(n) for n in ('task0032/irq-cpu','task0032/advance-service','a73-linked')]
    assert cpu['testedMerge']==service['testedMerge']==audit['merge']==sha
    assert cpu['sha256']==service['sha256']==audit['archiveSha256']
    row = audit['boards'][BOARD]
    for name in ('disassembly.txt','build/Repetier.ino.elf'):
        assert row['hashes'][name]==sha256(z.read(PREFIX+name)).hexdigest()
    gate = audit['p0SoftwareGate']['boardChecks'][BOARD]
    return (cpu['boards'][BOARD],service['boards'][BOARD],row['foregroundMask'],
            row['conditionalLeaseResponse'],row['progressGrantDiagnostic'],gate)


def pair(old,new,arduino):
    with ZipFile(old) as a, ZipFile(new) as b:
        for z,sha in ((a,current.CURRENT),(b,SHA)):
            info = json.loads(z.read('summary.json'))
            assert info['sha']==sha and not info['failures']
            assert len(z.namelist())==len(set(z.namelist()))
            assert json.loads(z.read(PREFIX+'verification.json'))['status']=='verified'
            elf = sha256(z.read(PREFIX+'build/Repetier.ino.elf')).hexdigest()
            assert elf==info['targets'][BOARD]['elf_sha256']
        for name in ('build/Repetier.ino.elf','build/Repetier.ino.hex','symbols.txt','recovery-text.bin'):
            assert a.read(PREFIX+name)==b.read(PREFIX+name)
        assert listing(a.read(PREFIX+'disassembly.txt'))==listing(b.read(PREFIX+'disassembly.txt'))
        if arduino:
            def files(z):
                return {n for n in z.namelist() if n.startswith(PREFIX+'build/sketch/')
                        and n.endswith(('.cpp','.ino','.h'))}
            assert files(a)==files(b) and len(files(a))==200
            assert all(a.read(n)==b.read(n) for n in files(a))
            assert evidence(a,current.CURRENT)==evidence(b,SHA)
        return elf


def check(old,oldnative,new,newnative,costs,clock):
    current.bind((old,oldnative))
    for f,pin in zip((new,newnative,costs,clock),PINS+SIMULATION,strict=True):
        if sha256(Path(f).read_bytes()).hexdigest()!=pin:
            raise ValueError(f'Archive does not match {pin}')
    for f in (costs,clock):
        with ZipFile(f) as z:
            assert z.read('checkout-sha.txt').decode().strip()==SHA and z.testzip() is None
    return dict(sha=SHA,previous=current.CURRENT,arduino=pair(old,new,True),
                native=pair(oldnative,newnative,False),runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
