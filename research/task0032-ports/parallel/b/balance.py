"""X44 Solo: M400, geometric E compensation and a closed E-only pair.

Run as parallel.b.balance with 3000.zip and 1436.zip. Functional slices
of the linked images, no time between calls or live sensor/serial inputs.
"""
from struct import pack, unpack
import sys

from .images import hand, load

UNIT = 1 << 23
ECMP = 0x7da
TOP, BOTTOM = 5333, 8381  # X 35 and 55 mm at 152.38 steps/mm
RATIO = 419430  # round(2^23 / 20)


def prepared(img, advance, z):
    c = hand.Cpu(img, q=0)
    assert img.addr('Printer::extrusionCompensation') == ECMP
    assert img.find('recalculateZCompensation(') == 0x7442
    assert img.find('ExtrusionOutput::drain(') == 0x2eeb0
    c.put(hand.E + 15, advance)
    c.mem[img.addr('Printer::axisStepsPerMM_') + 12:img.addr('Printer::axisStepsPerMM_') + 16] = pack('<f', 280)
    # Admitted format-10 shape, reference zero. X 15..215, Y 30..230 mm.
    # First two columns on top, remaining nine 0.1 mm below.
    name, = [s for s in img.symbols if 'workingMesh' in s]
    mesh = img.addr(name)
    assert img.sizes[name] == 299
    c.put(mesh, 10, 2)
    for i in range(1, 12):
        c.put(mesh + 24*i, 15 + 20*(i-1), 2)
        c.put(mesh + 2*i, 30 + 20*(i-1), 2)
        for j in range(1, 12):
            c.put(mesh + 24*i + 2*j, 128 if i >= 3 else 0, 2)
    c.put(mesh + 288, 0x0b0b, 2)
    c.put(mesh + 292, 128, 2)
    c.put(mesh + 298, 1)
    c.symput('Printer::zMotion', 1, offset=42)  # compensation enabled
    c.symput('Printer::zMotion', z, 4, offset=4)
    # PrintLayers storage: pending, current, previous, fade start.
    for i, value in enumerate((0, z, z-320, 320)):
        c.symput('Printer::layers', value, 4, offset=4*i)
    return c


def endpoint(c, x, z):
    """Prepare a settled Travel endpoint. Let M400 publish the actual ratio."""
    slope = x == BOTTOM and z in (640, 2880)
    correction = -112 if slope and z == 640 else 0
    for i, pos in enumerate((x, 4571, x, 4571)):
        c.symput('Printer::xyMotion', pos, 4, offset=4*i)
    for offset, value in ((0, z + correction), (12, correction), (16, correction)):
        c.symput('Printer::zMotion', value, 4, offset=offset)
    old = c.get(ECMP+4, 4)
    # From the M400 branch through waitForMotion, endpoint refresh and
    # final Z check. Stop before the dispatcher's common epilogue.
    c.execute(0xb346, stop=(0xaffa,))
    assert c.popreturn() == hand.RETURN
    pcs = [pc for pc, _, _ in c.trace]
    assert pcs[-2:] == [0xb37e, 0xaffa] and 0x2eeb0 in pcs and 0x7910 in pcs
    assert c.symget('Printer::zMotion', 4, offset=16, signed=True) == correction
    assert c.get(ECMP+4, 4) == old and c.state()[:2] == (0, 0)
    assert c.get(ECMP, 4) == (RATIO if slope else 0)
    return c.get(ECMP, 4)


def amount(c, target, flow):
    """Linked prepareSteps, then assume acceptance and commit the exact draft."""
    out = 0x1e80
    c.r[18:26] = pack('<ff', target, 0)
    c.r[14:18] = pack('<f', flow)
    c.r[10:14] = pack('<f', 280)
    c.setpair(8, out)
    c.execute(c.img.find('ExtrusionPlanner::prepareSteps('))
    mm, frac, steps, rest, requested = unpack('<ffiff', c.mem[out:out+20])
    assert c.r[24] and (mm, frac, rest) == (target, 0, 0)
    assert steps == requested == (-1 if target == -1 else 1)*280*flow
    addr = c.img.addr('Printer::extrusionPlanner')
    c.mem[addr:addr+12] = pack('<fff', mm, frac, rest)
    return steps


def e_only(c, steps, ratio):
    """Every admitted E-primary slot books once. Service to idle after each."""
    motor = 0
    sign = 1 if steps > 0 else -1
    old = c.get(ECMP+4, 4)
    for i in range(1, abs(steps)+1):
        assert c.state()[-1] == 5 and not c.r[1]
        c.setpair(28, 0x1e00)
        c.put(0x1e03, 0x8f if sign > 0 else 0x87)  # E only, XYZ delta zero
        c.execute(0x2d42c, masked=True, fragment=True, stop=(0x2d352,))
        assert c.trace[-1][0] == 0x2d352 and 0x2d450 in (row[0] for row in c.trace)
        extra, remainder = divmod(old + i*sign*ratio, UNIT)
        assert c.get(ECMP+4, 4) == remainder
        assert c.state()[:2] == (i*sign + extra - motor, 0)
        for _ in range(6):
            if c.state()[-1] == 5:
                break  # A single reversal may still be held.
            c.edges.clear()
            c.vector(21)
            if c.edges:
                (axis, rise, start), (axis2, fall, end) = c.edges
                assert (axis, axis2, rise, fall, end-start) == ('E0', 'E0', 1, 0, 31)
                assert bool(c.mem[0x22] & 64) == (sign > 0)
                motor += sign
        assert c.state()[-1] == 5 and c.state()[0] == i*sign + extra - motor
    assert c.state()[:2] == (0, 0)
    return motor


def check(img, advance):
    # After the fade, even the bottom has ratio zero. 3200 > 320 + 20*128.
    for z, left, right, flow, expected in (
            (640, TOP, BOTTOM, 1, 13), (640, BOTTOM, TOP, 1, -14),
            (640, BOTTOM, BOTTOM, 1, 0), (3200, TOP, BOTTOM, 1, 0),
            (3200, TOP, TOP, 0.5, -140),
            (2880, TOP, BOTTOM, 1, 13)):  # Exactly one final fade crossing.
        c = prepared(img, advance, z)
        total = motor = units = 0
        for x, target, multiplier in ((left, -1, 1), (right, 0, flow)):
            ratio = endpoint(c, x, z)
            steps = amount(c, target, multiplier)
            total += steps
            units += steps * ratio
            motor += e_only(c, steps, ratio)
            assert (motor-total, c.get(ECMP+4, 4)) == divmod(units, UNIT)
        endpoint(c, left, z)
        assert motor == expected
        print('PAIR', advance, z, left, right, flow, total, motor, c.get(ECMP+4, 4))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    for path, number in zip(sys.argv[1:], (3000, 1436)):
        image = load(path, number)
        print('IMAGE', number, 'releaseProof=False')
        for mode in (0, 1):
            check(image, mode)
