"""Generate isolated RF2000-X44 group probes. Never edit a checkout or publish firmware."""
from hashlib import sha256
from pathlib import Path
import importlib.util
import json
import shutil
import sys
from subprocess import check_output

PINS={
    'HAL.h':'263d6894aaa2bd896f6f2559ee28c7cb5218b8ceab45ec8dc51543334b867d5b',
    'HAL.cpp':'854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5',
    'StepExecutor.cpp':'cca05985c4baa87340793813a384e02ac5b1e6d030e9bcb4480792c108675516'
}

GATE="""
// Diagnostic. Do not start a new transaction across a sticky hardware event.
bool HAL::groupAdmitted() {
    return !(TIFR1 & _BV(OCF1A)) && !pendingHeaterExpiry() && !heaterLeaseFailed;
}
"""
NEXT="""
#ifdef __AVR__
        // X-primary interior plateau only. Keep the current compare tail for
        // every other case, including a pending bed correction.
        if (reuse && primaryAnchor && groupLeft && delay<=1280 && primaryAnchor<12000 &&
            move->primaryAxis==X_AXIS && !move->isYMove() && !move->isZMove() &&
            move->stepsRemaining>1) {
            const uint16_t due=primaryAnchor+uint16_t(delay);
            HAL::forbidInterrupts();
            if (Printer::zMotion.correctionSettledLocked()) {
                // Timer1 is self-masked. Lock each 16-bit TCNT1 read.
                // Bounded wait. Never shorten the next interval if late.
                for (uint8_t tries=128; tries; --tries) {
                    HAL::allowInterrupts();
                    asm volatile("nop\\n\\tnop\\n\\tnop" ::: "memory");
                    HAL::forbidInterrupts();
                    if (TCNT1<due) continue;
                    if (HAL::groupAdmitted() && !Printer::printJob.machineFaulted() &&
                        !Printer::printJob.emergencyLocked() && !queuedBrakeRequested() &&
                        Printer::zMotion.correctionSettledLocked()) {
                        --groupLeft;
                        goto nextGroupSlot;
                    }
                    break;
                }
            }
            HAL::allowInterrupts();
        }
#endif
"""
EXTERNAL="""
#ifdef __AVR__
        if (reuse && primaryAnchor && delay>=1024 && delay<=1280 &&
            move->primaryAxis==X_AXIS && !move->isYMove() && !move->isZMove())
            return delay+directAnchor-320U;
#endif
"""

COMMIT='1b16d0320fe91624862b47eaf07987b5c74c0f00'


def generate(src, tree, group, advance):
    def git(*args):
        return check_output(['git', *args],cwd=src).strip()
    assert git('rev-parse','HEAD').decode()==COMMIT
    assert not git('status','--porcelain','--ignored','--','Repetier','tools')
    assert advance in ("plain","prefix")
    assert group in (1,2,3,4) and not tree.exists() and src not in tree.parents
    for d in ('tools','Repetier'):
        shutil.copytree(src/d,tree/d)
    for name,pin in PINS.items():
        path=tree/'Repetier'/name
        assert sha256(path.read_bytes()).hexdigest()==pin
        if group==1:
            if advance=="plain" or name!='StepExecutor.cpp':
                continue
            marker='        // Initial candidate deliberately does not repay the next entry'
            s=path.read_text()
            assert s.count(marker)==1
            path.write_text(s.replace(marker,EXTERNAL+marker))
            continue
        if name=='HAL.h':
            old='    static bool heaterLeaseFault();'
            new=old+'\n    static bool groupAdmitted();'
        elif name=='HAL.cpp':
            old='bool HAL::heaterLeaseFault() { return heaterLeaseFailed; }'
            new=old+GATE
        else:
            old='    // Retain a real nested IRQ admission window, but observe the'
            new=f'#ifdef __AVR__\n    uint8_t groupLeft={group-1};\nnextGroupSlot:\n#endif\n'+old
        s=path.read_text()
        assert s.count(old)==1
        s=s.replace(old,new)
        if name=='StepExecutor.cpp':
            marker='        // Initial candidate deliberately does not repay the next entry'
            assert s.count(marker)==1
            probe=NEXT
            if advance=="prefix":
                probe=probe.replace("primaryAnchor+uint16_t(delay);",
                    "primaryAnchor+uint16_t(delay)-(move->isEMove()?200:120);")
                probe+=EXTERNAL
            s=s.replace(marker,probe+marker)
        path.write_text(s)


def build(src, cli, out, group, advance):
    assert not out.exists() and src not in out.parents
    out.mkdir(parents=True)
    tree=out/'source'
    generate(src,tree,group,advance)
    spec=importlib.util.spec_from_file_location('solo_build',tree/'tools/task0003-baseline.py')
    m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m
    spec.loader.exec_module(m)
    board='RF2000-X44'
    stats=m.build_p0_candidate(out,str(cli),board,m.TARGETS[board])
    (out/'stats.json').write_text(json.dumps(stats))
    print(advance,group,stats['elf_sha256'],stats['flash_bytes'],
          stats['image_sha256']['Repetier.ino.hex'],'releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir 1|2|3|4 plain|prefix')
    build(*(Path(x).resolve() for x in sys.argv[1:4]),int(sys.argv[4]),sys.argv[5])
