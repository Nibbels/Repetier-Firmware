"""Linked X44 guard interference, in ATmega2560 clocks from IRQ acceptance.

Includes hardware entry (5), vector JMP (3) and RETI (5). No pre-acceptance
delay or resumed instruction. Structural maxima, no branch correlations.
"""
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys


# Application HEX -> linked .text. ELF debug paths can vary across builds.
IMAGES = {
    '8733256947e487cdbd4aedceefbb9eefbc7102fc33395e25dcdf3b135d0c2ec8':
        '41b2684b7f6073c1e73ac3304b0c75286aae2405c6c46494106c92b03e0c32c7',
    '8b4f602acb4f08ceb9c70d2aa5d57b74025bca52ce638105ecda4e88610f6446':
        '2a8e47d83746502a7717227ef20ba231caa021075e59bd28481db82b5fcba687',
}


def advance(dis, helper):
    """Longest suffix of vector 21 after collapsing the single pulse delay."""
    ins = helper['insns'](dis)
    target = helper['target']
    assert ins[84][:2] == (4, 'jmp') and '<__vector_21>' in ins[84][2]
    root = target(ins[84][2], 88)
    delay = root + 0x17e
    assert ins[delay][:2] == (2, 'ldi') and ins[delay][2].split(';')[0].strip() == 'r18, 0x08'
    assert ins[delay+2] == (2, 'dec', 'r18')
    assert ins[delay+4][:2] == (2, 'brne') and target(ins[delay+4][2], delay+6) == delay+2
    one = set('add and andi cp cpc cpi eor in inc ldi movw nop or out sbc sub subi'.split())
    two = set('adiw cbi lds pop push sbi sbiw st std sts'.split())
    seen = set()

    @lru_cache(None)
    def longest(pc):
        # A cached suffix never re-enters here. Reject any other cycle,
        # including a jump into the middle of the counted delay.
        assert pc not in seen and pc not in (delay+2, delay+4), hex(pc)
        seen.add(pc)
        n, op, arg = ins[pc]
        nxt = pc+n
        if pc == delay:
            return 1 + 8 + 7*2 + 1 + longest(delay+6)
        if op == 'reti':
            return 5
        if op == 'rjmp':
            return 2 + longest(target(arg, nxt))
        if op in ('brcc', 'brcs', 'breq', 'brge', 'brlt', 'brne'):
            return max(1 + longest(nxt), 2 + longest(target(arg, nxt)))
        if op in ('cpse', 'sbrc', 'sbrs'):
            width = ins[nxt][0]
            assert width in (2, 4)
            return max(1 + longest(nxt), 1 + width//2 + longest(nxt+width))
        assert op in one or op in two, (hex(pc), op)
        return (1 if op in one else 2) + longest(nxt)

    cycles = 5 + 3 + longest(root)
    assert delay in seen and len(seen) == 222
    return cycles


def verify(checkout, folder):
    if not __debug__:
        raise RuntimeError('Assertions required')
    tools = Path(checkout).resolve()/'tools'
    folder = Path(folder).resolve()
    startup = tools/'task0034/startup-stack.py'
    walker = tools/'task0033/isr-candidates.py'
    assert sha256(startup.read_bytes()).hexdigest() == '0b760a1fcb483e0ac7f9da560f5cefd10363336a1f34b81be3f76915d5ed6090'
    assert sha256(walker.read_bytes()).hexdigest() == 'aff69f404d7b69595f0be4bf3b9ed96fa15e1368c013c923cd4b7b399568690f'
    helper = runpy.run_path(str(walker))
    board = folder/'RF2000-X44'
    assert json.loads((board/'verification.json').read_text())['status'] == 'verified'
    stats = json.loads((folder/'stats.json').read_text())
    elf = board/'build/Repetier.ino.elf'
    data = elf.read_bytes()
    assert sha256(data).hexdigest() == stats['elf_sha256']
    image = sha256(elf.with_suffix('.hex').read_bytes()).hexdigest()
    assert image == stats['image_sha256']['Repetier.ino.hex']
    code = runpy.run_path(str(startup))['elf_text'](data)
    assert sha256(code).hexdigest() == IMAGES[image] and len(code) == stats['sections']['.text']
    dis = subprocess.check_output([os.getenv('OBJDUMP') or 'avr-objdump', '-d', '-C', '-z', elf], text=True)
    overflow, rx, tx = (helper['path_set'](dis, v) for v in (23, 25, 26))
    assert (len(overflow), len(rx), len(tx)) == (2, 4, 4)
    assert all(p['status_reads'] == [31] and p['read_complete'] == [33] for p in rx)
    result = dict(A=advance(dis, helper), read=rx[0]['read_complete'][0])
    for key, paths in zip('ORT', (overflow, rx, tx)):
        result[key] = max(p['cycles'] for p in paths)
    assert result == dict(A=248, O=85, R=82, T=84, read=33)
    return result


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Supply checker checkout 1b16d032 and a first/four build directory')
    print(json.dumps(verify(*sys.argv[1:]), sort_keys=True))
