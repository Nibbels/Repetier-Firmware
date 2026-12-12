#!/usr/bin/env python3
"""Synthetic observer rejection controls; not firmware or throughput evidence."""
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'task0032'))
import printline_layout as pl
from g1_manifest import G1Manifest
from g1_queue_witness import (ManifestPlannerForeground, LOOKAHEAD_SCHEMA,
    lookahead_guard_layout, validate_lookahead_guard_binding, validate_tail_publication)
from g1_stream_linked import check_e_publication, attribute_window


LOOKAHEAD_NAME = 'MotionPlanner::updateLookahead(MoveQueue&) [clone .constprop.synthetic]'
LOOKAHEAD_START = 0x20000+3*100
LOOKAHEAD_READ = LOOKAHEAD_START+2
COMMIT_READ = LOOKAHEAD_START+22
STORE_PCS = (LOOKAHEAD_START+32, LOOKAHEAD_START+34, LOOKAHEAD_START+36)
GRID_NAME = 'MoveQueue::extendLookahead() [synthetic]'
GRID_START = 0x20800
REPEAT_NAME = 'MoveQueue::storeRepeat() [synthetic]'
REPEAT_START = 0x20880
REPEAT_READ = REPEAT_START+2
FINISH_NAME = 'StepExecutor::finishQueuedSegment(PrintLine&, unsigned int)'
FINISH_START = 0x20900


class Image:
    board = 'RF1000'
    symbols = {'PrintLine::queue': 0x1000, 'StepExecutor::directionOwner': 0xb00,
               'StepExecutor::initializeQueuedPath(PrintLine&)': 0x10000,
               'Printer::xyMotion': 0xb20, 'Printer::zMotion': 0xb50,
               'Printer::extrusionPlanner': 0xb90, 'Printer::cartesianPlanner': 0xba0,
               'tempController': 0xbb0, 'Printer::moveTarget': 0xe00,
               LOOKAHEAD_NAME: LOOKAHEAD_START, GRID_NAME: GRID_START,
               REPEAT_NAME: REPEAT_START, FINISH_NAME: FINISH_START}
    sizes = {'PrintLine::queue': pl.QUEUE_SIZE, 'StepExecutor::directionOwner': 1,
             'StepExecutor::initializeQueuedPath(PrintLine&)': 100,
             'Printer::xyMotion': 36, 'Printer::zMotion': 43,
             'Printer::extrusionPlanner': 12, 'Printer::cartesianPlanner': 12,
             'tempController': 2, 'Printer::moveTarget': 48, LOOKAHEAD_NAME: 64,
             GRID_NAME: 64, REPEAT_NAME: 64, FINISH_NAME: 64}
    step_pins = {(0x31, 0): 'X', (0x31, 6): 'Y', (0x10b, 3): 'Z'}

    def __init__(self):
        self.symbols, self.sizes = dict(self.symbols), dict(self.sizes)
        assert 0x1000 + pl.QUEUE_SIZE < 0x2000  # Move queue above other synthetic globals.
        address = self.addr('PrintLine::queue')+pl.QUEUE_METADATA+4
        self.flash = bytearray(0x21000)
        gate = bytes.fromhex('f8948091')+address.to_bytes(2,'little')+bytes.fromhex('833008f402c0')
        self.flash[LOOKAHEAD_START:LOOKAHEAD_START+12] = gate
        second = bytes.fromhex('f8948091')+address.to_bytes(2,'little')+bytes.fromhex('833028f0')
        self.flash[COMMIT_READ-2:COMMIT_READ+8] = second
        self.flash[REPEAT_START:REPEAT_START+10] = second
        self.code = {
            LOOKAHEAD_START: (2,'cli',(),''),
            LOOKAHEAD_READ: (4,'lds',('r24',hex(address)),''),
            LOOKAHEAD_READ+4: (2,'cpi',('r24','0x03'),''),
            LOOKAHEAD_READ+6: (2,'brcc',('.+2',),''),
            LOOKAHEAD_READ+8: (2,'rjmp',('.+4',),''),
            COMMIT_READ-2: (2,'cli',(),''),
            COMMIT_READ: (4,'lds',('r24',hex(address)),''),
            COMMIT_READ+4: (2,'cpi',('r24','0x03'),''),
            COMMIT_READ+6: (2,'brcs',('.+10',),''),
            REPEAT_START: (2,'cli',(),''),
            REPEAT_READ: (4,'lds',('r24',hex(address)),''),
            REPEAT_READ+4: (2,'cpi',('r24','0x03'),''),
            REPEAT_READ+6: (2,'brcs',('.+10',),''),
        }

    def addr(self, name):
        return self.symbols[name]


