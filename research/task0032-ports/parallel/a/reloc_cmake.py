"""Reproduce the X44 CMake target and native script on an exact paired revision.

Arguments: CLEAN_CHECKOUT AVR_BIN BOOT_HEX CMAKE COMMIT SHA_A SHA_N ARDUINO NATIVE.
The two ZIP hashes are independently supplied from Actions.
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import solo_cmake_repeat as cm
from contour_sites import replace, VERIFY
from contextlib import ExitStack


def repeat(source,tools,boot,cmake,build,left,right,canon,native):
    VERIFY(Path(cm.__file__),'b7a1089800c029e3f48bd46a58e043aced3a71cf9fe9e7d02169a3ac2ff293c8')
    VERIFY(boot,'081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b')
    assert left!=right
    VERIFY(canon,left)
    VERIFY(native,right)
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=source).decode().strip()
    assert git('rev-parse','HEAD')==build and not git('status','--porcelain')
    epoch=int(git('show','-s','--format=%ct','HEAD'))
    with ZipFile(canon) as first,ZipFile(native) as second,TemporaryDirectory() as work:
        for z in first,second:
            assert len(z.namelist())==len(set(z.namelist()))
            meta=json.loads(z.read('summary.json'))
            assert meta['sha']==build and not meta['failures']
            t=meta['targets'][cm.BOARD]
            elf_hash=sha256(z.read(cm.BOARD+'/build/Repetier.ino.elf')).hexdigest()
            assert t['elf_sha256']==elf_hash
        pair=json.loads(second.read('build-comparison.json'))
        assert pair['testedMerge']==build and pair['arduinoSha256']==left
        assert pair['boards'][cm.BOARD]['allDifferencesResolved']
        assert second.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex')==boot.read_bytes()
        for exe in ('avr-gcc','avr-g++','avr-nm','avr-objdump','avr-objcopy'):
            VERIFY(tools/exe,meta['toolchain_sha256'][exe])
        stripped=Path(work)/'stripped.elf'
        elf=Path(work)/'native.elf'
        elf.write_bytes(second.read(cm.BOARD+'/build/Repetier.ino.elf'))
        subprocess.check_call([tools/'avr-objcopy','--strip-debug',elf,stripped])
        image=t['image_sha256']['Repetier.ino.hex']
        ref=cm.Reference(build,epoch,image,cm.digest(stripped.read_bytes()))
        print('NATIVE reference',ref,flush=True)
        if build=='40a98a217828e93f432119ed5cdaab15132be397':
            flash,sram=247894,5594
        else:
            flash,sram=248392,5602
        assert (t['flash_bytes'],t['global_sram_bytes'])==(flash,sram)
    with ExitStack() as stack:
        replace(stack,cm.stable,{247996:flash,5594:sram})
        stack.enter_context(patch.dict(cm.REFERENCES,{right:ref}))
        cm.rebuild(source,native,tools,boot,cmake)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:
        raise SystemExit(__doc__)
    repeat(*(Path(n).resolve() for n in sys.argv[1:5]),*sys.argv[5:8],
           *(Path(n).resolve() for n in sys.argv[8:]))
