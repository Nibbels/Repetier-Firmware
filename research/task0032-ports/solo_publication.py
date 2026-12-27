#!/usr/bin/env python3
"""RF2000-X44 publication diagnostics, independent of production admission.

    python3 -B solo_publication.py SRC ZIP > publication.json

Use 92c853c8 with #2994 or 1b16d032 with #2995. Python 3.11+ and networkx.
CPU trials use fixed timer snapshots, W1C on TIFR3, idle PWM phase and
a synthetic reserved sample. They do not model boot reachability, timer
evolution, peripherals or analog heaters. No output image is produced.
"""
from copy import copy
import hashlib
from itertools import product
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True
BOARD = 'RF2000-X44'
PINS = {
    '3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4':
        ('92c853c816a87ebafe1fb12def40e025cdf3eb31', '044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0'),
    'c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61':
        ('1b16d0320fe91624862b47eaf07987b5c74c0f00', 'f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b'),
}
MODULES = '51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d'
CPU_SHA = 'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e'


def reject(check):
    try:
        check()
    except AssertionError:
        return
    raise AssertionError('Changed evidence accepted')


def static_checks(cfg, z, image, row, elf_digest):
    import linked_response as response
    def tool(name):
        return runpy.run_path(str(cfg/(name+'.py')))
    def read(name):
        return z.read(BOARD+'/'+name)
    elf = read('build/Repetier.ino.elf')
    listing = read('disassembly.txt').decode()
    symbols = read('symbols.txt').decode()
    assert hashlib.sha256(elf).hexdigest() == row['hashes']['build/Repetier.ino.elf'] == elf_digest
    text = tool('startup-stack')['elf_text'](elf)
    assert image.flash[:len(text)] == text
    fg = tool('contextual-stack-diagnostic')['fg']
    cost = tool('irq-mask-cfg')['cost']
    ins, tables, labels = fg.decode_linked(listing, BOARD, text)
    entries = response.transfer_entries(ins, tables, fg.target)
    mask = row['foregroundMask']
    terminal = mask['terminalHeaterOffProof']
    assert response.raw_cuts(BOARD, text, symbols, terminal) == row['leaseGpio']
    verify = tool('progress-grant-bound')['verify']
    p = verify(ins, labels, fg.target, cost, mask)
    assert dict(p, verified=True) == row['progressGrantDiagnostic']
    assert tool('renew-bound')['audit'](listing) == row['renewBound']
    assert p['guardSatisfied'] and p['guardCycles'] == row['renewBound']['guard_cycles'] == 1024
    for key in ('grantCommitSite', 'progressCallSite', 'snapshotCallSite'):
        assert int(p[key], 16) in ins
    # Recompute structural timing with the archived closed-callee inventory.
    # A bad live threshold or changed snapshot return polarity must be rejected.
    live = image.find('::watchdogProgressLive(')
    for pc, op in [(live+16, 'adiw'), (int(p['snapshotCallSite'], 16)+6, 'brne')]:
        size, old, arg = ins[pc]
        assert old != op
        bad = {**ins, pc: (size, op, arg)}
        reject(lambda: verify(bad, labels, fg.target, cost, mask))
    # Resolve SRAM objects and direct writers from this ELF. Indirect alias
    # ownership and general reachability remain separate checks.
    def address(key):
        name, = (n for n in image.symbols if key in n and 0x800200 <= image.symbols[n] < 0x802200)
        return image.addr(name)
    obj = {key: address(key) for key in ('watchdogActive', 'watchdogStarted', 'heaterLeaseReady',
           'heaterLeaseFailed', 'heaterGrantProgress', 'requestedDuty', 'outputsAdmitted',
           'heaterSampleState', 'compensationCountdown', 'pwm_count_heater', 'pwm_pos_set')}
    def stores(key):
        return {pc for pc, (_, op, _) in ins.items()
                if op == 'sts' and response.word(text, pc+2) == obj[key]}
    main, size = response.symbol(symbols, 'main')
    arm, = stores('watchdogStarted')
    assert main < arm < main+size and ins[arm-2][1] == 'ldi'
    assert text[arm-2:arm] == bytes.fromhex('81e0')
    assert response.word(text, arm) == response.word(text, arm+4) == 0x9380
    assert arm+4 in stores('watchdogActive')
    off = stores('watchdogActive') - {arm+4}
    assert len(off) == 3 and terminal['cutCall']-4 in off
    assert all(response.word(text, pc) == 0x9210 for pc in off)
    assert all(main < pc < arm for pc in off-{terminal['cutCall']-4})
    # CLI, PA7 low/output, disable Timer5 IRQs, stop, zero counter,
    # write OCR5A = 12500, clear OCF5A and restart at clock / 256.
    assert text[arm-54:arm] == bytes.fromhex(
        'f894 1798 0f9a 10927300 10922101 10922001 10922201 10922501 10922401 '
        '84ed 90e3 90932901 80932801 82e0 8abb 84e0 80932101 81e0')
    assert all(arm-54 <= src < dst for dst in range(arm-52, arm+12, 2) for src in entries[dst])
    ping = image.find('::pingWatchdog(')
    pwm, width = response.symbol(symbols, '__vector_22')
    assert arm+8 in entries[ping] and len(entries[ping]) == 2
    caller, = entries[ping] - {arm+8}
    assert pwm <= caller < pwm+width and response.absolute(text, 4*22, 0x940c) == pwm
    assert all(response.absolute(text, pc, 0x940e) == ping for pc in entries[ping])
    assert tuple(int(pc,16) for pc in p['wdiEdgeSites']) == (ping+20,ping+24)
    assert text[ping+20:ping+28] == bytes.fromhex('179a 0895 1798 0895')
    high0, high1 = (int(pc,16) for pc in p['pwmHighSites'])
    assert (response.word(text,high0), response.word(text,high1)) == (0x9a2c, 0x9a72)
    assert len(stores('heaterLeaseFailed')) == 2
    assert all(text[pc-2:pc+2] == bytes.fromhex('81e08093') for pc in stores('heaterLeaseFailed'))
    writes = response.direct_writes(mask, {int(k): v for k,v in row['interrupts'].items()})
    feed, span = response.symbol(symbols, r'tryThermalWatchdogFeed\(.*')
    runtime = []
    for (pc, reg, op), owners in sorted(writes.items()):
        if reg.startswith(('TIMSK5','TCCR5','TCNT5','TIFR5','OCR5','ICR5')):
            assert owners == ['fg']
            if reg == 'TIMSK5':
                assert text[pc:pc+4] == bytes.fromhex('10927300')
            if not main <= pc < arm:
                assert feed <= pc < feed+span
                runtime.append(reg)
    assert runtime == ['OCR5AH', 'OCR5AL']
    return p, obj, dict(arm=hex(arm), pwmPing=hex(caller), runtimeTimer5Writes=runtime,
                         failureStores=sorted(map(hex, stores('heaterLeaseFailed'))))


