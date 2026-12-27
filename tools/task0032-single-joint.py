"""Joint UART and motion timing on the actual heated AVR replay.

The FIFO implication applies to every execution satisfying the opportunity
envelope. A finite observation of that envelope cannot establish it for a
different execution. Clocks are half-open and a nested child owns its time.
"""
from array import array
from bisect import bisect_left, bisect_right
from collections import Counter
from contextlib import contextmanager
from itertools import product
from unittest.mock import patch


@contextmanager
def observe(*, fade):
    """Use the simulator's actual post-priority RX selection hook."""
    import g1_stream_linked as stream
    import slots_2929
    times = array('I')

    class Warm(slots_2929.Slots):
        def __call__(self, t, pc, outer):
            times.append(t)
            super().__call__(t, pc, outer)

    class Printing(stream.NestedE):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.rx_slot = lambda t, pc, outer: times.append(t)

    hook = patch.object(slots_2929, 'Slots', Warm) if fade else patch.object(stream, 'NestedE', Printing)
    with hook:
        yield times
    assert times


def envelope(slots, selections=(), gates=()):
    """Bound selection minus completion, including an older buffered byte.

    If the preceding opportunity was idle, arrival must be strictly later.
    If used, charge the preceding delay and credit one 640-clock frame.
    The first possible completion is at clock zero. This uses RX priority,
    an initially empty receiver and peripheral events before selection.
    """
    previous = -1
    wait = peak = 0
    start = count = 0
    witness = None
    guarded = -1
    used = set(selections)
    age = occupied = 0
    critical = None
    for now in slots:
        gap = now-previous
        assert gap > 0
        if wait < 640:
            wait = gap-1
            start, count = previous+1, 1
        else:
            wait += gap-640
            count += 1
        if wait > peak or witness is None:
            peak, witness = wait, (start, now, count)
        # If the previous opportunity actually started RX, the idle
        # branch is impossible on this prefix. An unused opportunity
        # proves that the oldest byte cannot yet have completed.
        age = age+gap-640 if previous in used else gap-1
        if age > occupied:
            occupied = age
        if gates and age > guarded:
            # At this boundary only byte i can be selected on the
            # observed prefix. Bound its age independently by the
            # corresponding ACK. Do not assign new work after the stream.
            i = bisect_left(selections, now)
            if i < len(gates):
                value = min(age, now-gates[i])
                if value > guarded:
                    guarded, critical = value, (now,i)
        previous = now
    assert witness and peak == witness[1]-witness[0]-640*(witness[2]-1)
    assert guarded <= occupied <= peak
    return peak, witness, guarded, critical, occupied


