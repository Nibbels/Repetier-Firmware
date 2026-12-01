#!/usr/bin/env python3
"""Exhaustive abstract USART0 TX wake interleavings, not an AVR proof.

Premises: one sequential foreground publisher, atomic head/tail byte
access, publication before wake, only the non-nesting UDRE ISR consumes
or disarms, no other UCSR0B writer after cold init. A successful span
contains 1..free bytes. Hardware readiness is adversarial: any enabled
ISR may execute between foreground phases. Payload and resend marker
semantics are outside this model; existing actual-source replays remain
mandatory.
"""
from collections import deque


def replay(capacity, mode):
    start = (0, False, 0, 0)
    queue = deque([start])
    seen = {start}
    edges = max_empty = 0
    bound = {"legacy": 2, "wake": 1, "last-byte": 0}[mode]
    while queue:
        count, enabled, phase, empty_run = state = queue.popleft()
        assert 0 <= count <= capacity
        if phase == 0:
            assert enabled or count == 0, (mode, state, "lost wake")
        if mode == "last-byte":
            assert not enabled or count > 0, (mode, state, "empty admission")
        assert empty_run <= bound, (mode, state)
        max_empty = max(max_empty, empty_run)
        successors = []
        if phase == 0:
            successors.extend((count+n, enabled, 1, empty_run)
                              for n in range(1, capacity-count+1))
        elif phase == 1:  # snapshot UCSR0B
            if mode == "legacy":
                successors.append((count, enabled, 3, empty_run))
            elif enabled:
                successors.append((count, enabled, 0, empty_run))
            else:
                successors.append((count, enabled, 2, empty_run))
        elif phase == 2:  # inspect tail after observing disabled
            assert not enabled
            successors.append((count, enabled, 3 if count else 0, empty_run))
        elif phase == 3:  # delayed enable store
            if mode != "legacy":
                assert not enabled and count > 0
            successors.append((count, True, 0, empty_run))
        if enabled:
            if count:
                successors.append((count-1, mode != "last-byte" or count > 1, phase, 0))
            else:
                successors.append((count, False, phase, empty_run+1))
        for nxt in successors:
            edges += 1
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return len(seen), edges, max_empty


if __name__ == "__main__":
    expected = {"legacy": (952, 7501, 2), "wake": (635, 4854, 1),
                "last-byte": (318, 2396, 0)}
    for mode, value in expected.items():
        result = replay(63, mode)
        assert result == value, (mode, result, value)
        print(mode, result)
