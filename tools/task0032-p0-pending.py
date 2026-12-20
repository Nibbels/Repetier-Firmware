"""Bound the first heater cut without waiting for a future PWM match.

Assume continuous Timer3 compare admission until selection, normal nonterminal
code, awake 16 MHz, no unexpected interrupt sources, ABI and valid memory.
Assume the checked instruction cost model throughout, including carry-in.
Exclude EEPROM read/write strobes and other unmodelled CPU stalls.
No rearm, revocation, hardware or release proof. TARGET_SHA and ZIP_SHA bind
the exact Canonical input. The original, more general A73 result stands.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

cut = runpy.run_path(str(Path(__file__).with_name('task0032-p0-cut.py')))
ENTRY = 10
WINDOW = 16000


def extend(left, right):
    """Split after at most i open instructions, keeping masked work.

    The first piece can stop anywhere. Only the second piece may require
    a RETI endpoint. A shorter path uses an empty or shorter prefix.
    """
    assert len(left) == len(right) == 64
    for v in (left, right):
        assert v[0] > 0 and sorted(v) == v
    return right + [min(left[i]+right[k-i] for i in range(k-63, 64)) for k in range(64,127)]


def response(fg, timer, suffix, own, empty, low, rx_period, tx_period):
    # At flag visibility at most one old Timer1 and one selected or
    # executing non-nesting vector can be live, possibly inside Timer1.
    # A NEW Timer1, COMPA, COMPB or Timer3 cuts before opening interrupts.
    # Only OVF, RX, UDRE can be newly admitted without an immediate cut.
    def arrivals(period):
        assert period > 0
        return (WINDOW+period-1)//period

    ovf = 1+arrivals(16384)
    rx = 3+arrivals(rx_period)  # two buffered bytes plus a retained shift byte
    data = 2+arrivals(tx_period)  # shift and data stages can start empty
    # Empty UDRE disables itself. A foreground re-enable publishes data.
    # Include the initial empty event even if there is no later TX.
    idle = data+1
    # One mandatory open instruction after each interrupted service plus
    # the two old returns and two boundary credits. No other instruction
    # open to Timer3 may execute while the compare stays pending.
    k = ovf+rx+data+idle+4
    assert k <= 126
    f = extend(fg, fg)
    t = extend(timer, timer)
    s = extend(timer, suffix)
    # A Timer1 fragment not returning within the wait excludes foreground.
    # Otherwise distribute the same credit between its suffix and foreground.
    work = max(t[k], f[k], max(s[j]+f[k-j] for j in range(k+1)))
    old = ENTRY + max(own.values())
    service = own[23]*ovf + own[25]*rx + own[26]*data + empty*idle
    elapsed = old+work+service+ENTRY+low
    return dict(ovf=ovf, rx=rx, bytes=data, empty=idle, open=k, old=old,
                maskedAndResumed=work, service=service, winner=ENTRY+low,
                visibleToLow=elapsed, equalityToLow=256+elapsed)


def check(name, board, irq, serial, code, owners):
    # Verify both vector families from raw opcodes. Do not infer low outputs
    # from successful grant tests or a positive CI job status.
    handlers, _, _, _ = cut['check'](code, name, board, owners)
    low = max(handlers.values())
    f = board['foregroundMask']
    assert f['maskedCalleesAllClosed'] and f['maxInFlightInstructionCycles'] == 5
    assert f['unresolvedContexts'] == f['changedReturnIContexts'] == 0
    fg = f['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount']
    assert fg[0]+5 == f['continuousForegroundHeaterResponseCycles']
    assert set(irq) == set(board['interrupts']) == {'17','21','22','23','25','26','32'}
    own = {}
    for v, row in irq.items():
        body = row['acyclicAdmissionMaskedBodyCycles']
        assert body == board['interrupts'][v]['acyclicAdmissionMaskedBodyCycles']
        assert body > 0 and not row['unresolvedAdmissionMaskedCycles'] and not row['maskedDelayReturnChains']
        if v != '17':
            assert not row['interruptOpenSites'] and not row['unresolvedOwnCpuCycles']
            assert row['ownCpuBodyCycles'] == body
            own[int(v)] = ENTRY+body

    t = irq['17']
    assert t['selfMask'] == board['interrupts']['17']['selfMask'] and t['selfMask']['statePairs'] > 0
    c = t['cumulativeAdmission']
    assert c['excludesVectorEntry'] and c['maxOwnClocksByOpenInstructionCount'][0] == t['acyclicAdmissionMaskedBodyCycles']
    assert serial['rx'] and all(s['reads'] == 1 and not s['writes'] for s in serial['rx'])
    assert sorted(s['writes'] for s in serial['udre']) == [0,1]
    tx = irq['26']['txEventBodyCycles']
    assert tx['byteDelivered']+ENTRY == own[26]
    empty = tx['emptyRing']+ENTRY
    assert 0 < empty <= own[26]
    args = fg, c['maxOwnClocksByOpenInstructionCount'], c['endpointPathClocks']['returnSuffix'], own, empty, low
    result = response(*args, 600, 640)
    assert result['visibleToLow'] < WINDOW
    assert result['equalityToLow'] < board['conditionalLeaseResponse']['fromCompareEqualityCycles']
    # Unjustified faster streams must not inherit the 16,000-cycle witness.
    sensitivity = response(*args, 480, 640)['visibleToLow']
    assert (sensitivity >= WINDOW) == (name in ('RF2000', 'RF2000v2'))
    assert response(*args, 400, 640)['visibleToLow'] >= WINDOW
    assert response(*args, 600, 512)['visibleToLow'] >= WINDOW
    print('CUT_PENDING', name, json.dumps(result, sort_keys=True), 'releaseProof=False')


def main(path):
    assert sha256(path.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(path) as z:
        a, irq, serial = [json.loads(z.read(p+'.json')) for p in
                          ('a73-linked','task0032/irq-cpu','task0032/linked-transport')]
        assert a['merge'] == irq['testedMerge'] == serial['candidate_sha'] == os.environ['TARGET_SHA']
        assert not a['archiveFailures'] and serial['clock_hz'] == 16000000
        assert serial['uart_baud'] == 250000 and serial['character_cycles'] == 640
        assert cut['PINS'].keys() == a['boards'].keys() == irq['boards'].keys() == serial['boards'].keys()
        for name, board in a['boards'].items():
            code = cut['flash'](z, name, board)
            elf = z.read(name+'/build/Repetier.ino.elf')
            q, s = irq['boards'][name], serial['boards'][name]
            assert sha256(elf).hexdigest() == s['elf_sha256'] == q['17']['conditionalOwnCpuBudget']['elfSha256']
            check(name, board, q, s, code, cut['cut_symbols'](elf, len(cut['PINS'][name])))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    main(Path(sys.argv[1]))
