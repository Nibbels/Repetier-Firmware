"""Independent finite-state checks for the time grid and both material inductions."""
import json


def timer_control():
    grid, wait, response, own = 4, 12, 5, 2
    jump = (wait + response + own) // grid * grid
    checked_states = checked_claims = 0
    near_threshold = {}
    for phase in range(grid):
        # At left mark sample just completed. Wait counts down to sticky flag;
        # a negative wait is its age. In-service records the future sample.
        states = {(wait - phase, -1): 0}
        for t in range(25 * jump + wait + 2):
            next_states = {}
            least = None

            def add(due, in_service, pulses):
                key = due, in_service
                if key not in next_states or pulses < next_states[key]:
                    next_states[key] = pulses

            def sample(pulses):
                for offset in (wait - grid, wait):
                    add(offset - (t + phase) % grid - 1, -1, pulses + 1)

            for (due, in_service), pulses in states.items():
                checked_states += 1
                if in_service >= 0:
                    if in_service:
                        add(0, in_service - 1, pulses)
                    else:
                        sample(pulses)
                    continue
                # A nominal gate can sample OCF only outside an E handler.
                at_gate = pulses + (due <= 0)
                least = at_gate if least is None else min(at_gate, least)
                for k in range(26):
                    if t > k * jump + wait:
                        checked_claims += 1
                        assert at_gate >= k + 1
                if due > -response:
                    add(due - 1, -1, pulses)
                if due <= 0:
                    sample(pulses)
                    for remaining in range(own):
                        add(0, remaining, pulses)
            if phase == 0 and abs(t - 20 * jump - wait) <= 1:
                near_threshold[t] = least
            states = next_states
    assert (checked_states, checked_claims) == (10058, 88811)
    assert near_threshold == {331: 20, 332: 21, 333: 21}
    return dict(states=checked_states, windowClaims=checked_claims,
                reducedGrid=grid, reducedVisibleWait=wait,
                reducedPendingResponse=response, reducedOwnCost=own,
                minimumPulsesAtThreeTerminalTimes=near_threshold)


def ledger_control(extra_aligned):
    transitions = final_states = examined = 0
    initial_max = 16 if extra_aligned else 12
    for initial in range(initial_max + 1):
        # In the stricter contract response is counted from the first arm.
        # In the general block it is counted from its first pre-base gate.
        starts = range(initial + 1) if extra_aligned else (initial,)
        extra_positions = (0,) if extra_aligned else range(-1, 20)
        for start in starts:
            for extra_index in extra_positions:
                states = {(start, False if extra_aligned else start == 0)}
                for i in range(20):
                    next_states = set()
                    for old, emptied in states:
                        candidates = (old,) if extra_aligned and i == 0 else range(old + 1)
                        for before in candidates:
                            full = before + 1 + (i == extra_index)
                            peak_bound = initial + 2 if extra_aligned else max(initial, 1) + 2
                            assert full <= peak_bound
                            # At least one service from each post-base arm.
                            for end in range(full):
                                hit_zero = emptied or end == 0 or (
                                    before == 0 and (not extra_aligned or i > 0))
                                served = start + 20 + (extra_index >= 0) - end
                                if i == 19 and not hit_zero and served < 21:
                                    continue
                                transitions += 1
                                next_states.add((end, hit_zero))
                    states = next_states
                    examined += len(states)
                for end, _ in states:
                    final_states += 1
                    assert end <= (start if extra_aligned else max(initial, 1))
    expected = (22287, 500973, 969) if extra_aligned else (43218, 857269, 2159)
    assert (examined, transitions, final_states) == expected
    return dict(examinedLayerStates=examined, transitions=transitions, finalStates=final_states)


if __name__ == '__main__':
    print(json.dumps(dict(timer=timer_control(), generalBlock=ledger_control(False),
                          fromExtraPublication=ledger_control(True)), indent=2))
