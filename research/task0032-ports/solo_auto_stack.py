"""X44 stack and startup on the archived pair or the reviewed date pair.

Python 3.11+, assertions on. Supply the integration tree (c48c392c), Arduino
and native ZIPs, then the original stdout of the strict linked P0 replay
of that Arduino ZIP. Run in a fresh process. No firmware or hardware writes.
"""
from contextlib import ExitStack
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_auto_inventory as inventory
import solo_irq_mask as mask
import solo_irq_preserve as irq
import solo_native_stack as fg
import solo_qual_post as post

CURRENT = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
P0 = {
    inventory.BASES[inventory.DURABLE]: '6bfd1d2b39d944f6880788a6a4d9e3fc1176cbf8d29abbd6960489e1c8cf34ad',
    CURRENT: 'cf6cab3944436a144a37acdc9db63c64bd90e4547c6a120e5bde0b5f769ddf4d',
}
BOOT = '538daad6a09278178b14ef2aa736701e501f6367cc2f355fa755fe792b3c22e7'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def identify(pair):
    if pair == inventory.DURABLE:
        return inventory.BASES[pair], tuple((h, *p[1:]) for h, p in zip(pair, irq.PINS, strict=True))
    if inventory.ARCHIVES.get(pair) == CURRENT:
        return CURRENT, tuple((h, *p) for h, p in zip(pair, inventory.IMAGES, strict=True))
    raise ValueError('unreviewed or swapped archive pair')


def recovery(app, text, boot):
    assert len(app) == 247996 and len(text) == 247316 and app.startswith(text)
    if boot is not None:
        assert len(boot) == 261406 and boot.startswith(app)
        assert boot[len(app):253952] == b'\xff'*(253952-len(app))
        assert sha256(boot[253952:]).hexdigest() == BOOT


def check_recovery(paths):
    apps = []
    records = []
    for i, path in enumerate(paths):
        with ZipFile(path) as z:
            prefix = irq.BOARD+'/'
            name = prefix+'build/Repetier.ino.'
            app = z.read(name+'elf')[148:248144]  # offsets checked by irq.image
            text = z.read(prefix+'recovery-text.bin')
            recovery(app, text, z.read(name+'with_bootloader.bin') if i == 0 else None)
            assert json.loads(z.read(prefix+'verification.json')) == {'status':'verified', 'recovery':True}
            target = json.loads(z.read('summary.json'))['targets'][irq.BOARD]
            row = target['recovery_verification']
            assert row['padding_bytes'] == 256 and text[0x1ff00:0x20000] == bytes(256)
            assert row['entry_byte_address'] == '0x20000' and row['cookie_sram_address'] == '0x17d6'
            assert text[0x20000:0x2001e].hex() == row['entry_bytes'] == (
                'f89482e58093d6178ce68093d7178ae98093d81783ed8093d9170c940000')
            assert int(row['last_application_byte'], 16) == len(app)-1
            assert row['boot_replay']['cases'] == 36
            records.append(row)
            print('X44_RECOVERY', i, sha256(text).hexdigest())
            apps.append(app)
    assert records[0] == records[1]
    assert fg.flash.compare(*apps) == [421, 1, 108]
    assert fg.flash.controls(apps[0]) == 19


def run(checkout, arduino, native, p0):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    paths = arduino, native
    pair = tuple(map(digest, paths))
    revision, pins = identify(pair)
    raw = p0.read_bytes()
    if sha256(raw).hexdigest() != P0[revision]:
        raise ValueError('wrong strict P0 replay')
    report = json.loads(raw)
    assert report['merge'] == revision and report['archiveSha256'] == pair[0]
    # The original entry points retain their #2997/#1433 pins. Scope the
    # reviewed data to this invocation, including the four imported aliases.
    with ExitStack() as scope:
        scope.enter_context(patch.object(irq, 'REV', revision))
        for module in (irq, fg, post.fixed.frame, post.fixed.temperature, post.fixed.bed):
            scope.enter_context(patch.object(module, 'PINS', pins))
        irq.run(*paths, replay=report)
        check_recovery(paths)
        mask.objects.run(*paths)
        a, n = [mask.verify(path, pin) for path, pin in zip(paths, pins, strict=True)]
        assert a[1] == n[1] and mask.controls(n[0]) == 5
        fg.run(checkout, *paths, integrated=True)
        post.run(*paths, include_fixed=True)
    assert tuple(map(digest, paths)) == pair and digest(p0) == P0[revision]
    print('X44_STACK', revision, 'static 5594 foreground 1734 nested 144 left 720 releaseProof=False')


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
