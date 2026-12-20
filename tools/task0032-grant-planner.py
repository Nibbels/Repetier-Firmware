"""Recheck both PWM branch encodings on the accepted idle correction. No review transfer."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import zipfile

from stack_2929 import TOOLS, ARCHIVE, SHA, BOARDS, FG, CRT

if not __debug__:
    raise SystemExit('Python assertions required')
irq = runpy.run_path(str(TOOLS/'irq-mask-cfg.py'))
verify = runpy.run_path(str(TOOLS/'progress-grant-bound.py'))['verify']


def check(z, board, row):
    elf = z.read(board+'/build/Repetier.ino.elf')
    assert hashlib.sha256(elf).hexdigest()==row['hashes']['build/Repetier.ino.elf']
    ins, _, labels = FG.decode_linked(z.read(board+'/disassembly.txt').decode(), board, CRT['elf_text'](elf))

    def test(code):
        return verify(code, labels, FG.target, irq['cost'], row['foregroundMask'])

    observed = test(ins)
    assert observed['guardSatisfied'] and observed['guardCycles']==1024
    before = row['progressGrantDiagnostic']
    # The linked text moved. Bind this candidate's vector start on every board
    # and retain each site's exact displacement proved on the #2935 vector.
    vector,offsets={
        'RF1000': (0xacc2,(0xba,0xd0)),
        'RF2000': (0x12faa,(0xbe,0xd4,0xe4)),
        'RF2000v2': (0x29360,(0xbe,0xd4,0xe4)),
        'RF2000-X44': (0x314f4,(0xbe,0xcc)),
    }[board]
    assert [a for a,n in labels.items() if n=='__vector_22']==[vector]
    assert observed['pwmHighSites']==[hex(vector+d) for d in offsets]
    assert dict(verified=True,**observed)==before
    check_pc, = (pc for pc,(_,op,args) in ins.items()
                 if op=='call' and '::checkHeaterLeases()' in args
                 and pc<min(int(h,16) for h in observed['pwmHighSites'])
                 and pc>=next(addr for addr,name in labels.items() if name=='__vector_22'))
    branch=check_pc+6
    size,op,arg=ins[branch]
    assert op==('breq' if board=='RF1000' else 'brne')
    # Both mutations retain the helper and all physical high sites.
    # Invert the result, then redirect only the failure path to success.
    def must_reject(pc, instruction):
        code=dict(ins)
        code[pc]=instruction
        try:
            test(code)
        except AssertionError:
            return
        raise AssertionError((board,'admitted unsafe outcome',hex(pc)))
    must_reject(branch,(size,'brne' if op=='breq' else 'breq',arg))
    site = branch if op=='breq' else branch+size
    size,branch_op,_=ins[site]
    must_reject(site,(size,branch_op,hex(site+size)))
    print(board,op,'grant/wdi/pwm/guard',*[observed[k] for k in (
        'progressCheckToGrantCycles','progressCheckToWdiCycles','pwmProgressToLastHighCycles','guardCycles')],
        'two wrong edges rejected')


archive=Path(sys.argv[1])
assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE
with zipfile.ZipFile(archive) as z:
    a=json.loads(z.read('a73-linked.json'))
    assert a['merge']==SHA and not a['archiveFailures']
    for b in BOARDS:
        check(z,b,a['boards'][b])
