"""RF2000-X44 measured-profile input for an offline start with synthetic data.

Set trial.external[:] = external_mesh() before running the application.
Call verify_mesh(trial) after startup. Do not copy any fixture bytes to
application RAM. Only the external TWI device receives the profile.
"""
import struct
from zlib import crc32

XS = tuple(range(15, 216, 20))
YS = tuple(range(30, 231, 20))
# Independent X and Y variation makes a transposed grid detectable.
# The front row descends eight motor steps from X15 to X35 and
# returns to the reference between X35 and X55.
DEPTHS = tuple(x + y for x in (0, 8, 0, 1, 2, 4, 6, 8, 10, 11, 12)
               for y in (0, 1, 2, 3, 5, 6, 7, 9, 10, 11, 12))
SELECT, HEADER, GRID = 0x7c00, 0x4600, 0x4640


def depths(level):
    # The control changes only the second column, away from the zero point.
    return DEPTHS[:11] * 2 + DEPTHS[22:] if level else DEPTHS


def payload(level):
    return struct.pack('<143H', *XS, *YS, *depths(level))


PAYLOAD = payload(False)


def external_mesh(level=False):
    """Format 10, selected slot 1, 11x11, no manual or reference offset."""
    body = payload(level)
    data = bytearray(b'\xff'*32768)
    select = struct.pack('<HBB', 10, 1, 0)
    header = struct.pack('<HBBBBii', 10, 1, 11, 11, 0, 0, 0)
    data[SELECT:SELECT+8] = select + struct.pack('<I', crc32(select))
    data[HEADER:HEADER+18] = header + struct.pack('<I', crc32(body+header))
    data[GRID:GRID+len(body)] = body
    return bytes(data)


def expected_ram(level=False):
    """Read-only byte oracle for the admitted WorkingBedMesh, including metadata."""
    words = [10, *YS]
    for i, x in enumerate(XS):
        words.extend((x, *depths(level)[i*11:(i+1)*11]))
    return struct.pack('<144HBBhHIB', *words, 11, 11, 0, 24, crc32(payload(level))^0xffffffff, 1)


def verify_mesh(cpu, level=False):
    expected = expected_ram(level)
    key, = [k for k in cpu.img.symbols if 'workingMeshE.' in k]
    begin = cpu.img.addr(key)
    assert begin == 0xaa3 and cpu.img.sizes[key] == len(expected) == 299
    assert cpu.mem[begin:begin+len(expected)] == expected
    assert cpu.external == external_mesh(level)
