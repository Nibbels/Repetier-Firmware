"""RF2000 accessory startup and deliberate reset on the matched pair.

Use the actual output owners and linked terminal reset instructions. No
claim about physical pin levels during an MCU reset or pump connectivity.
"""
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PAIR = runpy.run_path(str(ROOT/'tools/task0032-single.py'))


def host():
    tests = ROOT/'tests'
    for test in ('case-fan.py', 'x45-measured-control.py', 'hotend-coolers.py',
                 'task0034-terminal-stop.py'):
        subprocess.run([sys.executable, '-B', str(tests/test)], check=True)
    source = tests/'task0014-accessory-output.py'
    # Add a fifth fixture only to this replay. X44 has a saved ON value
    # in the second pass. Its first write must obey actual pin ownership.
    template = source.read_text()
    marker = '        ("RF2000-X44", ['
    assert template.count(marker) == 1
    template = template.replace(marker,
        '        ("RF2000-Single", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1"]),\n'+marker)
    for value in (0, 1):
        text = template
        for line in ('stage(Output::Fet2, 0);', 'expected.emplace_back(X44_PIN,0);'):
            assert line in text
            # Only the startup edge changes. Leave reset expectation LOW.
            text = text.replace(line, line.replace('0);', str(value)+');'), 1)
        print('Staged X44', value, flush=True)
        exec(compile(text, str(source), 'exec'), dict(__name__='__main__', __file__=str(source)))


def reset(out, board):
    path = out/board
    assert PAIR['digest'](path/'build/Repetier.ino.hex') == PAIR['EXPECTED'][board]
    dis = (path/'disassembly.txt').read_text()
    start, = re.finditer(r'^\w+ <[^>]*cutMachineOutputsForReset\(\)[^>]*>:$', dis, re.M)
    end = re.search(r'^\w+ <', dis[start.end():], re.M)
    block = dis[start.end():start.end()+end.start()]
    ins = re.findall(r'^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*([a-z]+)\s*([^;\n]*)', block, re.M)
    assert ins and ins[-1][1] == 'ret'
    assert all(op in {'sts','cbi','sbi','ldi','ld','andi','st','ret'} for _,op,_ in ins)
    edges = {}
    for raw, op, args in ins:
        if op in ('sbi','cbi'):
            addr, bit = [int(x,0) for x in args.split(',')]
            opcode = (0x9a00 if op=='sbi' else 0x9800) | (addr<<3) | bit
            assert int.from_bytes(bytes.fromhex(raw),'little') == opcode
            if (addr,bit) in ((8,4),(8,5),(17,4)):
                assert (addr,bit) not in edges
                edges[addr,bit] = op
    assert edges == {(8,4):'cbi', (8,5):'sbi' if board==PAIR['CONTROL'] else 'cbi', (17,4):'cbi'}
    print('Deliberate reset', board, 'X42 X44 X45', *(edges[key] for key in [(8,4),(8,5),(17,4)]))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    for name in PAIR['BOARDS']:
        reset(Path(sys.argv[1]), name)
    host()
