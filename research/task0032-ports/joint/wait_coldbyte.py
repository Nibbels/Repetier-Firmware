"""Run the host storage test on the #3000 emulator's first-start EEPROM."""
from pathlib import Path
from subprocess import check_call, run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from joint import wait_coldpair as pair

PINS = {
    'FieldDefinitions': '3755230c671ee583b8e3ee8a8f68c883e2c0550b119b700ab09c26392ee0bb75',
    'Integrity': '72d54279973d7c76f7e7b35133b07c460a6149c09254b380e737b17fb8a32ec4',
    'Layout': '388300e0d455063ebf9c648120599fc98ba62a4951d14f0b978c2d0b3c2ea9f2',
    'Recovery': '93f54cde795238797f21866445edba94301c3051aac11ce622854965b9e1b218',
    'Storage': '624c40e100559b3df1f2a18822f9d7d3595cb0159d138a564e5170c697778017',
}


def exercise(archive, firmware):
    img = pair.image(archive, '3000')
    first = pair.cold.Probe(img, True, b'\xff' * 4096, 1)
    first.boundary = pair.observer(img).__get__(first)
    first.verify()
    assert first.programs == 331
    assert pair.digest(first.ee) == '2774a730c506587a83f2a6e756407aac9dbf8c0f3488f2542afdf2b00ba461ec'
    with TemporaryDirectory() as work:
        root = Path(work)
        for key, digest in PINS.items():
            name = 'EepromZone' + key + '.h'
            data = (firmware / 'Repetier' / name).read_bytes()
            assert pair.digest(data) == digest
            (root / name).write_bytes(data)
        source = root / 'cold.cpp'
        source.write_bytes(Path(__file__).with_suffix('.cpp').read_bytes())
        check_call(['g++', '-O2', '-Wall', '-Wextra', '-Werror', '-std=c++11',
                    source, '-o', root / 'cold'])
        run([root / 'cold'], input=bytes(first.ee), check=True)


if __name__ == '__main__':
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit('wait_coldbyte.py ARDUINO_3000_ZIP FIRMWARE_CHECKOUT')
    exercise(*map(Path, sys.argv[1:]))
