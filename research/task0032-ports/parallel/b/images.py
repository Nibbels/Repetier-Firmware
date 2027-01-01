"""Load only the two Solo acceptance images, using the research-base interpreter."""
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


def load(path, number):
    if not __debug__:
        raise RuntimeError('Assertions required')
    expected, elf, ihex = PINS[number]
    with Path(path).open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == expected
        with ZipFile(f) as z:
            info = json.loads(z.read('summary.json'))
            assert info['sha'] == SOURCE and not info['failures']
            assert info['targets'][hand.BOARD]['elf_sha256'] == elf
            for ext, digest in [('elf', elf), ('hex', ihex)]:
                data = z.read(f'{hand.BOARD}/build/Repetier.ino.{ext}')
                assert sha256(data).hexdigest() == digest
        f.seek(0)
        img = hand.cold_boot.linked.Image(f, hand.BOARD)
    assert img.addr('Printer::extrusionOutput') == hand.E
    assert img.find('StepExecutor::performQueueMove(') == 0x313ca
    return img
