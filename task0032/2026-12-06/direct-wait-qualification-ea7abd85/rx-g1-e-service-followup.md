# Follow-up: distinguish RX line rate, G1 planning capacity and E-service debt

Exact historical qualified #147 test merge ea7abd851b00f75242888c5e1de279d19c561539, canonical #2015, artifact 15987105360, SHA256 12a1188b3c4b548ba896da8d5db0c02a57965b92bc3dcbacdf185e2bddd1a34e. Recomputed from the actual ZIP summary (no failures) and task0032/linked-advance-debt.json; source member jointSustainedRxCases. No new firmware experiment. This is a finite warm diagnostic and not a final-image throughput or latency certificate.

## Eight cases (four boards, two uniform old-OCR outcomes)

All eight receive 1728/1728 offered bytes at nominal 20000 RX bytes/s with no loss, sufficient finite FIFO2 certificate, UDR-to-consumer backlog upper 110 and final pending E zero. Each input comprises 1600 comment bytes plus 128 checked command bytes. Exactly one admitted/published G1 frame is 18 bytes; the other 11 commands are G21 rejection controls. Both old-OCR modes give identical selected metrics per board.

| Board | Min FIFO slack clocks | Max atomic E pending (steps) | Max observed outstanding age (clocks) | prepareQueueMove own body clocks | prepareCheckedMove own body clocks | updateLookahead own body clocks |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 330 | 22 | 57041 | 22206 | 11300 | 204 |
| RF2000 | 373 | 25 | 65990 | 22239 | 11300 | 204 |
| RF2000v2 | 313 | 37 | 106455 | 21982 | 11258 | 204 |
| RF2000-X44 | 316 | 22 | 57316 | 22206 | 11300 | 204 |

The actual planner observer defines ownBodyCycles by intersection with foreground slices; nested IRQ execution is excluded, nested foreground calls are included. Do not sum parent and child figures. The observed one G1 publishes 8 primary and 4 nominal E steps, vMax=384; this is not a representative dense physical workload.

## Consequence for next qualification

At 16 MHz, sustained 20000 bytes/s leaves 800 clocks/byte. For an 18-byte binary G1 frame the entire CPU budget would be 14400 clocks per frame. The observed prepareQueueMove alone needs 21982–22239 clocks (153–154.4% of that total). **If** a dense workload incurred the same per-move cost, a planning-only arithmetic ceiling would be about 12.95–13.10 kB/s, even before parser, IRQ, thermal and other foreground demand. This is not a universal upper bound on G1 throughput: geometry, queue occupancy and possible different paths can change the cost. The next comparison must hold admitted geometry and queue refill conditions fixed, distinguish exclusive parent/child CPU charges, and separately report the physical braking/step-rate bound. The cost of this one frame does not justify removing validation or changing cadence.

The measured E maxima are total atomic pending including Advance, not independent nominal tracking error. RF2000v2 is the largest observed debt/age in this fixture (37 steps, 106455 clocks = about 6.65 ms), all settled at the end. No permitted lag tolerance or sustained supply is selected by this finite case. Next use existing nominal/lead arrival envelope and physical service/response proof on representative ordered manifests; compare signed base/lead/pulse ledgers, directional reversals, ECMP and service outages. Do not infer sufficient group selection from this single comment-heavy input.

The current green evidence demonstrates RX admission under its declared load, not dense G1 planning at target bandwidth. Keep that distinction in the final Task0032 acceptance. Rebind once to the final integrated images.