class Memory:
    def __init__(self):
        self.img, self.mem, self.r = Image(), bytearray(0x2200), bytearray(32)
        self.return_stack, self.sp = [], 0x2000
        self.edges, self.read_calls = [], []
        self.sreg = 0

    def get(self, address, size=1, signed=False):
        return int.from_bytes(self.mem[address:address + size], 'little', signed=signed)

    def put(self, address, value, size=1):
        self.mem[address:address + size] = (value & ((1 << (size*8))-1)).to_bytes(size, 'little')

    def symget(self, name, size=1, offset=0, signed=False):
        return self.get(self.img.addr(name)+offset, size, signed)

    def read(self, address):
        self.read_calls.append(address)
        return self.get(address)

    def flag(self, flag):
        return (self.sreg >> flag) & 1

    def fingerprint(self):
        return bytes(self.mem),bytes(self.r),self.sp,self.sreg,tuple(self.return_stack),tuple(self.edges)


def fill_slot(c, slot, primary, end=0):
    p = c.img.addr('PrintLine::queue') + slot*pl.SLOT_SIZE
    c.put(p, 1); c.put(p+2, 0); c.put(p+3, 0x1f)
    c.put(p+4, primary, 4); c.put(p+pl.REMAINING, primary, 4)
    c.put(p+pl.V_MAX, 5000, 2); c.put(p+pl.V_END, end, 2)
    c.put(p+pl.ACCELERATION, 1000, 4)


def fixture(e_primary=False, prefix_count=3):
    c = Memory(); base = c.img.addr('PrintLine::queue'); q = base+pl.QUEUE_METADATA
    c.put(c.img.addr('tempController'), 0xc00, 2)
    next_slot = pl.QUEUE_CAPACITY-1 if prefix_count == pl.QUEUE_CAPACITY else 1
    start = (next_slot-prefix_count) % pl.QUEUE_CAPACITY
    c.put(q+2, start); c.put(q+3, next_slot); c.put(q+4, prefix_count)
    prefixes = []
    for i in range(prefix_count):
        slot = (start+i) % pl.QUEUE_CAPACITY
        fill_slot(c, slot, 2)
        if e_primary:
            p = base+slot*pl.SLOT_SIZE
            c.put(p+2, 3); c.put(p+3, 0x8f); c.put(p+4, 0, 4); c.put(p+16, 2, 4)
        prefixes.append(dict(generation=i-prefix_count, slot=slot, deltaSigned=[0, 0, 0, 2] if e_primary else [2, 0, 0, 0],
                             primarySteps=2, primaryAxis=3 if e_primary else 0, leadGain=0, maximumRateUpper=5000))
    manifest = G1Manifest((dict(line=1, fields={'x': 1.0}), dict(line=2, fields={'x': 1.0})))
    expected = [dict(line=1, deltaSigned=[1, 0, 0, 0], endpointXYZ=[2*prefix_count+1, 0, 0],
                     primarySteps=1, primaryAxis=0, leadGain=0, maximumRateUpper=5000,
                     requestedESteps=0.0, ePlannerHex='00'*12),
                dict(line=2, deltaSigned=[0, 0, 0, 0], endpointXYZ=[2*prefix_count+1, 0, 0],
                     primarySteps=0, primaryAxis=3, leadGain=0, maximumRateUpper=5000,
                     requestedESteps=0.0, ePlannerHex='00'*12)]
    for row in expected:
        row['moveTargetHex'] = (struct.pack('<f', 1.) + bytes(44)).hex()
    clock = SimpleNamespace(vector=None, instruction_pc=0x10000, cycle=1)
    clock.now = lambda: clock.cycle
    tokens = ManifestPlannerForeground.EXTRA_CALLS + ManifestPlannerForeground.COST_CALLS
    calls = {0x20000+i*100: dict(name=token, completed=[]) for i, token in enumerate(tokens)}
    calls[LOOKAHEAD_START]['name'] = LOOKAHEAD_NAME
    assert GRID_START not in calls
    calls[GRID_START] = dict(name=GRID_NAME, completed=[])
    active = [dict(command=dict(kind='execute', decoded=dict(g=1, line=1))),
              dict(planner=dict(kind=ManifestPlannerForeground.EXTRA_CALLS[1])),
              dict(planner=dict(kind=ManifestPlannerForeground.EXTRA_CALLS[3]))]
    fg = SimpleNamespace(c=c, clock=clock, commands=SimpleNamespace(manifest=manifest), calls=calls, active=active, mask_start=0)
    if prefix_count < pl.QUEUE_CAPACITY:
        fill_slot(c, 1, 1)
        c.put(base+pl.SLOT_SIZE, 0)  # prepared unpublished slot, not ready/fixed
    observer = ManifestPlannerForeground(fg, {}, expected, prefixes)
    def write(address, value, vector=None):
        clock.vector = vector; clock.cycle += 1
        old = c.get(address)
        c.put(address, value)
        for (port, bit), axis in c.img.step_pins.items():
            if port == address and (old ^ value) & (1 << bit):
                c.edges.append((axis, (value >> bit) & 1, clock.cycle))
        observer.store(address, value)
    return observer, c, clock, write


