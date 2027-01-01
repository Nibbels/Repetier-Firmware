"""X44 decoded G1 -> real planning and queue executor. No elapsed time between calls."""
from hashlib import sha256
from pathlib import Path
import struct
import sys

from .images import hand

linked = hand.cold_boot.linked
Q, ACTIVE, COUNT = 0xc63, 0x168b, 0x168f
PTR, E = 0x1e00, hand.E
UNITS, MAX_RATIO = 1 << 23, 419431


def fixtures(root):
    root = Path(root).resolve()
    tools = root / 'tools/task0032'
    names = ('avr_peripherals command_foreground foreground_fixture g1_cost_partition '
             'peripheral_fixture planner_foreground printline_layout thermal_layout uart_fifo2 usart_rx')
    inputs = [tools / (s+'.py') for s in names.split()] + [root/'Repetier/Ui.h']
    stamp = b''.join(sha256(p.read_bytes()).digest() for p in inputs)
    assert sha256(stamp).hexdigest() == '4c0ba75acd6a300932aa9f0f6da20f83c924d7b19a3e994f0f35dfe45de18bbd'
    sys.path.insert(0, str(tools))
    import foreground_fixture as ff
    import planner_foreground as planner
    assert Path(ff.__file__).resolve().parent == Path(planner.__file__).resolve().parent == tools
    return ff, planner


def seed(img, root):
    ff, planner = fixtures(root)
    assert img.addr('PrintLine::queue') == Q and img.sizes['PrintLine::queue'] == COUNT-Q+1
    assert img.addr('__bss_end') < PTR
    seeded = ff.prepare_image(linked, img)
    c = linked.CPU(seeded)
    c.symput('Extruder::current', img.addr('extruder'), 2)
    init = planner.initialize_planner(c, linked, prefix_x_steps=0, prefix_e_steps=0, append_e_steps=4)
    assert init['printAccelerationSteps'] == [228570,228570,128000,1680000]
    assert init['extrusionIntervalTicks'] == 36
    for a in (0x20,0x26,0x2c,0x2f,0x100,0x109):
        c.mem[a] = 255
    c.mem[0x30], c.mem[0x21], c.mem[0x10a] = 0xcb, 0x50, 0x0a
    for off in (4,5):
        c.symput('motorWake', 15, 1, off)
    c.put(E+9, 0, 4)
    c.put(E+13, -1)
    c.put(E+15, 1)
    c.mem[0x6e], c.mem[0x6f] = 5, 2
    c.put(0x88, 3000, 2)
    seeded.initial = c.mem[:]
    return seeded


def f(x):
    return struct.unpack('<f', struct.pack('<f',x))[0]


def start(img, xyz, logical, carry, relax, direction=-1):
    """Referenced, motors ready, arm from rest, prior cooldown finished."""
    import planner_foreground as planner
    c = hand.Cpu(img, q=0, direction=direction)
    c.mem[:] = img.initial
    c.put(E+4, relax)
    c.put(E+13, direction)
    c.put(0x22, 64 if direction > 0 else 0)
    for j, mm in enumerate(xyz):
        value = int(f(f(mm)*f(152.38 if j<2 else 1280))+.5)
        c.symput('Printer::cartesianPlanner', value, 4, 4*j)
        planner.fput(c,'Printer::moveTarget',mm,j)
        if j<2:
            for off in (0,8):
                c.symput('Printer::xyMotion',value,4,off+4*j)
        else:
            for off in (0,4):
                c.symput('Printer::zMotion',value,4,off)
    planner.fput(c,'Printer::moveTarget',logical,3)
    planner.fput(c,'Printer::extrusionPlanner',logical)
    planner.fput(c,'Printer::extrusionPlanner',carry,2)
    assert c.state() == (0,0,relax,0,direction,0,5) and not c.get(COUNT)
    return c


def command(c, number, axis, mm, e, feed=5880):
    """Full foreground G1 dispatch on a decoded command; no serial parser or IRQ."""
    import planner_foreground as planner
    fields = [0.0]*3
    if axis:
        fields['XYZ'.index(axis)] = mm
    flags = 0x185 | (64 if e is not None else 0) | ((8 << 'XYZ'.index(axis)) if axis else 0)
    struct.pack_into('<HHHHHfffff15x', c.mem, PTR, flags, 0, number, 0, 1, *fields, e or 0., feed)
    old = planner.tx_state(c)
    cpu = linked.CPU(c.img)
    cpu.mem = c.mem
    cpu.setpair(24, PTR)
    cpu.sreg = 128
    cpu.run(c.img.symbols['Commands::executeGCode(GCode*)'], 300000)
    assert not cpu.edges and cpu.minsp>PTR+45 and planner.tx_state(c)==old
    if e is not None:
        assert planner.floats(c,'Printer::extrusionPlanner',2) == [f(e), 0.]
    assert c.get(COUNT) and c.get(E+4)==70
    return Q+65*((c.get(COUNT-1)-1)%40)


def perform(c):
    c.edges.clear()
    c.execute(c.img.find('StepExecutor::performQueueMove('), masked=True)
    assert c.sp==0x21ff and not c.return_stack
    return int.from_bytes(c.r[22:26], 'little')


def activate(c, warm):
    before = c.state()
    for _ in range(4 if warm else 0):
        assert perform(c)==100000 and not c.edges and c.state()==before
    assert c.get(ACTIVE,2)==0
    period = perform(c)
    assert not c.edges and c.state()==before and c.get(ACTIVE,2)==Q+65*(4 if warm else 0)
    assert not c.symget('StepExecutor::queuedRate',2)
    return period
