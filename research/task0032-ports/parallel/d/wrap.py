"""X44 #3000 / #1436. Compose Timer0, heater guards and a warm ADC.

From research/task0032-ports run as parallel.d.wrap ARDUINO NATIVE.
Requires active assertions. See wrap_graph for the slower graph recomputation.
"""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import solo_clock_words as words
import solo_coreless as flash

SHA = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
GRID, WRAP = 4096, 16384
TICK, AGE = 256, 6250
# Selection and OCR are separate endpoints. The graph calculation always
# adds a full 112-clock final prefix, irrespective of how early OUT executes.
OCR = 3946
PREFIX = 112
ACK = 14779


def programs(arduino, native):
    pair = tuple(map(flash.file_digest, (arduino, native)))
    if pair not in flash.PAIRS or flash.PAIRS[pair][0] != SHA:
        raise ValueError('Require original Arduino #3000 and Native #1436')
    with ZipFile(arduino) as a, ZipFile(native) as n:
        inventory = [set(json.loads(n.read(k+'-library-inventory.json'))['boards'][flash.BOARD]['members'])
                     for k in ('canonical','native')]
        assert inventory[0] == inventory[1]
        images = []
        for z, members in zip((a, n), inventory, strict=True):
            assert len(z.namelist()) == len(set(z.namelist()))
            stats = json.loads(z.read('summary.json'))
            assert stats['sha'] == SHA and not stats['failures']
            code = flash.application(z, stats, members)
            words.segments(code, z.read(flash.ROOT+'Repetier.ino.elf'))
            words.signatures(code)
            images.append(code)
        # Resolve all 269 switch entries, the constructor and vectors.
        # segments() enforces one JMP for high targets, none for low ones.
        assert flash.compare(*images) == [421, 1, 108]
        flash.controls(images[0])
        return images[0]


def pins(code):
    # ADC channel table, rotation and restart. Watchdog check, frame
    # fallback, increment and all-low leaf, including the full-duty case.
    for pc, raw in {
            0x1a37:'0d0f0c', 0xe102:'1092cd04123008f017c11f5f1093cc04',
            0xe33a:'10e0e8ce', 0xe138:'80917a00806580937a00',
            0xd294:'809128019091290120912401309125010597821b930b803d904330f48ab38695817091e08927089580e00895',
            0xdf22:'81111cc08091d604882331f00e944a69811102c00e94a76d0e94dd6d',
            0xdf82:'8091fb048e5f8093fb04', 0xdb4e:'81e0809309081092fe042c987298eceef7e010821182109271000895',
    }.items():
        assert code[pc:pc+len(raw)//2].hex() == raw, hex(pc)


def prices(a73, irq):
    assert a73['merge'] == irq['testedMerge'] == SHA
    checks = a73['p0SoftwareGate']
    assert all(checks['boardChecks'][flash.BOARD].values()) and checks['negativeMutationCases'] == 417
    record = a73['boards'][flash.BOARD]
    response = record['checkedLeaseResponse']
    assert response['fromCompareEqualityCycles'] == 22357
    assert response['beforePwmPending']['timer3FlagVisibility'] == TICK
    gpio = response['gpio']['priorityFallback']['22']
    assert gpio['flagReadSite'] == '0xded8'
    assert gpio['cyclesFromFirstHandlerInstruction'] == {'PB4':83, 'PE2':85}
    assert response['winner']['winningGuardEntryAndAllLow'] == 10+85
    grants = record['progressGrantBound']
    assert grants['guardSatisfied'] and grants['guardCycles'] == 4*TICK
    assert max(grants[k] for k in ('pwmProgressToLastHighCycles', 'progressCheckToGrantCycles',
                                   'progressCheckToWdiCycles')) == 719 < 4*TICK
    vectors = irq['boards'][flash.BOARD]
    assert set(map(int,vectors)) == {17,21,22,23,25,26,32}
    event = vectors['22']['eventCostDiagnostic']
    phase = event['phaseAndRearmDiagnostic']
    assert phase['bodyThroughOcr0bWriteUpperCycles']+10 == PREFIX
    assert phase['compareSpacingCycles'] == GRID and phase['visibleFlagToNextEqualityCycles'] == GRID-64
    excluded = set(phase['excludedEventCombination'])
    assert excluded == {'heaterFrame', 'keyScan'}
    paths = [(10+p['bodyCycles'], set(p['events'])) for p in event['pathClasses']
             if not excluded <= set(p['events'])]
    full = max(t for t, _ in paths)
    frame = max(t for t, ev in paths if 'heaterFrame' in ev)
    assert (full, frame) == (1402, 1321)
    return full, frame, 10+max(gpio['cyclesFromFirstHandlerInstruction'].values())


def limits(full, frame, low, *, ocr=OCR, ack=ACK, conversion=14*128):
    if not (PREFIX <= ocr < GRID-64 and 0 < ack < WRAP):
        raise ValueError('Timer0 strict deadline')
    select = ocr-PREFIX
    reti = select+full
    if reti+conversion >= 2*GRID:
        raise ValueError('Success by second subsequent COMPB not established')
    # From an earlier timestamp to a later event: pay the delay once,
    # never once per B. Preserve every possible Timer3 divider phase.
    batch = 2*32*GRID
    stamp = 4*batch+reti
    if stamp > AGE*TICK:
        raise ValueError('Insufficient age margin')
    # Every comparison uses the first strictly subsequent event flag,
    # including when the candidate flag coincides with visibility.
    return dict(ocr=ocr, compbSelection=select, compbReti=reti, wrapAck=ack,
                batch=batch+reti, rotation=3*batch+reti, stampAge=stamp,
                consumeMargin=AGE*TICK-stamp, timer3Low=TICK+GRID+select+low,
                timer5Low=TICK+128*GRID+select+frame,
                wdiFalling=125*GRID+reti, temperatureTick=391*GRID+reti)


def run(arduino, native):
    pins(programs(arduino, native))
    with ZipFile(arduino) as z:
        a73 = json.loads(z.read('a73-linked.json'))
        irq = json.loads(z.read('task0032/irq-cpu.json'))
        costs = prices(a73, irq)
    return dict(sha=SHA, conditional=True, releaseProof=False, runHistory=False,
                physicalAcceptance=False, cycles=limits(*costs))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s) for s in sys.argv[1:])), sort_keys=True))