def rejects(action):
    try:
        action()
    except AssertionError:
        return
    raise AssertionError('observer accepted an invalid lifecycle trace')


def entered_lookahead():
    o,c,clock,write = fixture()
    c.return_stack = [0x20200]
    row = dict(function=LOOKAHEAD_START,start=10,returnPc=c.return_stack[-1],depth=0)
    o.fg.active = [o.fg.active[0], o.fg.active[1], row]
    clock.cycle = 10; clock.instruction_pc = LOOKAHEAD_START
    o.enter(row)
    clock.cycle = 12; clock.instruction_pc = LOOKAHEAD_READ
    return o,c,clock,row,write


def commit_read(o,c,clock):
    clock.vector = None; clock.instruction_pc = COMMIT_READ; clock.cycle += 2
    return c.read(o.queue+4)


def publish_endpoint(o,c,clock,write,rate=30):
    for pc,offset,value in zip(STORE_PCS,(pl.V_END,pl.V_END+1,0),(rate&255,rate>>8,3)):
        clock.instruction_pc = pc
        write(o.base+offset,value)
    p = o.base+o.write_index*pl.SLOT_SIZE
    write(p+pl.V_START,rate&255); write(p+pl.V_START+1,rate>>8)


def return_lookahead(o,c,clock,row,write):
    clock.vector = None; clock.instruction_pc = LOOKAHEAD_START+40
    p = o.base+o.write_index*pl.SLOT_SIZE
    write(p,c.get(p)|5); write(p+1,c.get(p+1)&~128)
    c.return_stack = []; c.sp += 3
    clock.cycle = max(20,clock.cycle+8); row['end'] = clock.cycle
    o.returned(row)


