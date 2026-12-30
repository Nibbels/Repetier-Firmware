"""Re-run the four RX decision traces on the exact X44 Arduino #3000 program."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwindow as win
import solo_endpoint_audit as audit

PINS = {
    'symbols.txt':'4fb0cdf957d38b13852c82051f62730e56f8b549b691ebdd8b61daa344fab518',
    'disassembly.txt':'bbb10215ea016baf5b417ccfb4b691f83729a546a1371569f1715e19b7287148',
    'build/Repetier.ino.hex':'3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c',
}
CURRENT = dict(
    COMMIT='c48c392c0f0d8cd2fa074e57079126c48d5ed70c',
    CI_SHA='a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
    ELF='1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09',
    FLASH='ee93d93d27ad9f38a4ba13c731a75dfccc0ddefbc82bdef05977f833a6d4e45f',
    LISTING='3713e27c0183218c9842078319d3f823c4e2988e0b58211444dcc6c1cb282b60',
    PINS=PINS,
)


def run(source,previous,loader,objdump,archive,out):
    if not __debug__:
        raise ValueError('Assertions required')
    with TemporaryDirectory() as work, patch.multiple(audit,**CURRENT), patch.object(win.watch,'PINS',PINS):
        root = Path(work)/'app'
        audit.prepare(archive,root)
        win.capture(source,previous,loader,objdump,root,archive,out)


if __name__=='__main__':
    if len(sys.argv)!=7:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP ZIP3000 NEW-DIR')
    run(*(Path(x).resolve() for x in sys.argv[1:]))
