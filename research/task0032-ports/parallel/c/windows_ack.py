"""X44 buffered V1. When can the grant for N64 itself leave UDR at TX2?

Run with assertions, the X44 source root and optionally healthy focused
or refill traces. No retransmission or other send window at N58..64.
"""
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
import sys

from joint import wait_mesh, zmove_wait
from .windows import CAPACITY, FRAME, profile
from .windows_tail import preceding, thermal

ACK58, ACK59 = b'ok 58\r\n', b'ok 59\r\n'
BUSY = b'busy: processing\r\n'
# Example with all optional fields, not a fixed firmware response length.
TEMP = b'T:190.0 /210 @:250 B:23.0 /60 B@:255 C:24.2 /0 C@:0  F:0 /20 @:0\r\n'
P = 672                   # Timer1 selection to TX2, exact prepared prefix
LIMIT = 13                # includes FIFO tie
FIRST_ACK = 14 * FRAME    # seven RX and seven TX frames, no parser charge
FIRST_END62 = 83 * FRAME  # N58..62 without waiting for earlier grants


def anchors(root):
    files = wait_mesh.sense.sources(root)
    order = wait_mesh.ordered
    order(files, 'GCodeInput.cpp', 'struct PendingAck', 'line=n;pending=true;return true;',
          'if(!UsbSerial::tryWriteSpan(reply,uint8_t(end-reply)))return false;',
          'pending=false;return true;', 'void GCodeInput::keepAlive(',
          'if(pendingAck.pending || recovery.phase()!=ReplayPhase::Healthy)return;',
          'if ((now - serialReceive.lastBusySignal) < keepAliveIntervalMs)',
          'Com::printFLN(PSTR("busy: processing"));', 'serialReceive.lastBusySignal = now;',
          'if(admitted)commandQueue.publish();', 'stageAck(serialReceive.currentLineNumber);',
          'keepAlive(NotBusy);', 'processFrame(commandQueue.writeSlot());',
          'admittingFrame = false;', 'return;', 'void GCodeInput::readFromSerial()',
          'if(!pendingAck.pending &&', 'readFrame();', 'serviceTransportTx();')
    order(files, 'GCodeInput.h', 'keepAliveIntervalMs = 2000;')
    order(files, 'Commands.cpp', 'void Commands::commandLoop()', 'GCodeInput::readFromSerial();',
          'GCodeInput::serviceEmergencyInput();', 'GCodeInput::dispatchDeferred()',
          'Commands::executeGCode(code);', 'GCodeInput::popCurrentCommand();',
          'Commands::checkForPeriodicalActions(Processing);', 'void Commands::checkForPeriodicalActions(',
          'GCodeInput::keepAlive(state);', 'const bool regulated = serviceTemperatureTick();',
          'if (state == NotBusy &&', 'GCodeInput::readFromSerial();',
          'void Commands::printTemperatures(', 'if ((now - lastTemperatureSignal) > 1000)',
          'if (current.displayReadingFresh(now))', 'if (readOptionalSensorTemperature(',
          'if (Printer::strainGauge.readDigits(', 'Com::println();')
    order(files, 'GCodeCommands.cpp', 'case 105: return reportTemperature(com);')
    order(files, 'GCodeThermal.cpp', 'void reportTemperature(GCode* com)',
          'Commands::printTemperatures(com->hasX());')
    order(files, 'UsbSerial.h', 'transmitBufferSize = 64;', 'transmitCapacity = transmitBufferSize - 1;')
    order(files, 'UsbSerial.cpp', 'bool UsbSerial::tryWriteSpan(', 'tx_.head = head;',
          'armTransmit(tx_.tail, head);', 'inline void UsbSerial::transmitInterrupt()',
          'if(tx_.head==tail)', 'UCSR0B &= ~_BV(UDRIE0);', 'return;',
          'UDR0=tx_.bytes[tail];', 'tx_.tail=next;')
    return wait_mesh.sense.DIGEST


def timing(a, b, x, middle, pause=0):
    """From N58 start, A=LF58, b=end62, pause directly before byte 17 of N63.

    Force LF59 into the shifter at t and byte 17 to end at t+x. Negative
    idle means too many output bytes. Positive idle is required *on TX*.
    """
    if any(type(n) is not int or n < 0 for n in (a, b, x, middle, pause)) or not (
            a >= FIRST_ACK and b >= FIRST_END62 and 1 <= x <= LIMIT):
        raise ValueError('Bad V1 wire prefix or candidate phase')
    start = max(b, a + FRAME)
    end = start + 19 * FRAME + pause
    t = end - 2 * FRAME - x
    lf = t + FRAME
    extra = lf - a - len(ACK59) * FRAME
    assert extra == 12 * FRAME - x + max(0, b - a - FRAME) + pause
    assert max(end, lf + FRAME) + 32 == t + x + 1312
    return dict(lf=lf, extra=extra, idle=extra - middle * FRAME,
                previousCanFinish=pause >= preceding(P, x, 82))


def following(n):
    """Necessary TX2 price if n bytes have been published behind LF59 by Timer1."""
    if type(n) is not int or n < 0:
        raise ValueError('Expected count of later published bytes')
    if n >= CAPACITY:
        return 'offWire' if n >= CAPACITY + 2 else 'outsideRing'
    costs = set()
    for tail in range(64):
        head = (tail + 1 + n) & 63
        assert zmove_wait.selected(head, tail, None) == 74   # TX1 sends LF
        costs.add(zmove_wait.selected(head, tail, None, 1))  # next or empty
    tx, = costs
    return tx