def exercise(image, p, obj):
    from linked_motion import CPU
    class Trace(CPU):
        def write(self, a, value):
            if a == 0x38:  # TIFR3, ones clear flags
                value = self.mem[a] & ~value
            if a in (0x71, 0x22, 0x25, 0x2e, obj['heaterGrantProgress'], duty, duty+1):
                self.events.append((self.pc, a, value, self.cy, self.flag(7)))
            super().write(a, value)

    duty = obj['requestedDuty']
    setter = image.find('HAL::setHeaterDuty(')
    pwm = image.symbols['__vector_22']
    live = image.find('::watchdogProgressLive(')
    # All uint16 differences with and without sticky OCF5A. A nonzero
    # counter forces both ordinary and wrapping subtractions.
    c = CPU(image)
    c.put(0x124, 0xfff9, 2)
    for flag in (0, 2):
        c.mem[0x3a] = flag
        for left in range(65536):
            c.put(0x128, (0xfff9+left) & 65535, 2)
            c.run(live, 24)
            assert c.r[24] == (5 <= left <= 12500 and not flag)
    peaks = [0, 0, 0]

    def grant(c, channel, value):
        c.events = []
        c.calls.clear()
        c.cy = 0
        c.sreg = 128
        c.r[24], c.r[22] = channel, value
        c.setpair(20, 0x2000)
        c.run(setter, 2000)
        assert c.flag(7) and not any(ev[-1] for ev in c.events)

    def sample(c, channel):
        c.mem[0x2000] = channel
        c.put(0x2001, 0, 2)
        c.mem[obj['heaterSampleState']+channel] = 31

    def trial(channel, value, left, previous, mode, view=image):
        c = Trace(view)
        for key in ('outputsAdmitted', 'watchdogStarted', 'watchdogActive', 'heaterLeaseReady'):
            c.mem[obj[key]] = 1
        c.mem[0x21], c.mem[0x22] = 128, previous
        c.put(0x124, 0xfff9, 2)
        c.put(0x128, (0xfff9+left) & 65535, 2)
        c.put(0x94, 6251 if mode == 'old' else 6250, 2)
        sample(c, channel)
        if mode == 'flag': c.mem[0x3a] = 2
        if mode == 'inactive': c.mem[obj['watchdogActive']] = 0
        if mode == 'notReady': c.mem[obj['heaterLeaseReady']] = 0
        if mode == 'failed': c.mem[obj['heaterLeaseFailed']] = 1
        if mode == 'inhibited': c.mem[obj['outputsAdmitted']] = 0
        if mode == 'other': c.mem[0x2000] ^= 1
        if mode == 'unreserved': c.mem[obj['heaterSampleState']+channel] &= ~8
        good = 5 <= left <= 12500 and mode not in ('flag', 'inactive')
        accepted = good and mode in ('ordinary','expiryBeforePwm')
        grant(c, channel, value)
        assert c.mem[duty+channel] == (value if accepted else 0)
        assert c.mem[0x71] == ((2 << channel) if accepted else 0)
        assert bool(c.mem[obj['heaterLeaseFailed']]) == (not good or mode == 'failed')
        if accepted:
            assert [e[1] for e in c.events] == [obj['heaterGrantProgress'], duty+channel, 0x71]
            assert c.events[-1][0] == int(p['grantCommitSite'],16)+4
            assert c.mem[obj['heaterGrantProgress']] == 1 << channel
            assert c.get(0x98+2*channel,2) == 6250+12500
            start, = (t-5 for name,t in c.calls if 'watchdogProgressLive' in name)
            peaks[0] = max(peaks[0], c.events[-1][3]-start)
            # A second positive request cannot reuse this reservation.
            grant(c, channel, value ^ 32)
            assert not c.events and c.mem[duty+channel] == value
        if mode == 'expiryBeforePwm':
            c.mem[0x3a] = 2
            good = False
        c.mem[obj['compensationCountdown']] = 1
        c.mem[obj['pwm_count_heater']] = 0
        c.calls.clear()
        c.events = []
        c.cy = c.sreg = 0
        c.run(pwm, 3000)
        assert not any(e[-1] for e in c.events)
        calls = [t-5 for name,t in c.calls if 'watchdogProgressLive' in name]
        assert c.mem[0x22] & 128 == previous ^ (128 if good else 0)
        if good:
            edge, = (e for e in c.events if e[0]-2 in (int(pc,16) for pc in p['wdiEdgeSites']))
            peaks[1] = max(peaks[1], edge[3]-calls[0])
        expected = value & 254 if accepted and good else 0
        assert c.mem[obj['pwm_pos_set']+channel] == expected
        highs = [e for e in c.events if e[1] in (0x25,0x2e) and e[2] & (16 if e[1]==0x25 else 4)]
        assert len(highs) == bool(expected)
        if highs:
            assert highs[0][0]-2 == int(p['pwmHighSites'][channel],16)
            peaks[2] = max(peaks[2], highs[0][3]-calls[-1])
        if mode == 'expiryBeforePwm' and accepted:
            assert c.mem[obj['heaterLeaseFailed']] == 1 and not c.mem[0x71] and not any(c.mem[duty:duty+2])
            c.mem[0x3a] = 0  # hypothetical clock recovery without reset
            sample(c, channel)
            grant(c, channel, value)
            assert not c.events and c.mem[obj['heaterLeaseFailed']] == 1
    modes = ('ordinary','old','inactive','failed','notReady','flag','inhibited','other',
             'unreserved','expiryBeforePwm')
    cases = 0
    for args in product((0,1), (1,2,127,254,255), (0,4,5,12500,12501,65535), (0,128), modes):
        trial(*args)
        cases += 1
    # Two real publications in one frame, followed by loss of progress.
    # Advance only the frame counters. No claim about a physical timer phase.
    c = Trace(image)
    c.mem[obj['heaterLeaseReady']] = c.mem[obj['outputsAdmitted']] = 1
    c.mem[0x21] = 128
    def frame():
        c.mem[obj['compensationCountdown']] = 1
        c.mem[obj['pwm_count_heater']] = 0
        c.cy = c.sreg = 0
        c.events = []
        c.calls.clear()
        c.run(pwm, 3000)
        return bool(c.mem[0x25] & 16), bool(c.mem[0x2e] & 4)
    assert frame() == (False, False) and c.mem[obj['heaterLeaseFailed']] == 0
    c.mem[obj['watchdogStarted']] = c.mem[obj['watchdogActive']] = 1
    c.put(0x128, 12500, 2)
    for channel in (0,1):
        sample(c, channel)
        grant(c, channel, 255)
    assert c.mem[0x71] == 6 and frame() == (True, True)
    calls = [t-5 for name,t in c.calls if 'watchdogProgressLive' in name]
    rising = [e for e in c.events if e[1] in (0x25,0x2e)]
    assert [hex(e[0]-2) for e in rising] == p['pwmHighSites']
    peaks[2] = max(peaks[2], rising[-1][3]-calls[-1])
    wdi = c.mem[0x22] & 128
    c.mem[0x3a] = 2
    assert frame() == (False, False) and c.mem[0x22] & 128 == wdi
    assert c.mem[obj['heaterLeaseFailed']] == 1 and not c.mem[0x71] and not any(c.mem[duty:duty+2])
    assert not c.mem[obj['heaterGrantProgress']] and not c.get(obj['pwm_pos_set'], 2)

    observed = peaks.copy()
    # Counterexamples operate on private interpreter dictionaries only.
    failures = image.find('::failHeaterLease(')+2
    mutants = [(int(p['grantCommitSite'],16), 'sts', 'r1', 0, 'ordinary'),
               (int(p['wdiEdgeSites'][0],16), 'sbi', '6', 0, 'ordinary'),
               (int(p['pwmHighSites'][0],16), 'sbi', '3', 0, 'ordinary'),
               (int(p['pwmHighSites'][1],16), 'sbi', '1', 1, 'ordinary'),
               (failures, 'sts', 'r1', 0, 'expiryBeforePwm')]
    for pc, op, changed, channel, mode in mutants:
        width, actual, args, comment = image.code[pc]
        assert actual == op and args[1] != changed
        view = copy(image)
        view.code = image.code.copy()
        view.code[pc] = (width, actual, (args[0], changed), comment)
        reject(lambda: trial(channel, 255, 5, 0, mode, view))
    bounds = [p[k] for k in ('progressCheckToGrantCycles','progressCheckToWdiCycles','pwmProgressToLastHighCycles')]
    assert all(0 < seen <= bound < p['guardCycles'] for seen,bound in zip(observed,bounds))
    return dict(progressTrials=131072, setterPwmCases=cases, bothHighThenExpired=True,
                observedGrantWdiRise=observed, interpreterControls=len(mutants))


