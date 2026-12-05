# Conditional fixed-profile joint IRQ and eligible-E cover

Follow-on to [fixed signed excursions](Task0032-fixed-signed-excursions.md).
Combine the independent prepared-profile Timer1 class counts and
phase-exclusive linked own/admission-blocked costs with the calibrated
E compare-count upper. Add the existing saturated-wire/lower IRQ ledger
for the same window. Report the resulting remaining cycle budget;
a negative residual rejects this sufficient bound, not the workload
itself. A positive residual is not a foreground completion proof.
No replay maxima enter the calculation.

For a continuously armed eligible fixed-sign epoch within that same
prepared profile, intersect the existing per-pending Timer1 blackout
and next-gate charges with the independently bounded aggregate Timer1
admission-blocked work. Preserve all lower carry, foreground per-pending
mask, resumed-instruction and flag-visibility allowances and the
per-response alternative. Do not infer a pulse lower bound for arbitrary
signed debt, held singleton, refill, mutable CMP or terminal action.
The longer 16384-cycle independent counts may be used in the existing
16383-cycle sufficient OVF response cover; no relaxed deadline.

Linked per-window assertions compare trace own cycles and intersecting
vector counts against these composed independent bounds; observed maxima
are checks only. All other generic and observed diagnostics remain
available. No production grouping, ECMP admission, mechanical tracking,
foreground completion, general service or release proof. No firmware
changes; FLASH FORBIDDEN. Exact-image CI pending.

## Predecessor evidence and local diagnostic

Exact prior source `0281e9aedf53e89217aed0d2604e0a2745227b9c`:
[Canonical #1742](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46935576078),
[Native #178](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46935576133),
[Supplemental #698](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46935576160)
all success. Original canonical artifact 15638201056 SHA256
`539f19314abddc48dd893addb16c6507373b1ade6b216e2f269bc277e074a2b2`,
native 15638738605 SHA256
`46f49da7f29314b7794beab0b4ae4f8ef5c338ab62328c9487113a8a6e62c9c8`.
Both downloaded outer SHA256, ZIP CRC, exact summary SHA, empty failures,
24+16 member hashes and exact pair/canonical digest independently verified.
All native pair differences resolved; zero extracted Arduino core members.
[Durable archive #1742](https://github.com/Nibbels/Repetier-Firmware/tree/d55138703df39a2a86d47107b7b94b1fa096bdd0/task0032/2026-12-01/push-evidence-1742), archive #21 green; selected canonical/native and original Supplemental members, manifest records all retained hashes. One-shot workflow retired at 1548f09.

#1750 failed in the linked replay: the scalar `mutations` shadowed its prefix array. No firmware change or assertion waiver. Isolated repair `11f10ce73f72847bb4f475a1c339abbf898eeb1f` renamed the scalar `mutation_upper`; exact qualification #1754/#190/#710 required before this successor.

Local arithmetic re-evaluation of 352 fixed-profile Advance windows
from #1742 (serial, nested and stable CMP; all four boards) independently
reconstructs the signed excursion and calibrated compare counts from
the prepared inputs. All observed direction/carry/compare and combined
Timer1 count/own-cycle inequalities pass. This does not execute the
new hosted report or qualify its source.

Dense nested 3x192, 5000 primary slots/s, 419430 test Q23, 10 ms:
in RF1000/RF2000/RF2000v2/X44 order, independent E compare upper
164/164/158/164 vs observed 78/78/63/78, direction upper 42 vs observed
4 on each, independent Timer1 own upper 300658/320376/320376/299298
clocks. Residual after independent IRQ charge and saturated lower
IRQ work -270042/-293888/-292190/-269095 clocks. The conservative
sufficient bound is not satisfied. In particular linked CFG class
costs still substantially overcharge observed work; neither reducing
the speed nor choosing a physical group follows from this.