def check(root):
    source = anchors(root)
    packets = profile()
    assert packets[58][4] == 105 and len(packets[58]) == 7
    assert [len(packets[n]) for n in range(59, 65)] == [19] * 6
    assert sum(map(len, (packets[n] for n in range(58, 63)))) * FRAME == FIRST_END62
    assert len(ACK58) == len(ACK59) == 7 and len(TEMP) == 66 and len(BUSY) == 18
    assert [following(n) for n in range(66)] == [61] + [74] * 62 + ['outsideRing'] * 2 + ['offWire']
    for tx, read in ((61, 1312), (74, 1325)):
        row = thermal.predict(1, -15, tx)
        assert row['prior'] == 74 and row['at'] - 40 == P and row['first'] == read
        assert thermal.g.wait_train.PREFIX[tx] == ACK59[-2:]
    assert read - 1312 == LIMIT
    cases = {}
    for name, line in [('none', b''), ('busy', BUSY), ('fullT', TEMP), ('both', TEMP + BUSY)]:
        m = len(line)
        slots = [timing(FIRST_ACK, FIRST_END62, x, m) for x in range(1, LIMIT + 1)]
        assert not any(s['previousCanFinish'] for s in slots)
        assert (slots[-1]['lf'], slots[0]['lf']) == (64627, 64639)
        # When LF58 rather than E62 determines the next start, there
        # is no slack from the preceding RX train. Check every phase.
        for x in range(1, LIMIT + 1):
            a = FIRST_END62 - FRAME
            assert timing(a, FIRST_END62, x, m)['extra'] == 7680 - x
            paused = timing(a, FIRST_END62, x, m, preceding(P, x, 82))
            assert paused['previousCanFinish'] and paused['extra'] == 7794
        cases[name] = dict(bytes=m, minLF59=max(FIRST_ACK + m*FRAME, 26*FRAME) + 7*FRAME,
                           maxIdleIfContinuous=slots[0]['idle'], idleMinAt7794=max(0, paused['idle']))
    assert cases['both']['maxIdleIfContinuous'] == -2561
    return dict(source=source, cases=cases, runHistory=False, releaseProof=False)


def trace(d):
    """Reconstruct actual LF and UDR times on a healthy buffered V1 trace."""
    from . import transport
    first = transport.warm.common(d)
    zero = d['packets'][43][1]
    assert d['hold'] == d['acks'][38][1] + FRAME and not d.get('retry')
    transport.warm.wire(d, first['at'], delay=zero - d['hold'])
    lines, _, (pubs, writes, ends, raw, _) = transport.output(d, first)
    a, lf = [d['acks'][i][1] - zero for i in (43, 44)]
    b = d['packets'][47][2] - zero
    e = d['packets'][48][2] - zero
    assert e == max(b, a + FRAME) + 19 * FRAME
    assert d['packets'][49][:2] == [64, zero + max(e, lf + FRAME)]
    i = raw.index(ACK58) + len(ACK58)
    j = raw.index(ACK59) + len(ACK59) - 1
    assert (ends[i-1], ends[j]) == (zero+a, zero+lf)
    middle = raw[i:j+1-len(ACK59)]
    idle = lf - a - (len(middle)+len(ACK59)) * FRAME
    assert idle >= 0
    phase = e - FRAME - lf
    if 1 <= phase <= LIMIT:
        assert timing(a, b, phase, len(middle))['idle'] == idle
    # Test the *specific* prepared handoff. A long LF interval alone
    # does not witness CR in UDR, a pending LF, or either nested vector.
    t = ends[j] - FRAME
    timer = t - P
    n = bisect_left([s for s, *_ in pubs], timer) - (j+1)
    ctrl = [v for s, _, addr, v, *_ in d['txevents'] if addr == transport.uart.CTRL and s < timer]
    nested = {s:pc for s, pc, parent in d['txSelections'] if parent == 17}
    checks = dict(phase=1 <= phase <= LIMIT, armed=bool(ctrl and ctrl[-1] & 32),
                  timer=any(s == timer and t < end for _, s, end in d['rows']['17']),
                  crBuffered=writes[j-1] < timer and ends[j-2] == t-FRAME and ends[j-1] == t,
                  lfWrite=writes[j] == timer+207, priorTX=nested.get(timer+165) == 0xe7a4,
                  secondTX=nested.get(t) == 0xec26, followReady=1 <= n < CAPACITY)
    assert not all(checks.values())  # gapless N63 forces an earlier RX
    return dict(start=zero, end62=b, end63=e, lf58=a, lf59=lf, middle=middle.decode('ascii').splitlines(),
                nextLine=lines[next(k for k, r in enumerate(lines) if r[0]=='ok 59')+1][0],
                extra=lf-a-len(ACK59)*FRAME, idle=idle, requiredLF59=[e-FRAME-LIMIT, e-FRAME-1],
                lf59Head=pubs[j][0]-zero, lf59UDR=writes[j]-zero, lf59Shift=t-zero,
                actualStart64=d['packets'][49][1]-zero, preparedChecks=checks, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit(__doc__)
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True))
    for arg in sys.argv[2:]:
        data = Path(arg).read_bytes()
        print(sha256(data).hexdigest(), json.dumps(trace(json.loads(data)), sort_keys=True))
