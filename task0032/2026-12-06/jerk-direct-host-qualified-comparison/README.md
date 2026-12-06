# Qualified candidate comparison: M360/M119 and the remaining G1/E decisions

Exact inputs and SHA256 in [manifest.json](manifest.json). Four canonical and native archives downloaded and their summaries checked (correct tested SHAs, empty failures). Both PRs passed canonical/native/CMake/pair/supplemental. #147 entered main with the identical tested tree. Its actual push still needs qualification; #142 is a dependent candidate. No release claim.

## Reporting regression

The preserved [host transcript](host-messages.txt.gz) has five passing board fixtures, six cases each, including RF1000-X19 cooler. It contains fifteen configured Z-jerk reports of 0.30 and five live reports of 0.28 after recalculation. The real M119 wait handler returns no settled endstop report on the five canceled cases. Old historical 0.40 behavior remains documented in the previous audit. Canonical and native resource totals agree per board. M360/M119 costs +28/+28/+30/+30 B linked Flash across RF1000/RF2000/RF2000v2/X44; static SRAM unchanged.

## G1 CPU decomposition — actual linked foreground, low occupancy only

Re-extracted the two jointSustainedRxCases per board from both canonical artifacts. Both old-OCR variants and both exact images have identical selected measurements. These 18-byte G1 cases append eight primary slots/four E steps to one occupied queue entry; 1600 of 1728 received bytes are comments. The test loses no RX bytes and has zero nominal E retries, not a dense G1 throughput proof.

| Board | prepareQueueMove inclusive foreground body | prepareCheckedMove child | updateLookahead child | residual preparation/geometry/publication | calibration checks outside parent |
|---|---:|---:|---:|---:|---:|
| RF1000 | 22206 | 11300 | 204 | 10702 | 422 |
| RF2000 | 22239 | 11300 | 204 | 10735 | 618 |
| RF2000v2 | 21982 | 11258 | 204 | 10520 | 618 |
| RF2000-X44 | 22206 | 11300 | 204 | 10702 | 422 |

All charges exclude IRQ execution by the observer's foreground-slice intersection. Child calls are strictly nested and mutually disjoint; residual = parent minus both children, not an isolated geometry-function measurement. The two calibration calls occur before the parent. Approximately half of this measured parent cost is checked-move preparation; lookahead is small at occupancy 1 and must NOT be generalized to a full queue. At 20k B/s, the whole 18-byte G1 frame budget is 14400 clocks. Even ignoring all other work, at least 7582–7839 clocks of the measured parent would have to disappear or the path/workload must change. Do not select a global cap or optimization from this one fixture. Next measure the same real ordered dense workload across occupancies 0/1/low/high, preserving admitted geometry, actual publication, exact pulse ledgers and physical braking/refill bound; separate own foreground, IRQ and wall time, use an ACK-credit input and a finite 20k offered-input stress separately.

## E service — distinguish a physical ceiling, sufficient proof, and observed finite trace

The existing e-service-admission and advance-service reports bind the exact linked images; no replacement model is introduced. For stable calibration (I Timer0 ticks, k=ceil(I/254)), a continuously armed, eligible fixed-sign epoch with no recurring alignment and the reviewed per-pending-response upper L has sufficient asymptotic pulse service slope 16e6 / [64(I+2k)+k(C+L)], where C is own compare CPU including entry. Initial direction/reset, two boundary blocks, publication/arming delay and finite backlog/lead need the existing additional latency and arrival terms. Separately, even an ideal same-direction clock cannot exceed 16e6/(64I+1) physical rising edges/s by the proven minimum spacing. These are not selected motion rates.

| Board | I | C | conditional L | sufficient busy slope (steps/s) | physical ceiling (steps/s) | sufficient L target for 5000 nominal + 5% ECMP |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 36 | 265 | 3599 | 2541.3 | 6941.4 | 350 |
| RF2000 | 36 | 283 | 4154 | 2329.3 | 6941.4 | 332 |
| RF2000v2 | 40 | 283 | 4154 | 2245.6 | 6247.6 | 76 |
| X44 | 36 | 262 | 3755 | 2481.0 | 6941.4 | 353 |

The 5000+5% slope is an explicitly hypothetical dense plateau with constant lead, not a universal workload or a chosen limit. The current generic response bound cannot certify it on any board. The actual maximum responses in the eight finite RX cases are 370/588/528/357 clocks respectively; they are samples, not safe L values. Their largest atomic pending counts 22/25/37/22 include lead; outstanding age 57041/65990/106455/57316 cycles is finite trace data, not a general lag bound. All settle. The signed tracking model correctly leaves the wall age of an ineligible mismatched singleton unbounded until later cancellation, release or drain. Compare the signed base residual q=p-lead separately from total physical pending p. The signed16 reserve protects representation, not print quality.

Production prepareCheckedMove limits the nominal E component using axisMaxFeedrate; Extruder::applyCurrentSettings caps it by calibrated interval. ECMP is separately published at execution, and Advance can add signed lead changes. This nominal cap alone is not a service certificate. Without Advance the admission predicate waits for zero nominal debt before another nominal base slot; with Advance it reserves the signed base/lead interval. A sustained requested base+ECMP slope above physical supply must cause accumulated debt, cancellation or pacing, regardless of XYZ packing. Do not change calibration or mechanically cap useful settings on this observation. First use existing signed-epoch service model with actual dense ordered manifests and an independent bound on total unavailable pending wall time, including carry-in and all IRQ/foreground masks; improve worst-case response/owner scheduling only if joint measurements show it is needed. A held singleton and sign reversals require the existing separate premises and drain proof.

The compact analysis is reproduced by applying [compare.py](compare.py) to the exact canonical ZIPs named in the manifest. Full raw reports remain hosted for their retention period; this archive retains the selected metrics, input identities and exact host transcript.
