"""Replay the masked serial reset decision on the #2977 linked images.

Pass FIRMWARE_ROOT PROBE_ROOT CANONICAL_ZIP. Requires Python assertions.
No wire, host parser, external events or ISR before CLI. Assume stock pins,
valid memory, ABI and object layouts. Report CPU cycles from entry to the
last low heater PORT latch. No claim on pad voltage, independent fail-off,
serial response latency or the eligibility of the injected combinations.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import runpy
import sys
from zipfile import ZipFile

SHA = 'f3eb2e0e0b90f65de5eb040e3f81317a1f583374'
ZIP = '2ea7914b817afb25c22cbf0f65a5710eb5c69aea96fc82b444815b492f253c44'
PINS = {'PB4':(0x25,4), 'PH5':(0x102,5), 'PH6':(0x102,6), 'PE2':(0x2e,2)}
EMERGENCY = 'Commands::emergencyStop()'


def checked(path, expected):
    assert sha256(path.read_bytes()).hexdigest() == expected
    return runpy.run_path(str(path))


def contexts(mask, serial, ui):
    proof = mask['terminalHeaterOffProof']
    expected = {(EMERGENCY,0), (EMERGENCY,1), (ui,1)}
    endpoints = sorted(hex(proof[k]) for k in ('loop','restart'))
    terminal = mask['terminalHeaterOffContexts']
    assert len(terminal) == 3 and all(t['sites'] == endpoints for t in terminal)
    assert {(t['function'],t['entryI']) for t in terminal} == {(k+'+0x0',i) for k,i in expected}
    # The same serial CALL is reachable through two foreground contexts.
    sources = []
    for row in mask['rows']:
        for call in row['maskedCalls']:
            if call['function'] == EMERGENCY+'+0x0' or call['site'] == serial+'+0xe':
                assert call == dict(site=serial+'+0xe',function=EMERGENCY+'+0x0',entryI=0)
                assert row['entryI'] == 1 and row['returnI'] == [1]
                sources.append(row['function'])
    assert sorted(sources) == sorted([serial+'+0x0', 'GCodeInput::serviceEmergencyInput()+0x0'])


def trial_type(cpu, pins):
    class Trace(cpu):
        def write(self, a, v):
            if a != 0x5f:
                assert not self.flag(7)
                self.stores += 1
            super().write(a, v)
            if self.low is None and all(not self.mem[p] & bit for p, bit in pins):
                self.low = self.cy
    return Trace


def board(path, z, board, row, cut, avr):
    code = cut['flash'](z, board, row)
    img = avr['Image'](path, board)
    assert img.flash[:len(code)] == code
    fitted = cut['PINS'][board]
    elf = z.read(board+'/build/Repetier.ino.elf')
    symbols = cut['cut_symbols'](elf,len(fitted))
    cut['check'](code, board, row, symbols)
    mask = row['foregroundMask']
    proof = mask['terminalHeaterOffProof']

    def name(part, size=None):
        key, = [s for s,n in img.sizes.items() if part in s and n and (size is None or n == size)]
        return key

    serial = name('::resetFromSerial()',24)
    ui = name('UIDisplay::executeAction(int) [clone .constprop.')
    contexts(mask, serial, ui)

    def rejected(check, *args):
        try:
            check(*args)
        except AssertionError:
            return
        raise AssertionError('mutation accepted')

    for i in range(4):
        altered = deepcopy(mask)
        sites = altered['terminalHeaterOffContexts']
        calls, other = [r for r in altered['rows'] if any(
            t['site'] == serial+'+0xe' for t in r['maskedCalls'])]
        if i == 0:
            sites[0] = sites[1]
        elif i == 1:
            sites[0]['sites'][1] = sites[0]['sites'][0]
        elif i == 2:
            calls['maskedCalls'] = [t for t in calls['maskedCalls'] if t['site'] != serial+'+0xe']
        else:
            next(t for t in other['maskedCalls'] if t['site'] == serial+'+0xe')['entryI'] = 1
        rejected(contexts, altered, serial, ui)
    recovery = name('18recoveryE.',16)
    started = name('watchdogStartedE.',1)
    active = name('watchdogActiveE.',1)
    pins = [(PINS[k][0], 1<<PINS[k][1]) for k in fitted]
    trace = trial_type(avr['CPU'], pins)
    serial_pc = img.symbols[serial]
    stop_pc = img.symbols[EMERGENCY]
    assert stop_pc + 18 == proof['cutCall']
    assert img.code[proof['loop']][:3] == (2,'rjmp',('.-2',))
    assert img.code[proof['restart']][:3] == (2,'eicall',())
    original = img.code
    observed = set()
    raw = {int(m[1],16):bytes.fromhex(m[2]) for m in re.finditer(
        r'^ *([a-f0-9]+):\t((?:[a-f0-9]{2} )+)\s*\t',
        z.read(board+'/disassembly.txt').decode(),re.M)}

    class Endpoint(Exception):
        pass

    class Observe:
        def __getitem__(self, pc):
            observed.add(pc)
            # CPSE asks for the width of the skipped RJMP via the same lookup.
            if pc == proof['restart'] or (pc == proof['loop'] and c.r[24]):
                raise Endpoint
            if pc == serial_pc+10:
                assert c.r[24] == failure and not c.flag(7)
                c.checked = True
            if pc == stop_pc:
                c.entered = c.cy
                assert not serial_case or not c.flag(7)
            return original[pc]

    img.code = Observe()
    counts = Counter()
    clocks = {}
    def replay(serial_input, initial_i, tx, flags, phase, state, watchdog):
        nonlocal c, failure, serial_case
        serial_case = serial_input
        locked = 1 <= state <= 6
        failure = bool(tx or flags & 127 or phase == 4 or (locked and phase != 0))
        admit = not (serial_input and failure)
        c = trace(img)
        c.sreg = initial_i*128 + 0x55
        c.r[28] = 0xa5
        c.entered = c.low = None
        c.checked = False
        c.stores = 0
        c.symput('Printer::printJob',state,1,5)
        c.symput('UsbSerial::blockingTxFailed_',tx)
        c.symput('UsbSerial::lossFlags_',flags)
        c.symput(recovery,phase,1,12)
        c.symput(started,watchdog)
        c.symput(active,1)
        for p,bit in pins:
            c.mem[p] |= bit
        for key,value in [('heaterLeaseFailed',0),('heaterGrantProgress',1)]:
            c.put(symbols[key][0],value)
        duty = symbols['requestedDuty'][0]
        c.mem[duty:duty+len(pins)] = bytes([255]*len(pins))
        c.mem[0x71] = 0x0e
        try:
            c.run(serial_pc if serial_input else stop_pc,limit=150)
        except Endpoint:
            assert admit and not locked and not c.flag(7)
            assert c.pc == proof['loop' if watchdog else 'restart']
            assert watchdog or (c.pair(30)==0 and c.mem[0x5c]==0)
            assert not c.symget(active) and not c.mem[0x71]
            assert not any(c.mem[duty:duty+len(pins)])
            assert c.get(symbols['heaterLeaseFailed'][0])==1
            assert c.get(symbols['heaterGrantProgress'][0])==0
            assert all(not c.mem[p] & bit for p,bit in pins)
            # P0 charges BRCS at two clocks even on this untaken path.
            assert c.low - c.entered == proof['entryToAllLowCycles'] - 1
            assert clocks.setdefault(serial_input,c.low) == c.low
            counts['wait' if watchdog else 'restart'] += 1
        else:
            assert not admit or locked
            assert c.sreg == initial_i*128 + 0x55 and c.r[28] == 0xa5
            assert not c.stores and c.low is None
            counts['locked' if admit else 'transport'] += 1
        assert c.checked == serial_input
        if admit and not locked:
            assert c.entered == (39 if serial_input else 0)
        assert (c.entered is not None) == admit

    c = failure = serial_case = None
    for args in product(range(2), range(256), range(5), range(11), range(2)):
        replay(True,1,*args)
    assert counts == {'wait':40,'restart':40,'locked':24,'transport':56216}, counts
    for initial, state, wd in product(range(2),range(11),range(2)):
        replay(False,initial,0,0,0,state,wd)
    assert counts == {'wait':50,'restart':50,'locked':48,'transport':56216}, counts
    for pc in observed:
        assert len(raw[pc]) == original[pc][0] and raw[pc] == code[pc:pc+len(raw[pc])]

    def change(site, expected, replacement, flags, phase, state):
        old = original[site]
        assert old[1:3] == expected
        try:
            original[site] = (old[0], *replacement, old[3])
            rejected(replay, True, 1, 0, flags, phase, state, 1)
        finally:
            original[site] = old

    # Perturb the decoded execution model, leaving both archived images intact.
    failed = img.symbols['GCodeInput::transportFailed()']
    change(serial_pc+4, ('cli',()), ('sei',()), 0,0,0)
    change(failed+12, ('andi',('r25','0x7F')), ('andi',('r25','0xFF')),128,0,0)
    change(failed+20, ('cpi',('r18','0x04')), ('cpi',('r18','0x03')),0,4,0)
    change(stop_pc+10, ('cpi',('r24','0x06')), ('cpi',('r24','0x05')),0,0,6)
    print(board, sum(counts.values()), 'inputs,',len(observed),'instruction sites, 8 controls,',dict(counts), 'serial/direct heater-low cycles',
          clocks[True],clocks[False],flush=True)


def main(root, probe, path):
    assert sha256(path.read_bytes()).hexdigest()==ZIP
    cut = checked(probe/'tools/task0032-p0-cut.py','8cf93263d9c666bab1df7fd0a573bd92df864ecbc78ace2c1b231048797039ce')
    avr = checked(root/'tools/avr-motion-diagnostics/linked_motion.py','bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e')
    with ZipFile(path) as z:
        a = json.loads(z.read('a73-linked.json'))
        assert a['merge']==SHA and a['releaseProof'] is False and not a['archiveFailures']
        assert set(a['boards'])==set(cut['PINS'])
        for key,row in a['boards'].items():
            board(path,z,key,row,cut,avr)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    main(*map(Path,sys.argv[1:]))
