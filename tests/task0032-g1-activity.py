#!/usr/bin/env python3
"""Finite passive activity ownership controls; optional actual linked layout.

The default instruction fixture is a reviewed RF1000 AVR-format fragment, not
firmware execution. --archive checks the layout against an actual image.
"""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools/task0032'), str(ROOT / 'tools/avr-motion-diagnostics')]
from foreground_fixture import Foreground, same_observed_call
from g1_activity_witness import G1ActivityWitness, check_activity_partition, standby_layout
from g1_manifest import G1Manifest, ManifestCommandForeground, expected_motion
from linked_motion import Image
from printline_layout import QUEUE_CAPACITY


def reject(action):
    try:
        action()
    except AssertionError:
        return
    raise AssertionError('negative control was accepted')


def instruction_fixture():
    names = {
        'servicePrintFeatures()': (0x27988, 2518), 'millis': (0x123e0, 24),
        'handleStartStandby(unsigned long)::{lambda()#1}::operator()() const [clone .isra.6]': (0x27854, 74),
        'PrintLine::waitForFreeLine()': (0x2eb38, 42),
        'Commands::checkForPeriodicalActions(FirmwareState)': (0x12cf0, 356),
        'loopFeatures()': (0x2835e, 92), 'Printer::inactivity': (0x800429, 9),
    }
    instructions = (
        (0x27ade, 4, 'call', ('0x123e0',)),
        (0x27ae2, 2, 'movw', ('r4', 'r22')),
        (0x27ae4, 2, 'movw', ('r6', 'r24')),
        (0x27ae6, 4, 'call', ('0x27854',)),
        (0x27aea, 2, 'and', ('r24', 'r24')),
        (0x27aec, 2, 'brne', ('.+2',)),
        (0x27aee, 2, 'rjmp', ('.+514',)),
        (0x27af0, 4, 'sts', ('0x0429', 'r4')),
        (0x27af4, 4, 'sts', ('0x042a', 'r5')),
        (0x27af8, 4, 'sts', ('0x042b', 'r6')),
        (0x27afc, 4, 'sts', ('0x042c', 'r7')),
    )
    image = SimpleNamespace(symbols={n: pc for n, (pc, _) in names.items()},
                            sizes={n: size for n, (_, size) in names.items()},
                            code={pc: (size, op, args, '') for pc, size, op, args in instructions})
    image.addr = lambda name: image.symbols[name] & 0xffff
    return image


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive', type=Path)
    ap.add_argument('--board', choices=('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44'), default='RF1000')
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    image = Image(args.archive, args.board) if args.archive else instruction_fixture()
    layout = standby_layout(image, image.addr('Printer::inactivity'))
    if args.archive is None:
        assert layout['owner'] == 0x27988 and layout['clockReturn'] == 0x27ae2
        assert layout['storePcs'] == [0x27af0, 0x27af4, 0x27af8, 0x27afc]
    layout_mutations = []
    for name, pc, replacement in (
            ('wrong millis target', 0x27ade, (4, 'call', ('0x123e2',), '')),
            ('wrong active target', 0x27ae6, (4, 'call', ('0x27856',), '')),
            ('wrong condition target', 0x27aec, (2, 'brne', ('.+0',), '')),
            ('wrong low ABI source', 0x27ae2, (2, 'movw', ('r4', 'r20'), '')),
            ('wrong high ABI source', 0x27ae4, (2, 'movw', ('r6', 'r22'), '')),
            ('wrong stored register', 0x27af4, (4, 'sts', ('0x042a', 'r4'), '')),
            ('wrong stored address', 0x27afc, (4, 'sts', ('0x042d', 'r7'), ''))):
        fixture = instruction_fixture()
        fixture.code[pc] = replacement
        reject(lambda fixture=fixture: standby_layout(fixture, 0x429))
        layout_mutations.append(name)
    fixture = instruction_fixture()
    fixture.code.update({pc + 0x400: instruction for pc, instruction in list(fixture.code.items())})
    reject(lambda: standby_layout(fixture, 0x429))
    layout_mutations.append('ambiguous second quartet')
    observer = ManifestCommandForeground.__new__(ManifestCommandForeground)
    observer.manifest = G1Manifest([dict(line=i, fields={'x': i / 4}) for i in (1, 2)])
    observer.expected_motion = expected_motion((1, 2), [dict(line=1, primarySteps=1), dict(line=2, primarySteps=0)])
    observer.initial_modal = dict(mode='absolute', feed='fixed')
    observer.modal = lambda: dict(observer.initial_modal)
    observer.fg = SimpleNamespace(peripherals=SimpleNamespace(get=lambda name, size: 300))
    observer.inactivity = 500
    observer.c = SimpleNamespace(return_stack=[1234], sp=8000)
    observer.executed = []
    observer.activity = SimpleNamespace(returned=lambda row: None,
        finish=lambda row: check_activity_partition(row, layout))

    def base():
        return dict(start=100, end=900, _commandContext=([1234], 8000),
            command=dict(kind='execute', decoded=dict(g=1, line=2), modal=dict(observer.initial_modal),
                         startMs=237, startActivityMs=236, lastActivityMs=236,
                         activityStores=[], standbyActivityCalls=[]))

    def direct(row, stamp=250):
        row['command']['activityStores'].extend(dict(cycle=800 + 2*i, offset=i,
            value=(stamp >> (8*i)) & 255, pc=0x30000 + 4*i, owner='command') for i in range(4))
        row['command']['lastActivityMs'] = stamp

    def nested(row):
        context = dict(storeIndices=[0, 1, 2, 3])
        for depth, (role, start, end) in enumerate((('wait', 110, 700), ('periodic', 120, 600),
                ('features', 130, 590), ('owner', 140, 580), ('clock', 150, 160)), 2):
            context[role] = dict(pc=layout[role], start=start, end=end, depth=depth, returnPc=0x1000+depth)
        context['wait']['countAtEntry'] = QUEUE_CAPACITY
        context['clock'].update(returnPc=layout['clockReturn'], stamp=249)
        row['command']['standbyActivityCalls'] = [context]
        row['command']['activityStores'] = [dict(cycle=200 + 2*i, offset=i,
            value=(249 >> (8*i)) & 255, pc=layout['storePcs'][i], owner='standby',
            standbyCall=0, queueCount=QUEUE_CAPACITY, memoryQueueCount=QUEUE_CAPACITY) for i in range(4)]
        row['command']['lastActivityMs'] = 249
        return row

    def verify(row):
        row = deepcopy(row)
        observer.c.get = lambda address, size: row['command']['lastActivityMs']
        observer.returned(row)

    ordinary = base()
    waiting = nested(base())
    published = base(); published['command']['decoded']['line'] = 1; direct(published)
    waited_publication = nested(base()); waited_publication['command']['decoded']['line'] = 1; direct(waited_publication)
    positive = [('direct NoMotion', ordinary), ('nested standby NoMotion', waiting),
                ('direct Published', published), ('nested standby then Published', waited_publication)]
    # A same-value standby refresh is legitimate but a direct NoMotion write is not.
    same = deepcopy(waiting); same['command']['startActivityMs'] = 249
    positive.append(('same-value proven standby', same))
    positive_count = deepcopy(waiting)
    for store in positive_count['command']['activityStores']:
        store['queueCount'] = store['memoryQueueCount'] = 1
    positive.append(('positive queue at writer after drain', positive_count))
    for _, row in positive:
        verify(row)

    mutations = []
    def change(name, source, action):
        row = deepcopy(source); action(row); mutations.append((name, row))
    def context(row): return row['command']['standbyActivityCalls'][0]
    def stores(row): return row['command']['activityStores']
    for role in ('wait', 'periodic', 'features', 'owner', 'clock'):
        change('wrong '+role+' PC', waiting, lambda row, role=role: context(row)[role].update(pc=layout[role]+2))
    change('wrong clock return', waiting, lambda r: context(r)['clock'].update(returnPc=layout['clockReturn']+2))
    change('writer outside wait', waiting, lambda r: context(r)['wait'].update(end=180))
    change('owner outside feature call', waiting, lambda r: context(r)['owner'].update(start=125))
    change('wrong nesting depth', waiting, lambda r: context(r)['owner'].update(depth=3))
    change('not initially full', waiting, lambda r: context(r)['wait'].update(countAtEntry=QUEUE_CAPACITY-1))
    change('old capacity is not full', waiting, lambda r: context(r)['wait'].update(countAtEntry=24))
    change('count exceeds ring', waiting, lambda r: stores(r)[0].update(
        queueCount=QUEUE_CAPACITY+1, memoryQueueCount=QUEUE_CAPACITY+1))
    change('timestamp mismatch', waiting, lambda r: context(r)['clock'].update(stamp=250))
    change('writer byte mismatch', waiting, lambda r: stores(r)[0].update(value=248))
    change('unknown writer PC', waiting, lambda r: stores(r)[0].update(pc=layout['storePcs'][0]+2))
    change('writer outside owner', waiting, lambda r: stores(r)[0].update(cycle=600))
    change('write before sample return', waiting, lambda r: stores(r)[0].update(cycle=150))
    change('missing byte', waiting, lambda r: stores(r).pop())
    change('duplicate offset', waiting, lambda r: stores(r)[3].update(offset=2))
    change('reordered quartet', waiting, lambda r: stores(r).reverse())
    change('missing proof', waiting, lambda r: r['command'].update(standbyActivityCalls=[]))
    change('duplicate store assignment', waiting, lambda r: context(r).update(storeIndices=[0, 1, 2, 2]))
    change('wrong context ownership', waiting, lambda r: stores(r)[0].update(standbyCall=1))
    change('unassigned standby store', waiting, lambda r: stores(r).append(deepcopy(stores(r)[3])))
    change('inactive queue', waiting, lambda r: stores(r)[0].update(queueCount=0, memoryQueueCount=0))
    change('queue shadow mismatch', waiting, lambda r: stores(r)[0].update(memoryQueueCount=QUEUE_CAPACITY-1))
    change('direct NoMotion write', ordinary, direct)
    change('same-value direct NoMotion write', ordinary, lambda r: direct(r, 236))
    change('changed NoMotion without write', ordinary, lambda r: r['command'].update(lastActivityMs=237))
    change('missing direct Published write', waiting, lambda r: r['command']['decoded'].update(line=1))
    change('extra direct Published byte', published, lambda r: stores(r).append(deepcopy(stores(r)[3])))
    change('reordered direct Published quartet', published, lambda r: stores(r).reverse())
    change('direct publication during wait', waited_publication, lambda r: stores(r)[4].update(cycle=500))
    for _, row in mutations:
        reject(lambda row=row: verify(row))

    # The same physical frame may revisit its entry; a deeper recursive call,
    # different caller or different function remains a new call observation.
    active = [dict(function=0x1234, returnPc=0x2222, depth=1)]
    assert same_observed_call(active, 0x1234, [0x1111, 0x2222])
    assert not same_observed_call(active, 0x1234, [0x1111, 0x2222, 0x2222])
    assert not same_observed_call(active, 0x1234, [0x1111, 0x3333])
    assert not same_observed_call(active, 0x4321, [0x1111, 0x2222])
    assert not same_observed_call([], 0x1234, [0x1111, 0x2222])
    assert not same_observed_call(active, 0x1234, [])

    # Exercise the actual boundary wiring: entry backedge, recursive same-PC
    # call with the same return address but deeper stack, and a later fresh
    # call after the original frame really returned must yield 3 completions.
    cpu = SimpleNamespace(return_stack=[0x1111, 0x2222], flag=lambda bit: False,
                          r=bytearray(32), img=SimpleNamespace(code={}))
    clock = SimpleNamespace(tick=10)
    clock.now = lambda: clock.tick
    foreground = Foreground.__new__(Foreground)
    foreground.c = cpu; foreground.clock = clock; foreground.scope_ms = 1
    foreground.peripherals = SimpleNamespace(get=lambda name, size: 0)
    foreground.calls = {0x1234: dict(name='physicalFrameFixture', completed=[])}
    foreground.active = []; foreground.head = 0x7777; foreground.feed = 0x8888
    foreground.fifo_peek = None; foreground.dms = None; foreground.commands = None
    foreground.planner = None; foreground.stride_reg = None; foreground.stride_uses = []
    foreground.executed = 0
    foreground.boundary(0x1234)
    first = foreground.active[-1]
    clock.tick = 20; foreground.boundary(0x1234)
    assert foreground.active == [first] and first['start'] == 10
    cpu.return_stack.append(0x2222)
    clock.tick = 30; foreground.boundary(0x1234)
    assert len(foreground.active) == 2 and foreground.active[-1]['start'] == 30
    cpu.return_stack.pop()
    clock.tick = 40; foreground.boundary(0x2222)
    assert foreground.active == [first]
    cpu.return_stack.pop()
    clock.tick = 50; foreground.boundary(0x2222)
    assert not foreground.active
    cpu.return_stack.append(0x2222)
    clock.tick = 60; foreground.boundary(0x1234)
    assert len(foreground.active) == 1 and foreground.active[-1]['start'] == 60
    cpu.return_stack.pop()
    clock.tick = 70; foreground.boundary(0x2222)
    completed = foreground.calls[0x1234]['completed']
    assert [(r['start'], r['end'], r['depth']) for r in completed] == [(30, 40, 2), (10, 50, 1), (60, 70, 1)]
    assert not foreground.active and foreground.executed == 7

    # Unknown activity writers inside a real wait must fail before classification.
    commands = SimpleNamespace(inactivity=500, clock=SimpleNamespace(now=lambda: 200, instruction_pc=0x4444))
    execution = dict(function=0x1111, command=dict(kind='execute', activityStores=[dict(cycle=200, offset=0, value=249)]))
    fg = SimpleNamespace(active=[execution, dict(function=layout['wait'])])
    helper = G1ActivityWitness.__new__(G1ActivityWitness)
    helper.commands = commands; helper.fg = fg; helper.layout = layout
    reject(lambda: helper.store(500, 249))

    result = dict(layout=layout, positiveCases=[name for name, _ in positive],
                  rejectedLayoutMutations=layout_mutations,
                  rejectedMutations=[name for name, _ in mutations],
                  unknownLiveWriterRejected=True, physicalFrameControls=6,
                  actualBoundaryLifecycleCompletions=3,
                  sourceSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  productionEdits=False, linkedExecutionClaim=False)
    result.update(linkedLayoutArchive=str(args.archive) if args.archive else None, board=args.board)
    if args.out:
        args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(f'PASS: {len(positive)} ownership positives; {len(mutations)} partition mutations; {len(layout_mutations)} linked-layout mutations; unknown live writer; 6 physical-frame controls; 3 actual boundary lifecycle completions')


if __name__ == '__main__':
    main()