def main(source, archive):
    cfg = source/'tools/task0034'
    avr = source/'tools/avr-motion-diagnostics'
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert digest in PINS
    revision, elf_digest = PINS[digest]
    modules = sorted(cfg.glob('*.py'))
    assert hashlib.sha256(b''.join(p.name.encode()+bytes(1)+hashlib.sha256(p.read_bytes()).digest()
                                   for p in modules)).hexdigest() == MODULES
    assert hashlib.sha256((avr/'linked_motion.py').read_bytes()).hexdigest() == CPU_SHA
    sys.path[:0] = [str(cfg),str(avr)]
    from linked_motion import Image
    image = Image(archive, BOARD)
    with ZipFile(archive) as z:
        report = json.loads(z.read('a73-linked.json'))
        row = report['boards'][BOARD]
        assert report['merge'] == revision
        assert not report['releaseProof'] and 'progressGrantBound' not in row
        assert not report['p0SoftwareGate']['boardChecks'][BOARD]['progressCheckToPublication']
        p, obj, owners = static_checks(cfg, z, image, row, elf_digest)
    trials = exercise(image, p, obj)
    print(json.dumps(dict(archiveSha256=digest, merge=report['merge'], elf=elf_digest, board=BOARD, diagnostic=p,
                          directOwners=owners, structuralControls=2, trials=trials, releaseProof=False), indent=2))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
