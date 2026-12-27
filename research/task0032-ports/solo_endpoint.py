"""RF2000-X44 M400 regression. All peripherals and motion are simulated."""
from hashlib import sha256
from pathlib import Path
import sys
import solo_route

PINS = {
    "symbols.txt": "4fb0cdf957d38b13852c82051f62730e56f8b549b691ebdd8b61daa344fab518",
    "disassembly.txt": "8174d9054e66e509d64211644097f7c98fe6eabcf78ca985a2255410269be72b",
    "build/Repetier.ino.hex": "20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d",
}
FLASH = "c3ba55faa49b45ef59ecf19e33a0826e567405f6107127a0f3594efc31a2fc88"
LOCAL = "60b5cee6953825b07d80a5eb58368bacb0b96aa6fb3b5734ae25eb74693b2241"


def run(source, archive, loader, objdump, root, mode, target):
    assert not target.exists()
    digest = sha256((root/"RF2000-X44/build/Repetier.ino.elf").read_bytes()).hexdigest()
    assert digest == LOCAL
    solo_route.simulate(source, archive, loader, objdump, root, mode, target, PINS, 0x3B2EC)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit("Supply FW2992 ZIP2992 BOOT OBJDUMP M400-dir MODE new-trace.json")
    run(*(Path(x).resolve() for x in sys.argv[1:6]), sys.argv[6], Path(sys.argv[7]))
