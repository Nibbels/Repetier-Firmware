"""Cross-check IRQ stack and compare instruction shapes on the two pinned images.

For the comparison, follow both sides of branches, calls and skips. Count
changed LDI/SUBI operands separately without assuming their values have
the same semantics. A matching shape does not imply the same path or
timing. PWM is expected to differ. Stack checks include PWM and aliases.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

D = Path(__file__).parent.resolve()
PAIR = runpy.run_path(str(D/'task0032-single.py'))


def ram(elf, symbols):
    owners = {}
    for symbol, address, length, info, section in symbols(elf):
        if not (info & 15 == 1 and length and 0x800200 <= address < 0x802200):
            continue
        assert section and section[3] <= address < address+length <= section[3]+section[5]
        for offset in range(length):
            key = address - 0x800000 + offset
            assert key not in owners
            owners[key] = (re.sub(r'\.lto_priv\.\d+$', '', symbol), length, offset)
    return owners


def shape(pair, vector, left, right, owners, other):
    word, walk = pair['word'], pair['walk']
    fwd, rev = {}, {}
    absolute = immediate = direct = 0
    todo = [(4*vector, 4*vector)]
    while todo:
        a, b = todo.pop()
        if a in fwd or b in rev:
            assert fwd.get(a)==b and rev.get(b)==a
            continue
        fwd[a], rev[b] = b, a
        x, ex = walk(left, a)
        y, ey = walk(right, b)
        if isinstance(x, int):
            assert x == y  # CALL/JMP, check actual destinations recursively
            direct += ex[0] != ey[0]
        elif x != y:
            assert isinstance(y, bytes) and len(x)==len(y)
            u, v = word(left,a), word(right,b)
            if len(x)==4:
                assert u==v and u & 0xfe0f in (0x9000, 0x9200)
                assert owners[word(left,a+2)] == other[word(right,b+2)]
                absolute += 1
            else:
                assert u & 0xf000 in (0x5000,0xe000) and u & 0xf0f0 == v & 0xf0f0, (a,b,u,v)
                immediate += 1
        todo.extend(zip(ex,ey,strict=True))
    for image,sites in ((left,fwd),(right,rev)):
        assert all(pc+2 not in sites for pc in sites if pair['width'](word(image,pc))==4)
    return len(fwd), direct, absolute, immediate


def check(archive, harness):
    pin = '0e71ea8a15103c89ce9c47b9260db9541e0947a2'
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=harness,text=True).strip()==pin
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=harness)
    stack = runpy.run_path(str(harness/'tools/task0032-irq-stack.py'))
    pair = stack['pair']
    symbols = runpy.run_path(str(harness/'tools/task0032-p0-cut.py'))['elf_symbols']
    with patch.dict(pair['read'].__globals__, BOARDS=PAIR['BOARDS']):
        images = pair['read'](archive, (PAIR['BASE'],PAIR['digest'](archive)))
    objects = {}
    with ZipFile(archive) as z:
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards']
        for board, image in images.items():
            path = board+'/build/Repetier.ino.'
            assert sha256(z.read(path+'hex')).hexdigest()==PAIR['EXPECTED'][board]
            elf = z.read(path+'elf')
            assert sha256(elf).hexdigest()==q[board]['17']['conditionalOwnCpuBudget']['elfSha256']
            objects[board] = ram(elf,symbols)
            states = controls = 0
            peaks = {}
            for v in pair['active'](board):
                peak, count, sites = stack['peak'](image,v)
                assert peak == q[board][str(min(v,32))]['stackBytesIncludingPc']
                states += count
                controls += stack['test'](image,v,sites)
                peaks[v] = peak
            assert peaks.pop(17)+max(peaks.values())==144 and controls==48
            print('IRQ_STACK', board, states, 'states', controls, 'mutations rejected')
    single, control = PAIR['BOARDS']
    expected = {17:(7515,193,1201,22), 21:(225,1,50,1), 23:(46,1,0,0),
                25:(48,1,6,1), 26:(49,1,7,1), 32:(51,2,2,1), 33:(51,2,2,1)}
    assert set(expected) | {22} == set(pair['active'](single)) == set(pair['active'](control))
    args = images[single], images[control], objects[single], objects[control]
    for v, wanted in expected.items():
        result = shape(pair,v,*args)
        assert result==wanted, (v,result,wanted)
        print('IRQ_SHAPE',v,*result)
    try:
        shape(pair,22,*args)
    except AssertionError as error:
        # Exact difference at the lease-test branch. Both guard forms
        # and both output sets are checked in task0032-single-cut.py.
        assert error.args == ((0x10bc0,0x12daa,0xf191,0xf409),), error
        print('PWM differs as expected at the lease-test branch')
    else:
        raise AssertionError('missing PWM difference')
    # Detect a changed object, a branch inversion and a register change
    # even though LDS relocation and SUBI immediate changes are allowed.
    for pc, before, after in ((0x28472,0x0624,0x0623), (0x28478,0xf079,0xf479),
                              (0x284b2,0x5def,0x5dff)):
        altered = bytearray(images[control])
        assert pair['word'](altered,pc)==before
        altered[pc:pc+2] = after.to_bytes(2,'little')
        try:
            shape(pair,25,images[single],altered,objects[single],objects[control])
        except AssertionError:
            continue
        raise AssertionError(('accepted RX change',hex(pc)))
    print('IRQ_SHAPE rejected 3 RX mutations')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    check(*(Path(x).resolve() for x in sys.argv[1:]))
