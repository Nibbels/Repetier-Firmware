"""Charge four parts of the Timer1 interior and check transition horizons on #289.

Run with paired-48-60.z t1pc-48.json or paired-96-60.z t1pc-96.json.
Generate the second argument with g1_rx_t1_pc.py. PC ranges and instruction
costs are specific to that ELF. These are current costs, not achievable gains.
"""
from argparse import ArgumentParser
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json
import zlib

from g1_rx_repeat_cost import CAPTURES, ELF, MERGE

PROFILES = {48: 'c22051f09e8d509106a9dfcb21a397d86d3c93d7ef6e2d25af1fa83f91645018',
            96: 'eb1182a2d9d544ae5a87d4cd740c08770d55f4b4fb1753abedddf651a3f59e2a'}


def horizons(events, profile):
    # Only the raw divisor result is a candidate for reuse. A flattened
    # horizon (zero or UINT32_MAX) is specific to the prior exit reservation.
    def parameters(state):
        move = state['profile']
        rate, acceleration = move['maximumRate'], move['acceleration']
        raw = (rate**2-1)//(2*acceleration)+1
        assert 0 < raw < 0xffffffff and state['clock']['steps'] in (0, raw, 0xffffffff)
        return rate, acceleration, raw

    eligible = {'repeat': 0, 'newSlot': 0}
    flattened = transitions = 0
    for e in events[768:2304]:
        a, b = e['before'], e['after']
        if a['profile']['remaining'] != 1:
            continue
        transitions += 1
        assert a['generation']+1 == b['generation']
        old = parameters(a)
        if old == parameters(b):
            if a['clock']['steps'] == old[2]:
                eligible['repeat' if a['activePointer']==b['activePointer'] else 'newSlot'] += 1
            else:
                flattened += 1
    n = profile['n']
    assert transitions == n//2
    assert (eligible['repeat'], eligible['newSlot'], flattened) == {48:(12,12,0), 96:(21,17,3)}[n]
    cost = sum(ticks for kind in ('middle-repeat', 'middle-newSlot')
               for pc, ticks in profile['cycles'][kind].items()
               if pc != 'entry' and 0xceda <= int(pc,16) < 0xcf1e)
    assert cost == {48:14040, 96:27963}[n]
    return dict(eligible=eligible, flattenedEvenWithEqualInputs=flattened, allDivisionCycles=cost)


def audit(data, profile):
    n = profile['n']
    assert sha256(data).hexdigest() == CAPTURES[n] == profile['capture']
    normalized = json.dumps(profile, sort_keys=True, separators=(',', ':')).encode()
    assert sha256(normalized).hexdigest() == PROFILES[n]
    run = json.loads(zlib.decompress(data))
    assert run['testedMerge'] == MERGE and run['elf'] == profile['elf'] == ELF
    row, = run['rows']
    assert row['status'] == 'completed' and not row['releaseProof']
    events = [e for e in row['newGenerationEnergyBoundaries']['records'] if e['consumedSlots']]
    assert len(events) == 3072
    hits, changes, flat = [], [], set()
    for index, event in enumerate(events):
        state = event['before']
        clock, move = state['clock'], state['profile']
        rate, energy = clock['peak'], clock['ticks']
        assert 0 <= energy <= move['maximumRate']**2
        assert isqrt(energy) == rate
        left = move['remaining'] - 1
        if (left > 0 and state['queuedRate'] == rate == move['maximumRate']
                and (left > clock['steps'] or energy <= state['queuedExitEnergy'])):
            # Only an unscaled maximum forces exact energy by the ceiling.
            # The live scale and brake checks must still run.
            assert energy == rate**2
            nxt = event['after']['clock']
            if nxt['ticks'] != energy:
                assert event['timerCommit']['periodPublications']
                changes.append((index+1, state['generation'], rate, nxt['peak']))
            if 768 <= index < 2304:
                assert not event['timerCommit']['periodPublications'] and nxt == clock
                assert left <= clock['steps'] and energy <= state['queuedExitEnergy']
                hits.append(index)
                if not events[index-1]['timerCommit']['periodPublications']:
                    prior = events[index-1]['before']
                    assert prior['generation'] == state['generation'] and prior['clock'] == clock
                    assert prior['queuedExitEnergy'] == state['queuedExitEnergy']
                    flat.add(index)
    assert changes == ([(2712, 43, 9142, 9116)] if n == 48 else [])
    assert len(flat) == {48: 1488, 96: 1129}[n]

    c = {int(pc, 16): ticks for pc, ticks in profile['cycles']['middle-inner'].items()
         if pc != 'entry'}

    def total(lo, hi):
        return sum(t for pc, t in c.items() if lo <= pc < hi)

    count = profile['counts']['middle-inner']
    assert count == 1536 - n//2
    stack = total(0x393a0, 0x393b2) + total(0x39416, 0x39428)
    assert stack == 36*count and total(0x393a0, 0x395aa) == 79*count
    # One out of three stopBraking calls, with its caller-side branch.
    assert total(0x3266c, 0x32686) == 3*17*count
    second = total(0x19a34, 0x19a46) + 17*count
    assert second == 30*count and c[0x19a34] == 5*count
    # Distinguish post-rounding equality from a change to leadSteps_.
    assert c[0x39616] == 5*count
    unchanged = count - c.get(0x32762, 0)//2
    assert c[0x32760] == count + unchanged
    assert unchanged == {48: 1512, 96: 1475}[n]
    lead = (5+14)*unchanged
    # Attribute only the mul calls originating at the exact-energy test.
    assert total(0xc8a6, 0xc8c4)*2 == 23*c[0xc8a6]
    assert c[0x31762] == 5*len(hits) and c[0x31782] == 2*len(hits)
    square = total(0x3175e, 0x31782) + 23*len(hits)
    assert square == 44*len(hits)
    # Alternative to the square-only slice. Rate, target, remaining and
    # exit checks on the long branch through BRCC, then the square.
    # No live scale, brake, Advance or interval load included.
    assert c[0x31732] == 2*len(hits) + c.get(0x31734, 0)//2
    repeated = (8+8+21+22+44)*len(flat)
    return dict(lines=n, inner=count, zPushPop=stack, secondStopPause=second,
                unchangedLead=lead, exactSquare=square, changedDespiteMaximum=changes,
                charged=stack+second+lead+square, alternativeRepeated=repeated,
                alternativeCharged=stack+second+lead+repeated,
                horizon=horizons(events, profile), releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('profile', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.capture.read_bytes(), json.loads(args.profile.read_bytes()))))