def lookahead_read_controls():
    """Both real callbacks and publication; synthetic, not linked evidence."""
    controls = []
    def reject(name, action):
        rejects(action); controls.append(name)
    o,c,clock,row,write = entered_lookahead()
    before = c.fingerprint()
    assert c.read(o.queue+4) == 3
    assert c.read_calls == [o.queue+4] and c.fingerprint() == before
    record = row['planner']['lookahead']
    assert record['selection'] == dict(cycle=12,pc=LOOKAHEAD_READ,address=o.queue+4,value=3,
        interruptsEnabled=False,binding=lookahead_guard_layout(c.img,LOOKAHEAD_NAME)['selection'])
    before = c.fingerprint()
    assert commit_read(o,c,clock) == 3 and c.fingerprint() == before
    publish_endpoint(o,c,clock,write)
    return_lookahead(o,c,clock,row,write)
    assert record['outcome'] == dict(admitted=True,reason='committed')
    assert o.calls[-1]['lookahead'] == record and len(c.read_calls) == 2
    assert len(record['publication']['stores']) == 3
    assert validate_tail_publication(record['publication'],record,[(13,25)]) == (13,25)
    # The first genuine count can already be lower than call-entry occupancy.
    o,c,clock,row,write = entered_lookahead()
    select_front(o,c,clock,write); drain_front(o,c,clock,write)
    clock.vector=None;clock.instruction_pc=LOOKAHEAD_READ;clock.cycle+=1
    before=c.fingerprint(); assert c.read(o.queue+4)==2 and c.fingerprint()==before
    return_lookahead(o,c,clock,row,write)
    assert row['planner']['lookahead']['outcome'] == dict(admitted=False,reason='protected-count')
    assert c.read_calls == [o.queue+4]
    # A retirement after the first read must be decided by the second read.
    o,c,clock,row,write = entered_lookahead(); c.read(o.queue+4)
    select_front(o,c,clock,write); drain_front(o,c,clock,write)
    assert commit_read(o,c,clock)==2
    return_lookahead(o,c,clock,row,write)
    assert row['planner']['lookahead']['outcome'] == dict(admitted=False,reason='lost-admission')
    assert row['planner']['lookahead']['newestAfter']['startRate']==0 and not o.tail_transactions
    # Every deliberate early exit retains only the actual selection read.
    for name,offset,value in (('fixed-newest',pl.SLOT_SIZE,2),('ineligible-tail',0,3),
                              ('ineligible-tail',1,1),('ineligible-tail',pl.TASK,1),
                              ('ineligible-tail',0,0),('incompatible-pair',pl.SLOT_SIZE+3,0x8f)):
        o,c,clock,row,write = entered_lookahead(); c.put(o.base+offset,value)
        c.read(o.queue+4); return_lookahead(o,c,clock,row,write)
        assert row['planner']['lookahead']['outcome']==dict(admitted=False,reason=name)
    o,c,clock,row,write = entered_lookahead(); c.read(o.queue+4)
    reject('duplicate_selection_read',lambda:c.read(o.queue+4))
    o,c,clock,row,write = entered_lookahead()
    reject('missing_selection_read',lambda:return_lookahead(o,c,clock,row,write))
    o,c,clock,row,write = entered_lookahead(); c.read(o.queue+4)
    reject('missing_commit_read_for_compatible_pair',lambda:return_lookahead(o,c,clock,row,write))
    o,c,clock,row,write = entered_lookahead(); c.read(o.queue+4); commit_read(o,c,clock)
    reject('duplicate_commit_read',lambda:commit_read(o,c,clock))
    o,c,clock,row,write = entered_lookahead(); c.sreg = 128
    reject('unmasked_selection_read',lambda:c.read(o.queue+4))
    o,c,clock,row,write = entered_lookahead(); c.read(o.queue+4); c.sreg=128
    reject('unmasked_commit_read',lambda:commit_read(o,c,clock))
    def wrong_access(address_delta=0,pc_delta=0):
        o,c,clock,row,write = entered_lookahead();clock.instruction_pc += pc_delta
        c.read(o.queue+4+address_delta);return_lookahead(o,c,clock,row,write)
    reject('wrong_guard_read_pc',lambda:wrong_access(pc_delta=2))
    reject('wrong_guard_read_address',lambda:wrong_access(address_delta=1))
    o,c,clock,row,write = entered_lookahead();clock.vector=17
    reject('nested_irq_cannot_supply_foreground_guard',lambda:c.read(o.queue+4))
    o,c,clock,row,write = entered_lookahead()
    reject('commit_cannot_precede_selection',lambda:commit_read(o,c,clock))
    o,c,clock,row,write = entered_lookahead();c.put(o.base,3);c.read(o.queue+4)
    reject('commit_after_ineligible_tail',lambda:commit_read(o,c,clock))
    def bad_layout(change):
        img=Image();change(img);lookahead_guard_layout(img,LOOKAHEAD_NAME)
    reject('guard_flash_disagrees_with_decoding',lambda:bad_layout(
        lambda img:img.flash.__setitem__(LOOKAHEAD_READ,0x90)))
    reject('guard_without_cli',lambda:bad_layout(
        lambda img:img.code.__setitem__(LOOKAHEAD_START,(2,'nop',(),''))))
    reject('guard_wrong_count_address',lambda:bad_layout(
        lambda img:img.code.__setitem__(LOOKAHEAD_READ,(4,'lds',('r24','0x1234'),''))))
    reject('guard_wrong_compare_register',lambda:bad_layout(
        lambda img:(img.code.__setitem__(LOOKAHEAD_READ+4,(2,'cpi',('r25','0x03'),'')),
                    img.flash.__setitem__(slice(LOOKAHEAD_READ+4,LOOKAHEAD_READ+6),bytes.fromhex('9330')))))
    reject('guard_wrong_compare_constant',lambda:bad_layout(
        lambda img:(img.code.__setitem__(LOOKAHEAD_READ+4,(2,'cpi',('r24','0x02'),'')),
                    img.flash.__setitem__(slice(LOOKAHEAD_READ+4,LOOKAHEAD_READ+6),bytes.fromhex('8230')))))
    reject('guard_wrong_conditional_branch',lambda:bad_layout(
        lambda img:img.code.__setitem__(LOOKAHEAD_READ+6,(2,'brcs',('.+2',),''))))
    reject('guard_wrong_false_branch',lambda:bad_layout(
        lambda img:img.code.__setitem__(LOOKAHEAD_READ+8,(2,'nop',(),''))))
    def third_load(img):
        address=img.addr('PrintLine::queue')+pl.QUEUE_METADATA+4
        img.code[LOOKAHEAD_START+48]=(4,'lds',('r24',hex(address)),'')
        img.flash[LOOKAHEAD_START+48:LOOKAHEAD_START+52]=bytes.fromhex('8091')+address.to_bytes(2,'little')
    reject('ambiguous_guard_count_load',lambda:bad_layout(third_load))
    bindings=lookahead_guard_layout(Image(),LOOKAHEAD_NAME)
    bad=dict(bindings['selection'],bytes=10)
    reject('long_guard_crosses_function_end',lambda:validate_lookahead_guard_binding(bad))
    print('Lookahead reads: forwarded once, unchanged CPU/RAM, selection3/commit2 and explicit skips; rejected:',', '.join(controls))
    return controls


