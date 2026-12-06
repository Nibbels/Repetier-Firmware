# Task0032/0039 — exact independent E pending-window checkpoint #1710

Development evidence only. FLASH FORBIDDEN. Source/checkout
`a9b7630abdbfefc82cccb7625e90baf9fcd36359`:
[Canonical #1710](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46777062162),
[Native #146](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46777062107),
[Supplemental #666](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46777062120)
all completed success. Canonical original artifact 15554394301 SHA256
`816f0348ffb7f320dbee650927df1004373f4617397c108a0cf731bdbe5dc861`.
Native original artifact 15555118705 SHA256
`c043d6fe993ec6e4860ef405fc653051b43c8e3bea37ec20f9ca0865099af8c1`.
Both ZIP CRCs/digests, summary SHA and empty failures, all 24+16 ELF/MAP/image
manifest hashes and the native pair's tested SHA, canonical input digest,
four resolved differences and zero extracted Arduino core members were
independently checked. The comparison's native input digest identifies its
pre-comparison ZIP, not the uploaded ZIP containing the comparison report.
Supplemental artifact digests as reported by API: phase 15555765210 /
f2d987cd579f243598400e149ea46c3f550ca45992c23114d5cbf5a5232bab62;
cost 15554632534 / 0eac763ba013986ff69897e5b31e8ca46dae46bbfc145622931ce2a1f730302c.

| Canonical member | SHA256 |
| --- | --- |
| task0032/joint-chain-window.json | 0249464c3cb2e5d763b7d40e9517dbe9770c1490e42302a11357a55cbe3c03c1 |
| task0032/linked-advance-debt.json | ab17d05abcb41e6b57f475929ae97b4ab9180762595c1083c08cefc31eb784f5 |
| task0032/irq-cpu.json | 9050f36cc6010c758712f9b6cbfee7f3323d3776ad7b2ae3b6c28b0e53d75a8c |
| a73-linked.json | 76c48387dae4ee34e216b6538fe62f3472ce2d98c755fb8c760b187ce873c27e |
| task0032/advance-service.json | bd5393b1052f0f193f52b312abb5e0d3ad798cbd4eb3f05676622f9bb779e9fc |

## Independent conditional E pending bound

5888 new arithmetic cases passed. At 160000 CPU cycles, for a continuously
armed, eligible fixed-sign epoch with stable example calibration, the
independently clock-bounded pending episodes and linked pending-gate
response yield:

| Board | Compare count upper (incl. carry) | Pending episode upper | Foreground blocked DURING pending upper cycles | Per-pending response upper incl. 64 visibility | Complete pulse lower |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 71 | 73 | 67452 | 5307 | 17 |
| RF2000 | 71 | 73 | 87381 | 5868 | 15 |
| RF2000v2 | 64 | 66 | 79002 | 5868 | 15 |
| RF2000-X44 | 71 | 73 | 72854 | 5444 | 16 |

Timer1 pending-specific aggregate and complete unavailable upper both
saturate the 160000-cycle window. The separate per-pending bound supplies
the positive pulse lower. These are conservative conditional service
bounds, not operating limits or evidence of actual deadline failure.
Global foreground demand and full-window mask envelope remain null.
Prior [#1706 exact nested E comparison](Task0032-evidence-1706.md) remains
the observation reference; archives for #1705/#1706 are durably retained
in [manifest](https://github.com/Nibbels/Repetier-Firmware/blob/d4c810117c9c4e9355d7ae7bf3cbda0c345b05d9/task0032/2026-12-01/push-evidence-1705-1706/manifest.json).

## Next diagnostic — independent prepared arrivals and disjoint linked work

No production source changed. For the existing prepared fixture (uniform
vMax and acceleration, fixed geometry, ordinary ready single-slot queue),
both initialized roots are <= vMax; bounded reduced energy stays in
[0,vMax²] and changes by at most drop=2*acceleration per slot. DigitFlow
can only reduce the target. An exact quotient ceil(32000000/(r0+r1))
is at least ceil(16000000/vMax); the rest-triangle fallback cannot shorten
this. For a nominal slot completed under the reviewed compare-anchor
contract, its base E stores precede the anchor; the next slot follows the
full destination period, including joins. Retry, deferred E suffix and
correctly preserved long/CMP splits cannot shorten the interval. These
premises explicitly exclude temporary TOP wrap, early compare, ownership
changes, stop/abort, unready queue, or packed slots. Same-image replay
checks remain necessary, not a proof over all concurrent workloads.

Feed this independently derived period to the existing compressed
Bresenham chain oracle, both for E first-store arrivals and for all primary
anchors. Preserve the observed-minimum-period envelope as separate
diagnostic. E absolute/net base and split-store bounds use the explicitly
injected Q23 ratio upper (419430 remains diagnostic). For Advance, at most
ceil(sqrt(drop)) root change per regular slot yields ceil(gain*dRoot/65536)
lead change; maximum lead = floor(vMax*gain/65536). Account for a vector
crossing either window edge, at most two transition vectors per segment,
and lead changes due to initial entry / finish / join with possibly
different gain; no extra lead owner admitted. Count lead publications,
variation, net lead, total absolute additions and atomic mutations.
Check all actual serial and nested finite-window maxima against these
independently supplied values. A plan-only vector consumes a logical slot;
initialization/retirement charged separately. Use the linked class tags
to partition work into transition, plan-only and all other (including
retry, CMP-only and idle); preserve the maximum CFG own and blocked cost
per class. The count of the remainder and thus total Timer1 cost are
deliberately null, not zero. Source-span fingerprints bind the reviewed
anchor, energy, lead and compare chronology; changed spans require review,
not blind checksum refresh. The next CI tests the exact actual-source and
linked premises and the independent arithmetic; not release authorization.

The remaining path to reduce pessimism is independent retry/CMP-only and
idle/control arrival counts (not derived from successful slot rate),
class-restricted blocked CPU and joint response, foreground completion
and global mask bounds, and physical lag tolerance. No production grouping
or speed chosen. Other chat owns LTO and doHeatBedZCompensation separately.
