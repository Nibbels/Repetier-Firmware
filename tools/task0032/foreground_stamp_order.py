"""Finite actual-CPU equivalence for one TCNT3 ADC-batch stamp tie.

Never modify the raw reports, hardware state, or actual input schedules.
The caller still compares every other reported field exactly.
"""
import hashlib


def verify_foreground_stamp_orders(cases, states, img):
    assert len(cases) == len(states) == 4
    common = ('words', 'minimumSp', 'postTieInstructions', 'postTieAccesses',
              'postTieMmioWrites', 'postTieExecutionSha256')
    witnesses = [s['stampAccessWitness'] for s in states]
    first = witnesses[0]
    assert all(all(w[k] == first[k] for k in common) for w in witnesses)
    assert all(first[k] > 0 for k in common[2:5])
    words = first['words']
    for key, word in words.items():
        name = word['symbol']
        assert key in name and img.addr(name) == word['address']
        assert img.sizes[name] == word['size']
        assert 0x200 <= word['address'] < word['address'] + word['size'] <= first['minimumSp']
    batch, stamp = words['heaterBatchStart'], words['heaterSampleStamp']
    assert batch['size'] == 2
    batch_addr, stamp_base = batch['address'], stamp['address']
    assert batch_addr + 2 <= stamp_base or stamp_base + stamp['size'] <= batch_addr
    order_pairs = set()
    equivalent_events, equivalent_state, identity = None, None, None
    rows = []
    for case, state, w in zip(cases, states, witnesses):
        p = case['actualPeripherals']
        initial = p['initialState']
        tie, = p['timer16ReadCoincidences']
        assert tie['timer'] == 3 and tie['lastCycle'] == tie['firstCycle'] + 1
        early, late = tie['beforeClock'], tie['afterClock']
        assert 0 <= early <= 65535 and late == (early + 1) & 65535
        order = initial['timer16ReadOrder']
        assert order in ('early-before-clock', 'late-after-clock')
        selected = early if order == 'early-before-clock' else late
        assert tie['selected'] == selected
        assert tie['clockOrder'] == ('before' if selected == early else 'after')
        assert tie['logicalAccessBoundary'] == (tie['firstCycle'] if selected == early else tie['lastCycle'])
        order_pairs.add((initial['adcStartTieOrder'], order))
        events = w['events']
        def between(addresses, lo, hi, operation=None):
            return [i for i, e in enumerate(events) if e['address'] in addresses and
                    lo <= e['cycle'] < hi and (operation is None or e['operation'] == operation)]
        def pwm_at(cycle):
            service, = [v for v in p['actualPwmServices'] if v['start'] <= cycle < v['end']]
            return service
        t = tie['firstCycle']
        origin = pwm_at(t)
        batches = p['adc']['resultReads'][31::32]
        i, = [j for j, b in enumerate(batches) if origin['start'] <= b['highCycle'] < t]
        following = batches[i+1]
        assert origin['end'] < following['highCycle']
        publish = pwm_at(following['highCycle'])
        channels = initial['adcChannels']
        assert len(set(channels)) == len(channels) and stamp['size'] == 2 * len(channels)
        index = channels.index(following['channel'])
        assert not any(b['channel'] == following['channel'] for b in batches[i+2:])
        address = stamp_base + 2 * index
        current_identity = (t, early, late, address, following['highCycle'], p['stopCycle'])
        if identity is None:
            identity = current_identity
        assert identity == current_identity
        # Observe both physical latch bytes and the actual batch-start write.
        tr = between((0x94, 0x95), t, origin['end'], 'read')
        assert [events[j]['address'] for j in tr] == [0x94, 0x95]
        assert events[tr[0]]['cycle'] == t
        for j in tr:
            _, op, args, _ = img.code[events[j]['pc']]
            assert op == 'lds' and int(args[1], 0) == events[j]['address']
        assert events[tr[0]]['pc'] + img.code[events[tr[0]]['pc']][0] == events[tr[1]]['pc']
        ba = (batch_addr, batch_addr+1)
        sa = (address, address+1)
        bw = between(ba, events[tr[-1]]['cycle']+1, origin['end'], 'write')
        sw = between(sa, following['highCycle'], publish['end'], 'write')
        assert sorted(events[j]['address'] for j in bw) == list(ba)
        assert sorted(events[j]['address'] for j in sw) == list(sa)
        br = between(ba, max(events[j]['cycle'] for j in bw)+1,
                     min(events[j]['cycle'] for j in sw))
        assert {events[j]['address'] for j in br} == set(ba)
        assert all(events[j]['operation'] == 'read' and
                   following['highCycle'] <= events[j]['cycle'] < publish['end'] for j in br)
        # The published word is not read, even between its two stores,
        # and is not overwritten before the final snapshot.
        assert between(sa, min(events[j]['cycle'] for j in sw), p['stopCycle']+1) == sw
        patched = [dict(e) for e in events]
        for indices, base in ((tr, 0x94), (bw+br, batch_addr), (sw, address)):
            for j in indices:
                e = events[j]
                offset = e['address'] - base
                assert e['vector'] == 22 and 0 <= offset < 2
                assert e['value'] == (selected >> (8 * offset)) & 255
                _, op, args, _ = img.code[e['pc']]
                if j in bw+br:
                    assert op == ('lds' if j in br else 'sts')
                    assert int(args[1 if j in br else 0], 0) == e['address']
                if j in sw:
                    assert op in ('st', 'std', 'sts')
                patched[j]['value'] = (early >> (8 * offset)) & 255
        if equivalent_events is None:
            equivalent_events = patched
        assert patched == equivalent_events, 'another watched access differs'
        assert state['sramStart'] == 0x200
        ram = bytearray.fromhex(state['sramHex'])
        regs = bytes.fromhex(state['registersHex'])
        assert len(ram) == 8192 and len(regs) == 32
        tail = regs + bytes([state['sreg']]) + state['stackPointer'].to_bytes(2, 'little')
        assert hashlib.sha256(ram + tail).hexdigest() == state['sha256'] == p['finalCpuAndSramSha256']
        off = address - state['sramStart']
        assert int.from_bytes(ram[off:off+2], 'little') == selected
        ram[off:off+2] = early.to_bytes(2, 'little')
        compared = bytes(ram) + tail
        if equivalent_state is None:
            equivalent_state = compared
        assert compared == equivalent_state, 'another CPU/SRAM byte differs'
        rows.append(dict(order=order, adcOrder=initial['adcStartTieOrder'], selected=selected,
                         rawSha256=state['sha256'], publication=[events[j] for j in sw],
                         affectedAccesses=[events[j] for j in sorted(tr+bw+br+sw)]))
    assert order_pairs == {(a, t) for a in ('write-before-edge', 'edge-before-write')
                           for t in ('early-before-clock', 'late-after-clock')}
    return dict(comparedSha256=hashlib.sha256(equivalent_state).hexdigest(),
                stampAddress=hex(identity[3]), stopCycle=identity[-1], rows=rows,
                executionWitness={k: first[k] for k in common}, releaseProof=False,
                scope='One observed TCNT3 latch tie, identical post-tie execution/MMIO, '
                      'actual following ADC stamp publication and no later use in this finite replay')