def select_front(observer, c, clock, write, expected=-3):
    clock.instruction_pc = observer.activation_range[0]
    pointer = observer.base + observer.read_index*pl.SLOT_SIZE
    write(observer.queue, pointer & 255, 17)
    write(observer.queue+1, pointer >> 8, 17)
    write(observer.direction_owner, 1, 17)
    assert observer.active_generation == expected


def drain_front(observer, c, clock, write):
    """Two actual synthetic X edges, then a distinct retirement vector."""
    p = observer.base + observer.read_index * pl.SLOT_SIZE
    while c.get(p+pl.REMAINING, 4):
        c.edges = []
        before = observer.before_vector()
        write(p+pl.REMAINING, c.get(p+pl.REMAINING, 4)-1, 17)
        write(0x31, 1, 17); write(0x31, 0, 17)
        xy = c.img.addr('Printer::xyMotion')
        c.put(xy, c.get(xy, 4)+1, 4); c.put(xy+8, c.get(xy+8, 4)+1, 4)
        observer.after_vector(before, 0, clock)
    c.edges = []
    before = observer.before_vector()
    write(observer.queue+2, (observer.read_index+1) % pl.QUEUE_CAPACITY, 17)
    write(observer.queue, 0, 17); write(observer.queue+1, 0, 17)
    write(observer.queue+4, observer.count-1, 17)
    observer.after_vector(before, 0, clock)


