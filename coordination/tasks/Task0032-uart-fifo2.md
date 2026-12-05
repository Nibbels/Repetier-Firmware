# Task0032 — finite two-slot UART certificate

## Decision and maintained implementation

`tools/task0032/uart_fifo2.py` independently checks a declared finite trace of
completed characters and slot releases. `UsartRx.report()` supplies **every
offered completion**, including subsequently lost IDs, and actual UDR-read
endpoints. Existing DOR timing alternatives, byte order, payload, software-ring
and motion assertions are unchanged. No production firmware changes.

The 24 positive linked RX cases require both `sufficient` and
`allOfferedIdsRead`. The 12 controls retain their distinct meanings:

| Control (each board) | FIFO2 sufficient | All offered IDs read |
|---|---|---|
| held-third-byte | false | true |
| hardware-overrun | false | false |
| software-ring-full | true | true |

The first control uses the receiver model's third completed shift-register
holding place. The certificate deliberately does not rely on that place.
Failing a sufficient certificate does not prove silicon data loss. Hardware
capacity also does not prove acceptance into the software ring.

## Counting proof and timing premises

Let q count initially completed, unread characters, including any completed
character held outside the FIFO. Let A(t) count all new completions through t
and Rminus(t) count correctly ordered releases strictly before t. The condition
is `q + A(t) - Rminus(t) <= 2` at every completion, with q <= 2 initially.
Arrival wins a tie even when the receiver simulator separately explores the
favorable bus-event order.

For an empty initial state, each character i must be released strictly before
completion of i+2, when that successor exists. For one initial character its
deadline is the second new completion; for two initial characters their
deadlines are the first and second new completions. A release must match the
complete offered FIFO sequence and cannot precede its own completion. Missing,
duplicate, reordered and unknown reads cannot create capacity credit. At most
two unread tail characters may satisfy the finite capacity test; complete
drainage is reported and required separately where promised.

For independently justified start separation Tmin and completion-latency span
J, the two-successor completion gap is at least `2*Tmin-J`. An independently
proved tagged completion-to-slot-release response R suffices when
`R+J < 2*Tmin`, together with the initial deadlines. J is subtracted once
between the endpoints. `R <= 1279` is only the conditional integer case
Tmin=640, J=0; this change establishes no numerical silicon jitter bound.

A global service proof must apply through the first hypothetical violation,
without assuming global loss freedom to justify its response bound. At most
one older unread character then follows from established deadlines; an older
ISR tail after its UDR read still contributes execution carry-in. The existing
pending-flag budget and its 64-cycle visibility allowance are not an
independently proved completion-to-RXC bridge. The declared LDS-end
`readComplete` is not a new silicon bus-timing measurement. Observed slack is
neither an extra mask allowance nor a certified jitter budget. Existing demand,
arrival, P0 and unrestricted IRQ fields remain untouched; `releaseProof=false`.

## Verification and preserved evidence

Qualified predecessor `ab8eeb9e8eed3b7279deab52a5ff08c0d545579a` passed exact push
[Canonical #1827](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47110117167),
[Native/CMake/Pair #263](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47110116851),
[Supplemental #783](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47110117000).
Inspected canonical/native ZIPs match the API digests
`7fd0149d1e945dc8e889188238eeaf71f8374154e5c571d8a6d722eb77561133` and
`2f709d10e77384abb0e987bc14079f97c2083ed88d5252e2b0eba12b85c011bd`,
respectively, with exact source SHA and empty failure lists.

Local application to #1827 reproduces all 24 positive certificates and the 12
expected controls. Minimum observed successor slack is 622/399/605/617 CPU
cycles for RF1000/RF2000/RF2000v2/X44. These are finite trace observations.
The maintained host test compares tagged deadlines with an independent
unlimited-queue observer in 22,327 distinct-time and 12,634 tied/invalid-ID
histories, plus 16 directed cases and six malformed-contract guards. Existing
USART buffer tests and 20 event/read-boundary checks pass locally. Independent
review found no blocker. The exact pushed checker/report revision `f4e2f5566666cbe6bb83874c8d60dc592aaea031` subsequently passed canonical **#1829**, native/CMake/pair **#265** and supplemental **#785**. The [retained exact audit](https://github.com/Nibbels/Repetier-Firmware/tree/9037a0d84d09d1f50d4818d46643f002e729dbdf/task0032/2026-12-03/fifo2-checkpoint-1829) independently reproduces all 36 certificates and proves unchanged images and previous fields.

The preceding complete proof, 92 archived trace evaluations, independent reviews
and PWM/OVF/ADC/Timer3/5 adapter research are preserved unchanged at
[archive 4e055fe3](https://github.com/Nibbels/Repetier-Firmware/tree/4e055fe342e0145c4202b43bbfd7f6524a2c3be6/task0032/2026-12-03/fifo2-peripheral-research).
ZIP SHA256: `c9ab81a494e40ef128c60c2fb022726665827125590d2f90f5abdc79a7aa0bbd`.
Its manifest preserves every member digest. The peripheral contract and
fixed-input interface probe are preparation, not implemented joint chronology.

The [joint peripheral follow-up](Task0032-joint-peripherals.md) now implements a
bounded same-image warm PWM/OVF/ADC experiment with sticky flags, OCR rearm,
correlated Timer0/3/5 clocks, explicit GPIO and actual software timebase updates.
Real foreground, general arrival/service bounds,
E/ECMP lag, final P0 and all other Task0032 C-H obligations remain open.
FLASH FORBIDDEN.
