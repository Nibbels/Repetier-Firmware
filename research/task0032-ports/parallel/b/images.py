"""Pin Solo archives and use the research-base interpreter."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import solo_handoff as hand

SOURCE = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
PINS = {
    3000: ('a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
           '1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09',
           '3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c'),
    1436: ('3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc',
           'ab0c8b875f973f58bbffd356c7d37c1c7d4387ad4ccd1222fb4dbe8ca1c56ae6',
           '4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e'),
}


def drain_entry(img):
    addr = img.find('ExtrusionOutput::drain(')
    assert addr in (0x2eeb0, 0x2ee4a)
    return addr


def lead_store_end(img):
    pc = img.find('ExtrusionOutput::setLeadSteps(')+0x2c
    assert img.code[pc-4][1:3] == ('sts', ('0x0A35', 'r24'))
    assert img.code[pc][1:3] == ('lds', ('r22', '0x006E'))
    return pc


def lead_open(img):
    pc = img.find('StepExecutor::updateAdvanceSteps(')+0x72
    assert img.code[pc-2][1] == 'sei' and img.code[pc][1]=='pop'
    return pc


def verified(path, pins, source, move, drain, failures=()):
    if not __debug__:
        raise RuntimeError('Assertions required')
    expected, elf, ihex = pins
    with Path(path).open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == expected
        with ZipFile(f) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            info = json.loads(z.read('summary.json'))
            assert info['sha'] == source and tuple(info['failures'])==failures
            assert info['targets'][hand.BOARD]['elf_sha256'] == elf
            for ext, digest in [('elf', elf), ('hex', ihex)]:
                data = z.read(f'{hand.BOARD}/build/Repetier.ino.{ext}')
                assert sha256(data).hexdigest() == digest
        f.seek(0)
        img = hand.cold_boot.linked.Image(f, hand.BOARD)
    assert img.addr('Printer::extrusionOutput') == hand.E
    assert img.find('StepExecutor::performQueueMove(') == move
    assert drain_entry(img)==drain
    return img


def load(path, number):
    return verified(path, PINS[number], SOURCE, 0x313ca, 0x2eeb0)