def ring_controls():
    # The 36-owner energy witness no longer reuses a full-size ring.
    # Wrap both metadata indexes, replacing only the first retired slot.
    last = pl.QUEUE_CAPACITY-1
    o, c, clock, write = fixture(prefix_count=pl.QUEUE_CAPACITY)
    assert o.count == pl.QUEUE_CAPACITY and o.read_index == o.write_index == last
    for i in range(pl.QUEUE_CAPACITY):
        assert o.read_index == (last+i) % pl.QUEUE_CAPACITY
        select_front(o, c, clock, write, expected=i-pl.QUEUE_CAPACITY)
        drain_front(o, c, clock, write)
        if not i:
            fill_slot(c, last, 1)
            write(o.queue+3, 0)
            write(o.queue+4, pl.QUEUE_CAPACITY)
            assert o.slots[last] == 1 and o.generations[-pl.QUEUE_CAPACITY]['retirementCycle'] is not None
    assert o.count == 1 and o.read_index == last and list(o.fifo) == [1]
    select_front(o, c, clock, write, expected=1)
    drain_front(o, c, clock, write)
    assert not o.count and not o.fifo and o.read_index == o.write_index == 0


def main():
    ring_controls()
    passed = 0
    for slot in (pl.QUEUE_CAPACITY-2, pl.QUEUE_CAPACITY-1):
        o, c, clock, write = fixture()
        select_front(o, c, clock, write)
        rejects(lambda: write(o.base+slot*pl.SLOT_SIZE+4, 3))
        passed += 1
    o, c, clock, write = fixture()
    rejects(lambda: write(o.base+4,3))  # Published tail without either admission.
    passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4)
    rejects(lambda: write(o.base+pl.V_END,30));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    rejects(lambda: write(o.base+pl.V_MAX,7));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    publish_endpoint(o,c,clock,write);return_lookahead(o,c,clock,row,write)
    assert o.pending_tail_commit is None and len(o.tail_transactions)==1
    assert o.generations[-1]['latest']['endRate']==30
    valid_record=row['planner']['lookahead']
    transaction=valid_record['publication']
    # The former blocked-tail3->2->1 exception is now forbidden: a second
    # read at2 rejects before either old endpoint byte may be stored.
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4)
    select_front(o,c,clock,write);drain_front(o,c,clock,write)
    select_front(o,c,clock,write,-2);assert commit_read(o,c,clock)==2
    rejects(lambda: write(o.base+pl.V_END,30));passed += 1
    o,c,clock,row,write = entered_lookahead()
    select_front(o,c,clock,write);drain_front(o,c,clock,write)
    clock.vector=None;clock.instruction_pc=LOOKAHEAD_READ;clock.cycle+=1;c.read(o.queue+4)
    rejects(lambda: commit_read(o,c,clock));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    c.sreg=128;rejects(lambda: write(o.base+pl.V_END,30));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    o.fg.active[0]['command']['decoded']['line']=2
    rejects(lambda: write(o.base+pl.V_END,30));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    o.generations[-1]['activationCycle']=clock.cycle
    rejects(lambda: write(o.base+pl.V_END,30));passed += 1
    for offsets in ((pl.V_END,), (pl.V_END,pl.V_END+1), (0,pl.V_END)):
        o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
        for offset in offsets:write(o.base+offset,3 if offset==0 else 0)
        rejects(lambda:return_lookahead(o,c,clock,row,write));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    write(o.base+pl.V_END,30)
    rejects(lambda:write(o.base+pl.V_END,30));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4);commit_read(o,c,clock)
    rejects(lambda:write(o.base+1,128));passed += 1
    # Individually masked bytes cannot substitute for one continuous mask.
    split=transaction['stores'][1]['cycle']
    rejects(lambda:validate_tail_publication(transaction,valid_record,
        [(transaction['start']-1,split),(split,transaction['end']+1)]));passed += 1
    o,c,clock,row,write = entered_lookahead();c.read(o.queue+4)
    select_front(o,c,clock,write);drain_front(o,c,clock,write);commit_read(o,c,clock)
    write(o.base+o.write_index*pl.SLOT_SIZE+pl.V_START,30)
    rejects(lambda:return_lookahead(o,c,clock,row,write));passed += 1
    # An already activated generation cannot be counted a second time.
    o, c, clock, write = fixture()
    select_front(o, c, clock, write)
    rejects(lambda: write(o.direction_owner, 1, 17))
    passed += 1
    o, c, clock, write = fixture()
    select_front(o, c, clock, write)
    write(o.queue+2, pl.QUEUE_CAPACITY-1, 17)
    write(o.queue, 0, 17); write(o.queue+1, 0, 17)
    rejects(lambda: write(o.queue+4, 2, 17))  # Nonzero remaining work.
    passed += 1
    o, c, clock, write = fixture()
    fill_slot(c, 1, 1)
    write(o.queue+3, 2); write(o.queue+4, 4)
    assert o.slots[1] == 1 and [r['generation'] for r in o.publications] == [1]
    assert list(o.fifo) == [-3, -2, -1, 1]
    # A new physical slot cannot publish the same logical generation twice.
    fill_slot(c, 2, 1)
    write(o.queue+3, 3)
    rejects(lambda: write(o.queue+4, 5))
    passed += 1
    o, c, clock, write = fixture()
    o.fg.active[0]['command']['decoded']['line'] = 2
    fill_slot(c, 1, 1)
    write(o.queue+3, 2)
    rejects(lambda: write(o.queue+4, 4))  # Declared NoMotion must not publish.
    passed += 1
    # A valid NoMotion return still has to publish the complete logical state.
    o, c, clock, write = fixture()
    c.put(c.img.addr('Printer::cartesianPlanner'), 7, 4)
    target = c.img.addr('Printer::moveTarget')
    c.mem[target:target+48] = bytes.fromhex(o.expected[2]['moveTargetHex'])
    c.r[24] = 1
    row = dict(start=10, end=20, _plannerContext=([], c.sp),
               planner=dict(kind=o.EXTRA_CALLS[1], line=2, publicationsBefore=0))
    o.returned(row)
    assert o.logical_commits == [dict(line=2, cycle=20, endpointXYZ=[7, 0, 0],
                                     extrusionPlannerHex='00'*12,
                                     moveTargetHex=o.expected[2]['moveTargetHex'], published=False)]
    c.r[24] = 0
    row = dict(start=9, end=21, _plannerContext=([], c.sp),
               planner=dict(kind=o.EXTRA_CALLS[0], line=2))
    o.returned(row)
    assert o.calls[-1]['returnValue'] == 0
    c.r[24] = 1
    bad = dict(start=9, end=21, _plannerContext=([], c.sp),
               planner=dict(kind=o.EXTRA_CALLS[0], line=2))
    rejects(lambda: o.returned(bad))
    passed += 1
    # Cartesian integer endpoints alone miss a dropped substep modal write.
    # Retained target, remainder, offsets and jog flags must all match.
    for offset in range(48):
        o, c, clock, write = fixture()
        c.put(c.img.addr('Printer::cartesianPlanner'), 7, 4)
        target = c.img.addr('Printer::moveTarget')
        c.mem[target:target+48] = bytes.fromhex(o.expected[2]['moveTargetHex'])
        c.mem[target+offset] ^= 1
        c.r[24] = 1
        bad = dict(start=10, end=20, _plannerContext=([], c.sp),
                   planner=dict(kind=o.EXTRA_CALLS[1], line=2, publicationsBefore=0))
        rejects(lambda: o.returned(bad))
        passed += 1
    for e_primary in (False, True):
        o, c, clock, write = fixture(e_primary=e_primary)
        select_front(o, c, clock, write)
        before = o.before_vector()
        write(o.base+o.read_index*pl.SLOT_SIZE+pl.REMAINING, 1, 17)
        if not e_primary:
            write(0x31, 1, 17); write(0x31, 0, 17)
            c.put(c.img.addr('Printer::xyMotion'), 1, 4)
            c.put(c.img.addr('Printer::xyMotion')+8, 1, 4)
        observed = o.after_vector(before, 0, clock)
        assert observed['primarySlots'] == 1 and observed['nominalEDelta'] == int(e_primary)
        assert observed['physicalXYZ'] == ([0, 0, 0] if e_primary else [1, 0, 0])
    o, c, clock, write = fixture()
    select_front(o, c, clock, write)
    before = o.before_vector()
    write(o.base+o.read_index*pl.SLOT_SIZE+pl.REMAINING, 1, 17)
    c.put(c.img.addr('Printer::xyMotion'), 1, 4)
    c.put(c.img.addr('Printer::xyMotion')+8, 1, 4)
    rejects(lambda: o.after_vector(before, 0, clock))  # Numerical ledgers cannot substitute for a STEP pulse.
    passed += 1
    check_e_publication(17, 1, True, 8192, 1000, 0, 125, [1, 125], pending=0)
    check_e_publication(17, -1, False, 8192, 1000, 125, 0, [-1, -125], pending=0)
    check_e_publication(21, 0, True, 8192, 1000, 125, 125, [], pending=None)
    # Wrong lead and matching debt stores conserve balance, but violate the
    # independent profile target. Non-Timer1 vectors never own additions.
    rejects(lambda: check_e_publication(17, 1, True, 8192, 1000, 0, 126, [1, 126], pending=0))
    rejects(lambda: check_e_publication(17, 0, False, 8192, 1000, 0, 125, [125], pending=0))
    rejects(lambda: check_e_publication(21, 0, True, 8192, 1000, 0, 125, [125], pending=None))
    rejects(lambda: check_e_publication(21, 1, True, 8192, 1000, 125, 125, [1], pending=None))
    passed += 4
    # Same 1.907-step target, same old lead. Even a single nested
    # service from +1 to 0 changes the required setter argument.
    for balance, wanted, wrong in ((1, 1, 2), (0, 2, 1), (-1, 2, 1)):
        check_e_publication(17, 1, True, 1250, 100, 4, wanted,
                            [1, wanted-4], pending=balance)
        rejects(lambda: check_e_publication(17, 1, True, 1250, 100, 4, wrong,
                                             [1, wrong-4], pending=balance))
        passed += 1
    # A quiet vector retains its old lead even with positive pending work.
    check_e_publication(17, 0, True, 1250, 100, 2, 2, [], pending=None)
    rejects(lambda: check_e_publication(17, 0, True, 1250, 100, 2, 1, [-1], pending=None))
    passed += 1
    # IRQ holes and nested services must not inflate a fixed-window total.
    f = dict(foregroundSlices=[(0, 10), (20, 40)], completedCalls={
        'UIDisplay::serviceDisplay()': [dict(start=30, end=39)],
        'GCodeInput::serviceEmergencyInput()': [dict(start=2, end=5), dict(start=31, end=35)]})
    commands = dict(executions=[dict(start=20, end=30)],
                    frameCalls=[dict(start=1, end=8)], spanCalls=[])
    irqs = [dict(start=10, end=20, nested=False)]
    partition = attribute_window(f, commands, irqs, 0, 40)
    assert partition['exclusiveObservedCycles'] == dict(
        foregroundResidual=4, frameProcessing=7, irq=10, g1Execution=10, lcd=5, emergencyPreview=4)
    rejects(lambda: attribute_window(f, commands, [], 0, 40))
    f['foregroundSlices'].append((0, 1))
    rejects(lambda: attribute_window(f, commands, irqs, 0, 40))
    passed += 2
    assert passed == 81
    admission_controls = lookahead_read_controls()
    assert len(admission_controls) == 20
    print('G1 queue witness: two-guard publication/NoMotion/X-primary/E-primary controls and 81 invalid ownership/lifecycle/retained-target/lead/accounting traces rejected; synthetic observer test only')


if __name__ == '__main__':
    main()