def credit_floor(row):
    """Whole equal-sized commands, no credit until the matching wire ACK.

    Ignore the additional host and scheduling latency. Only the byte
    spacing and 616 clocks to first frame completion are required.
    """
    host = row['hostCredit']
    commands, acks = host['commands'], host['acknowledgements']
    assert host['limit'] == 127 and len(commands) == len(acks)
    size = commands[0]['bytes']
    assert size in (18,22)
    capacity = 127//size
    frames = row['actualTx']['completedFrames']
    raw = bytes(r['value'] for r in frames)
    tx_offset = 0
    gates = []
    for i, (cmd, ack) in enumerate(zip(commands,acks)):
        assert cmd['line'] == ack['line'] == i+1 and cmd['bytes'] == ack['bytes'] == size
        assert cmd['lastFrameComplete'] < ack['wireComplete'] < ack['receivedAt']
        # The 22-byte workloads start their wire numbering at N15,
        # after the prepared prefix. Host credit indexes always start at 1.
        reply = ('ok %d\r\n' % (i+(15 if size == 22 else 1))).encode('ascii')
        assert raw[tx_offset:tx_offset+len(reply)] == reply
        tx_offset += len(reply)
        assert ack['wireComplete'] == frames[tx_offset-1]['complete']
        release = acks[i-capacity]['wireComplete'] if i >= capacity else 0
        assert release <= cmd['queued'] <= cmd['wireStart']
        gates.extend(release+616+640*j for j in range(size))
    # Idle keep-alives after the last ACK consume TX time but no credit.
    tail = raw[tx_offset:]
    assert tail == b'wait\r\n'*(len(tail)//6)
    return gates


def controls():
    # Independent enumeration of all consecutive service runs, including
    # one where neither gap alone explains the failure at equality.
    n = 0
    for gaps in product((1, 2, 639, 640, 641, 900, 1247, 1248), repeat=5):
        times = [-1]
        for gap in gaps:
            times.append(times[-1]+gap)
        expected = max(times[j]-times[i]-1-640*(j-i-1)
                       for j in range(1,len(times)) for i in range(j))
        assert envelope(times[1:])[0] == expected
        n += 1
    assert envelope([900,1886])[0]+33 == 1279
    assert envelope([900,1887])[0]+33 == 1280
    assert envelope([900,1887],[900,1887],[0,640])[2]+33 == 1280
    assert envelope([1,6,1278],[6,1278],[0,640])[2]+33 == 669
    assert envelope([1,6,1278],[6,1278],[0,1000])[2]+33 == 311
    # Price each run directly from its preceding unused boundary, even
    # if RX occupies the first or the last opportunity. The ACK gates
    # are independent lower bounds on byte completion.
    for gaps in product((3,640,852,1272), repeat=5):
        times = [-1]
        for gap in gaps:
            times.append(times[-1]+gap)
        for mask in product((False,True),repeat=5):
            starts = [t for bit,t in zip(mask,times[1:]) if bit]
            gates = [616+640*i for i in range(len(starts)+1)]
            fixed, credit = [], [-1]
            for j in range(1,len(times)):
                prior = max(i for i in range(j) if times[i] not in starts)
                ready = times[prior]+1+640*(j-prior-1)
                fixed.append(times[j]-ready)
                credit.append(times[j]-max(ready,gates[sum(mask[:j-1])]))
            _, _, guard, _, used = envelope(times[1:], starts, gates)
            assert used == max(fixed) and guard == max(credit)
    return n, 4**5*2**5


def timeline(fg, end):
    """Split the parent's inclusive time, even for unordered children."""
    spans = fg['jointSpans']
    portions, calls = [], {}
    i = pos = 0
    while i < len(spans):
        top = spans[i]
        a, b, v = top['start'], top['end'], top['vector']
        assert not top['nested'] and pos <= a < b <= end
        if pos < a:
            portions.append((pos,a,0))
        pos = a
        i += 1
        children = []
        while i < len(spans) and spans[i]['nested']:
            child = spans[i]
            assert v == 17 and child['vector'] != 17
            children.append((child['start'],child['end'],child['vector']))
            i += 1
        for lo, hi, c in sorted(children):
            assert pos <= lo < hi <= b
            if pos < lo:
                portions.append((pos,lo,v))
            portions.append((lo,hi,c))
            pos = hi
        if pos < b:
            portions.append((pos,b,v))
        pos = b
    if pos < end:
        portions.append((pos,end,0))
    assert sum(b-a for a,b,v in portions if not v) == fg['ownCycles']
    for s in spans:
        calls.setdefault(s['vector'], []).append((s['start'],s['end']))
    for v in calls:
        calls[v].sort()
    assert set(calls) == {17,21,22,23,25,26}
    starts = [a for a,_,_ in portions]

    def split(left, right):
        assert 0 <= left < right <= end
        cost = Counter()
        i = bisect_right(starts,left)-1
        while i < len(portions) and portions[i][0] < right:
            a,b,v = portions[i]
            cost[v] += min(b,right)-max(a,left)
            i += 1
        assert sum(cost.values()) == right-left
        return dict(sorted(cost.items()))

    return calls, split


def spaced_envelope(slots, selections, gates):
    """Keep every prior wire lower bound on this prefix, even after idle.

    Until selection i there can be no earlier unobserved RX service.
    At an unused slot the next byte must either be selected now (the
    first divergence), or still be incomplete. Never use a later slot
    to constrain the first divergence. No post-divergence guarantee.
    """
    assert len(gates) == len(selections) > 0
    i, floor, best, witness = 0, 0, -1, None
    for now in slots:
        floor = max(floor, gates[i])
        if now - floor > best:
            best, witness = now - floor, (now, i)
        if now == selections[i]:
            assert floor <= now
            i += 1
            if i == len(gates):
                return best, witness
            floor += 640
        else:
            assert now < selections[i]
            floor = max(floor, now+1)
    raise AssertionError("missing RX selection")


def adc_margin(per, end):
    """Cycles from each high read to the next conversion's completion."""
    assert end == per['stopCycle']
    pwm = per['actualPwmServices']
    adc = per['adc']
    assert not adc['lostResultsWhileLocked'] and not adc['resultLocked']
    assert len(adc['resultReads']) == len(pwm) == per['adcSamplesConsumed']
    n = len(pwm)
    ready = [a['cycle'] for a in adc['completions']]
    assert n <= len(ready) <= len(adc['starts']) <= n+1
    assert ready[-1] <= end
    if len(ready) == n:
        event = adc['nextEvent']
        assert adc['control'] == 0xc7 and event is not None and end < event
        if len(adc['starts']) == n:
            # The last write is visible, but even its start edge is outside
            # this trace. Only a recorded, still pending request qualifies.
            last = pwm[-1]
            assert len(last.get('adcControlWrites', ())) == 1
            write, value = last['adcControlWrites'][0]
            assert value == 0xd7 and adc['resultReads'][-1]['highCycle'] < write < last['end'] <= end
            phase = adc['prescalerPhase']
            assert 0 <= phase < 128 and phase == per['initialState']['adcPrescalerPhase']
            assert (event+phase) % 128 == 0 and event <= write+128
            if event == write+128:
                assert adc['startTieOrder'] == per['initialState']['adcStartTieOrder'] == 'edge-before-write'
                assert adc['startClockCoincidences'][-1] == dict(writeCycle=write, startCycle=event)
            # Project only the overwrite boundary, never a new sample.
            ready.append(event + 13*128)
        else:
            assert adc['starts'][-1]['cycle'] <= end and event == adc['starts'][-1]['cycle'] + 13*128
            ready.append(event)
    else:
        assert adc['control'] == 0x97 and adc['nextEvent'] is None
        assert ready[-1] == adc['starts'][-1]['cycle'] + 13*128
    margin = end
    for j, (call, result) in enumerate(zip(pwm,adc['resultReads'])):
        c = adc['completions'][j]
        assert c['channel'] == result['channel'] and c['value'] == result['value']
        assert ready[j] <= result['lowCycle'] < result['highCycle'] < ready[j+1]
        assert call['start'] <= result['lowCycle'] < result['highCycle'] <= call['end']
        margin = min(margin,ready[j+1]-result['highCycle'])
    return margin


def analyze(row, slots, *, frame_spacing=False):
    fg, per, rx = (row[k] for k in ('actualForeground','actualPeripherals','actualRx'))
    end = row['elapsedCycles']
    calls, split = timeline(fg,end)
    gates = credit_floor(row)
    services = [s for s,_ in calls[25]]
    peak, (left,right,chain), guarded, critical, occupied = envelope(slots, services, gates)
    extra = {}
    if frame_spacing:
        # Keep the original result visible and the deadline unchanged.
        extra.update(localCreditSlack=1280-33-guarded, localCritical=critical)
        tighter, witness = spaced_envelope(slots, services, gates)
        assert 0 <= tighter <= guarded
        guarded, critical = tighter, witness
    next_byte = bisect_left(services,right)
    gate = gates[next_byte] if next_byte < len(gates) else None
    assert slots[-1] <= end
    reads = rx['byteReads']
    assert len(reads) == len(gates) == len(calls[25]) == row['inputBytes'] == rx['softwareRingConsumedBytes']
    assert not rx['dorEvents'] and not rx['lostByteIds'] and not rx['firmwareLossFlags']
    previous = -640
    lo = 0
    worst = (-1,)
    with_timer1 = 0
    for i, (r, (selected, done)) in enumerate(zip(reads,calls[25])):
        ready, read = r['complete'], r['readComplete']
        assert r['id'] == i and r['status'] == 0 and ready >= previous+640
        previous = ready
        k = bisect_left(slots, ready, lo)
        assert k < len(slots) and slots[k] == selected
        lo = k+1
        assert ready >= gates[i] and read == selected+33 <= done and selected-ready <= guarded
        assert read-ready < 1280
        charged = split(ready,read)
        assert charged[25] >= 33
        with_timer1 += int(17 in charged)
        if read-ready > worst[0]:
            worst = read-ready, i, charged
    assert worst[0] == rx['maximumFrameCompleteToUdrCycles']

    # Link the same schedule to PWM and overflow deadlines, ADC reads
    # and watchdog progress. Exclude neither initial carry nor the tail.
    pwm, ovf = per['actualPwmServices'], per['actualOverflowServices']
    for v, rows, first, period in ((22,pwm,4160,4096),(23,ovf,16384,16384)):
        assert [(a['start'],a['end']) for a in rows] == calls[v]
        assert [a['due'] for a in rows] == list(range(first,end+1,period))
        assert all(r['due'] <= r['start'] and r['acknowledge'] == r['start']+5 for r in rows)
    b = max(x['rearm']-x['due'] for x in pwm)
    o = max(x['acknowledge']-x['due'] for x in ovf)
    assert b < 4032 and o < 16384
    margin = adc_margin(per, end)
    lease = per['actualPoweredLease']
    assert lease['minimumObservedLeaseLeftTicks'] > 0
    assert len(lease['grants']) == fg['thermalCompletions'] == len(per['watchdogResetInstructions'])
    tx = row['actualTx']
    assert len(tx['udrWrites']) == len(tx['completedFrames'])
    for i, (write, frame) in enumerate(zip(tx['udrWrites'],tx['completedFrames'])):
        assert write['id'] == frame['id'] == i and write['value'] == frame['value']
        assert write['accepted'] == frame['accepted'] <= frame['start'] == frame['complete']-640
    # Count every X rise including carry-in. Disclose real queue drains
    # separately from elapsed time above the armed period under supply.
    planner = row['actualPlanner']
    edges = [(x['generation'],x['cycle']) for x in planner['physicalXYZEdges']
             if x['axis'] == 'X' and x['value']]
    periods = row['armedPrimaryPeriods']
    assert [g for g,_ in edges] == [p['generation'] for p in periods]
    drained = [r['cycle'] for r in planner['countEvents'] if not r['count']]
    assert drained == sorted(drained) and drained[-1] > edges[-1][1]
    delays = []
    for (g,a), (h,c), t in zip(edges,edges[1:],periods[1:]):
        due = a+t['period']
        assert 0 < t['period'] and due <= c
        if bisect_right(drained,a) == bisect_right(drained,c):
            delays.append((c-due, g != h, due, c))
    lag, join, due, edge = max(delays)
    if len(row['hostCredit']['commands']) == 256:
        assert len(drained) == 1
    assert guarded+33 < 1280
    return dict(rx=len(reads), tx=len(tx['udrWrites']), withTimer1=with_timer1,
                rises=len(edges), emptyBeforeEnd=len(drained)-1, lag=lag, join=join,
                lagOwners=split(due,edge) if lag else {},
                opportunities=len(slots), envelopeSlack=1280-33-peak, chain=chain,
                occupiedSlack=1280-33-occupied, creditSlack=1280-33-guarded,
                critical=critical, nextByte=next_byte, gate=gate,
                interval=[left,right], owners=split(left,right), worst=worst,
                ovf=o, pwm=b, adc=margin, lease=lease['minimumObservedLeaseLeftTicks'],
                releaseProof=False, **extra)
