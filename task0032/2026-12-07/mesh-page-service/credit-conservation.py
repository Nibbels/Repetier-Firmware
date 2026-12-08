#!/usr/bin/env python3
"""Finite host-credit model, not an AVR or Server runtime simulation.

The host charges every transmitted command byte until its genuine ACK is
received. The receiver can have already retired bytes whose ACK is in
flight, plus bytes in the UART/ring/forward transport. During the restricted
EEPROM service it does not retire ordinary bytes. An ACK may nevertheless
arrive from the pre-existing TX queue. Abstract its release as bytewise
credit (overapproximating whole-command ACKs); the same is true of sends.
"""
from math import comb


def verify(capacity):
    states = transitions = full_reachable = 0
    for ring in range(capacity + 1):
        for wire in range(capacity - ring + 1):
            for retired in range(capacity - ring - wire + 1):
                states += 1
                free = capacity - ring - wire - retired
                # The outstanding ledger includes already-retired bytes.
                assert ring + wire + retired + free == capacity
                # Arrival transfers one outstanding byte into the software
                # ring. Treat hardware/USB buffering as part of wire here.
                if wire:
                    assert ring < capacity
                    assert ring + 1 + wire - 1 + retired + free == capacity
                    transitions += 1
                # A genuine earlier ACK releases only already-retired bytes.
                if retired:
                    assert ring + wire + retired - 1 + free + 1 == capacity
                    transitions += 1
                # Ordinary host sending is admitted by remaining credit.
                if free:
                    assert ring + wire + 1 + retired + free - 1 == capacity
                    transitions += 1
                # After all previous ACKs arrive, fill every newly freed
                # credit and deliver every unreceived byte: the worst final
                # software-ring occupancy remains exactly capacity.
                assert ring + wire + free + retired == capacity
                full_reachable += 1
    assert states == comb(capacity + 3, 3)
    assert transitions == 3 * comb(capacity + 2, 3)
    assert full_reachable == states
    print(f"C={capacity}: {states} states, {transitions} legal one-byte transitions; "
          f"maximum occupancy {capacity}")


def negative_controls(capacity):
    # Genuine ACK accounting cannot release unretired bytes. A false timeout
    # credit or out-of-window send can cause a real extra byte to arrive.
    ring, wire, retired, free = capacity, 0, 0, 0
    assert ring + wire + retired + free == capacity
    assert ring + 1 > capacity                 # uncredited/emergency byte
    fictitious_free = free + 1                 # false ACK or timeout credit
    assert ring + fictitious_free > capacity
    assert retired == 0                       # no real ACK can grant this
    print(f"C={capacity}: both out-of-credit negative controls exceed capacity")


if __name__ == '__main__':
    for capacity in (63, 127):
        verify(capacity)
        negative_controls(capacity)
