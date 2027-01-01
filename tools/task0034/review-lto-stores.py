#!/usr/bin/env python3
"""Offline review aid for trusted canonical archives and Arduino AVR GCC 7.3.0.

Arguments: ZIP, its independently verified SHA-256, toolchain bin directory.
Relinks the archived objects including core.a and uses the archived linker
script. Never feed untrusted build inputs to this tool. Not invoked by A73.
"""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile


# Reviewed destination expressions for every volatile data-object write.
VOLATILE = {
    'RF1000': '284fbcaca423d1eeac9e371de2a3d2de591543bab8b5dcc6d6384c2a25e24536',
    'RF2000': 'f66ea2b696451403ca513f4960f118356bfaa3ef455195c194a810d3f838d71a',
    'RF2000v2': 'cc68940feb1b7f997c6059f967723d245dd1245142a36e15c2b4a22dfc6e4701',
    'RF2000-X44': '715420243d8ff4ce169862f2b7ba262ee19a759e5e5a6bf517a9710c85377279',
}


def assemble():
    # Interpose on the actual LTO assembler invocation. A separate second
    # link of .s files can change archive selection and section order.
    src = Path(sys.argv[-1])
    index = re.search(r'ltrans(\d+)\.s$', src.name)[1]
    out, block, marks, inline = [], [], {}, False
    for line in src.read_text().splitlines():
        if '/* #APP */' in line:
            inline = True
        if '/* #NOAPP */' in line:
            inline = False
        if re.match(r'^ ; \(\w+', line):
            block = []
        if line.startswith(' ; '):
            block.append(line[3:])
        store = re.fullmatch(r'\s*(std?)\s+([^;]+)(.*)', line)
        if store:
            key = f'a73_st_{index}_{len(marks)}'
            out.append(key+':')
            marks[key] = (*store.groups(), ' '.join(block), inline)
        out.append(line)
    marked = src.with_suffix('.marked.s')
    marked.write_text('\n'.join(out)+'\n')
    marked.with_suffix('.json').write_text(json.dumps(marks))
    assembler = os.environ['A73_AS']
    os.execv(assembler, [assembler, *sys.argv[1:-1], str(marked)])


def replay(z, board, tools, root):
    def run(program, *args):
        return subprocess.check_output([tools/('avr-'+program), *args], cwd=root,
            env=dict(os.environ, A73_AS=str(tools/'avr-as')), text=True)

    sketch = board+'/build/sketch/'
    names = [name for name in z.namelist() if name.startswith(sketch) and name.endswith('.cpp.o')]
    line, = [line for line in z.read(board+'/compile.txt').decode().splitlines()
             if 'Repetier.ino.elf' in line and '-Wl,' in line]
    objects = [Path(arg).name for arg in line.split() if arg.endswith('.o')]
    assert sorted(sketch+name for name in objects) == sorted(names) and len(set(objects)) == len(names)
    for name in objects:
        assert re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*\.cpp\.o', name)
        (root/name).write_bytes(z.read(sketch+name))
    (root/'core.a').write_bytes(z.read(board+'/build/core/core.a'))
    (root/'recovery.x').write_bytes(z.read(board+'/avr6-recovery.x'))
    (root/'input.elf').write_bytes(z.read(board+'/build/Repetier.ino.elf'))
    wrapper = root/'wrapper'
    wrapper.mkdir()
    assembler = wrapper/'as'
    assembler.write_bytes(Path(__file__).read_bytes())
    assembler.chmod(0o700)
    run('gcc', '-w', '-Os', '-g', '-flto', '-fuse-linker-plugin', '-Wl,--gc-sections',
        '-mmcu=atmega2560', '-Wl,-Map,output.map', '-Wl,--cref', '-flto-partition=balanced',
        '--param=lto-partitions=16', '--param=lto-min-partition=100', '-Wl,-T,recovery.x',
        '-o', 'verified.elf', '-B'+str(wrapper)+'/', '-save-temps', '-dP', '-fverbose-asm',
        *objects, 'core.a', '-L.', '-lm')
    for stem in ('input', 'verified'):
        run('objcopy', '-O', 'binary', '-j', '.text', '-j', '.data', stem+'.elf', stem+'.bin')
    image = (root/'input.bin').read_bytes()
    assert image and image == (root/'verified.bin').read_bytes()
    marks = {}
    for path in root.glob('*.marked.json'):
        marks.update(json.loads(path.read_bytes()))
    names = run('nm', '-n', 'verified.elf')
    linked = {int(pc,16): marks[key] for pc, key in
              re.findall(r'^([0-9a-f]+) [tT] (a73_st_\d+_\d+)$', names, re.M)}
    assert len(linked) == len(marks) > 0
    return image, linked


def classify(sites, ins, roles):
    # The only non-LTO classes are startup and library ABI writes.
    assert sites.keys() == {pc for pc, role in roles.items()
                            if role in ('object', 'step', 'pendingSteps') or isinstance(role, int)}
    volatile = []
    counts = Counter()
    for pc, (op, args, comment, rtl, inline) in sorted(sites.items()):
        reg = args.replace('__zero_reg__','r1').replace('__tmp_reg__','r0')
        actual = ins[pc][2].split(';')[0]
        assert op == ins[pc][1] and reg.split() and ''.join(reg.split()) == ''.join(actual.split())
        if inline:
            assert roles[pc] in ('step', 'pendingSteps')
            assert ('high' if roles[pc] == 'step' else 'remaining') in comment
            counts[roles[pc]] += 1
            continue
        dest = re.search(r'\(set \(mem(\S*):([A-Z]+) ', rtl)
        assert dest
        literal = re.match(r';\s*(MEM\[\(volatile uint8_t [*&]\)(\d+)B?\])', comment)
        if literal:
            assert dest.groups() == ('/v', 'QI') and literal[1]+'+0 S1' in rtl
            assert roles[pc] == int(literal[2])
            counts['mmio'] += 1
        else:
            assert 'volatile' not in comment and 'volatile uint8_t' not in rtl and roles[pc] == 'object'
            if 'v' in dest[1]:
                volatile.append((pc, comment.lstrip('; ').split(',')[0]))
            counts['object'] += 1
    return counts, volatile


def main(archive, expected, tools):
    import linked_ownership as owner
    import linked_structure as structure
    here = Path(__file__).parent
    fg = runpy.run_path(str(here/'foreground-stack-depth.py'))
    assert sha256(archive.read_bytes()).hexdigest() == expected
    with ZipFile(archive) as z:
        for board in structure.IMAGES:
            elf = z.read(board+'/build/Repetier.ino.elf')
            listing = z.read(board+'/disassembly.txt')
            symbols = z.read(board+'/symbols.txt')
            identity = sha256(symbols+b'\0'+listing.split(b'\n',2)[2]).hexdigest()
            assert structure.IMAGES[board][sha256(elf).hexdigest()] == identity
            with tempfile.TemporaryDirectory() as work:
                code, sites = replay(z, board, tools, Path(work))
            ins, _, labels = fg['decode_linked'](listing.decode(), board, code)
            roles = owner.indirect(board, code, ins, labels)
            counts, volatile = classify(sites, ins, roles)
            image = structure.CROSSING.get(board)
            expected_sites = image.volatile if image and sha256(elf).hexdigest() == image.elf else VOLATILE[board]
            assert owner.digest(volatile) == expected_sites
            print(board, len(code), 'bytes identical', len(roles), 'stores', dict(counts),
                  'volatile objects', len(volatile), owner.digest(volatile), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    if Path(sys.argv[0]).name == 'as':
        assemble()
    else:
        main(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).resolve())
