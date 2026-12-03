# Task0032 / Task0039 — linked DMS checkpoint S3.124

## Archive transport and exact reconstruction

The qualified ZIP is stored as four ordered binary parts because the repository connector limits individual request bodies to 16 MiB. The [part manifest](package-parts.json) pins every part by byte count, SHA-256 and Git blob identity. The adjacent [reassembly script](reassemble.py) checks all parts and reconstructs the original `linked-dms-s3-124.zip`; it also rejects an existing different output. The package content and its original internal manifest are unchanged.

The reconstructed ZIP is exactly **32,290,061 bytes**, SHA-256 **e1aedf9ae0a84d8ab64061a37024eca6626a96882f546b81a688f8c9c7b7fe38**. Reconstruction and the complete retained verifier were checked again at takeover on 2026-12-03. No firmware or evidence assertion was changed by this transport packaging.

## Status and exact source

This handover belongs to integration source
[932c8e20076d0e23095c01db708e154d7a0383e1](https://github.com/Nibbels/Repetier-Firmware/commit/932c8e20076d0e23095c01db708e154d7a0383e1),
tree a2a0287fa2c59f9e184db6954ff7748eaec985c5, parent
224399a8efcd2eaf10c33fa5f481d35e057ec535 on ai-firmware-review.
The earlier local preparation commit is not the hosted CI identity.
The qualified comparison baseline is the component ancestor
fe7f67404f78cfec890e10c6156ca2c4e0f094cd. The direct parent introduced the
linked cases but did not complete its qualification; its failure is preserved
below. The final source changes only CI budgets/documentation from that
implementation parent. All 146 Python files and the complete production
firmware subtree are byte-identical, independently checked from both Git
commits and recorded in provenance/budget-repair/implementation-equivalence.json.

**Qualified diagnostic checkpoint: all three exact push workflows succeeded,
the original-artifact comparison passed, and all twenty complete DMS case
objects were reproduced from the retained source without field removal or
normalization. The retained-source execution completed in 190.620 seconds;
all 146 Python source pins remained unchanged during execution.**

| Exact push workflow | Run | Result |
| --- | --- | --- |
| Canonical host tests and four AVR images | [#1835](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189605376) | success |
| Native, CMake and canonical/native pair | [#271](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189605383) | success |
| Active supplemental checks | [#791](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189604949) | success |

| Original uploaded artifact | ID | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| Canonical #1835 | 15768163880 | 46022244 | 936d5d3e179cab129cad8bff6f11768b77b93fe8a287b579009d7b3680f1e282 |
| Native #271 | 15770358061 | 26808742 | 4ed5aeb404b04234b956245f78012a1519c481d872b1002320ac76c32d5e44bb |

This is a finite diagnostic checkpoint. **Task0032 remains IN PROGRESS; all
C–H completion conditions remain open, releaseProof=false, FLASH FORBIDDEN.**
No production firmware source or selected AVR interpreter was changed. The
new work extends the existing evidence engine and observes actual firmware
instructions; it does not add a second implementation of DMS behavior.

## What the linked continuation now executes

The qualified main/RX/thermal continuation remains intact. A hardware-only
TWI/ADS owner now advances on the same instruction clock as main, Timer1,
E, PWM/thermal ADC, overflow and RX. Main retains its actual PC and stack;
interrupts return to their actual caller. TWI bytes progress only when actual
firmware writes clear TWINT. Hardware does not call services, publish a
sample, edit firmware state or advance software milliseconds.

The first status service receives the real firmware time argument 120 ms.
Five new cases on each of RF1000, RF2000, RF2000v2 and RF2000-X44 continue
through the later actual pressure-feature visit. They retain the existing
warm startup contract and finish before 200 ms. The original 32 foreground
cases retain their earlier 120-ms fence.

| New case per board | Fixed external input | Required firmware outcome |
| --- | --- | --- |
| nominal | Carry-in conversion completes at 130 ms | Busy status, later idle status, separate full result, one sample publication, next completed trigger and actual consumer |
| old-data-idle-status | Conversion completes strictly between the first frame's LOW completion and CONFIG launch | Old data in an idle status frame is discarded; only the subsequent full result is published |
| start-stuck | First START never completes | Actual polled timeout, TWCR 0/4 cleanup, Error/Fault, scheduled retry, empty history |
| address-nack | First read address returns status 0x48 | Actual error STOP completes, Error/Fault follows, no timeout reset and no publication |
| stop-stuck | First STOP never completes | All three received bytes remain unpublished; actual STOP timeout performs TWCR 0/4 cleanup |

The race is deliberately discriminating: the status frame contains
[0x7f,0xff,0x1c] with byte conversion IDs [0,0,1], while the separate result
contains [0xfb,0x2e,0x1c] with IDs [1,1,1]. Both data bytes differ. Its
timestamp is derived from the completed nominal trace's strict open gap,
then frozen before a fresh complete replay. The new replay independently
checks that same gap. This is a declared adversarial input; no undocumented
sensor frame latch or general timing guarantee is assumed.

Passive observers witness actual calls, completed stores and their full
caller/SP restoration. The actual Ready store must occur with interrupts
masked, after complete ReadResult, completed STOP and released transfer
ownership. Sequence, history index and size become one, and all 12 sample
bytes are checked. The sample timestamp is the enclosing service's captured
argument even when IRQ execution advances the clock during that call.

The real later feature path obtains the sample through latest, executes
updateDigitCompensation(-1234) and stores pressure-window sum/count
-1234/1. Disabled compensation remains neutral. The next trigger starts a
distinct sensor conversion only when the actual trigger byte is accepted on
the wire. Fault cases consume Fault and preserve empty history/window even
after the sensor independently completes. Scheduling a later retry is
observed; executing that retry is outside this case set.

Each case uses three prepared 144-slot dense X/E segments, Advance gain 1310,
nominal maximum 5000 and no active ECMP/Z compensation. It completes 432
primary slots and 640 physical E rises with the required signed balance and
zero final pending debt. It also consumes all 96 offered comment bytes,
finishes one regular zero-demand thermal pass with actual OCR5A commit/WDR,
and executes 626–629 PWM/ADC samples plus 156–157 overflow services. These
finite observed counts are not sustainable rates or mechanical tolerances.

The 250-kbaud comment burst begins at 121 ms. Within the first actual
START-to-hardware-STOP/cancellation interval, 88 RX reads occur on RF1000 and
96 on each other board; all 96 are consumed by case end. Physical X/E edges
and actual queue ownership are checked around bus work and the later short
consumer call. Hardware completion and later firmware observation are
reported separately. A short function is not required to contain an entire
STEP pulse to establish that it runs while motion is active.

## Preservation and qualification evidence

The final original-artifact comparison is in
comparison/comparison-1833-final.json; its exact workflow and uploaded
artifact metadata is in provenance/ci.json. The comparator pins the actual
source SHA, push event, successful required jobs/steps, artifact run/source,
ZIP size/digest and native pair identity. Internally recorded build ZIP
digests are distinguished from the final uploaded ZIP digests.

All 40 final firmware/recovery files are compared byte for byte within their
canonical/native build family. The 32 old foreground cases, 16 old joint
peripheral cases and every other older Advance board field must remain
exactly equal after removing **only** the added jointDmsCases field. There
is no old-case value or timing normalization. Existing scope strings, IRQ,
transport, A73/P0 checks, native pair/negative controls, inventories,
overflow readiness and all four CMake results are also checked. Only the
established temporary path patterns in map/disassembly and native audit
text are normalized; identities and digests are validated separately.

| Board | Flash bytes | Static SRAM bytes |
| --- | ---: | ---: |
| RF1000 | 244030 | 5775 |
| RF2000 | 250408 | 5739 |
| RF2000v2 | 250412 | 5857 |
| RF2000-X44 | 246348 | 5754 |

These are the unchanged linked resource figures, not new capacity claims.
The existing canonical workflow budget is 45 minutes and the native job
budget is 60 minutes. Its exact-artifact polling loop allows 300 ten-second
sleep intervals: a nominal 50-minute wait, with API execution time in
addition. That is not a hard 50-minute wall-time boundary. These budgets
accommodate the retained checks and added cases; they do not bypass a
firmware gate or create another workflow.

The completed canonical job took 33m18s, including 26m57s in its linked
step. The qualified #1833 baseline took 20m38s and 15m54s respectively.
The final native job took 33m43s; its combined artifact-wait/pair/inventory
step took 30m56s. These are measured hosted job/step durations, not isolated
CPU timings or firmware deadlines. Both current original job logs and the
raw timing comparison are retained in provenance/ci-timing-comparison.json
and adjacent files; the old canonical log is in the component retention.

The package preserves three independent review groups:

- research/dms-contract-review traces actual source ownership, captured
  service timestamps, separate frames, publication and pressure consumption.
- research/twi-review independently checks peripheral semantics, directed
  actual-source progress controls and all raw DMS reports. Its trace auditor
  imports neither the hardware model nor the linked replay/observer.
- research/fixture-review inspects linked layouts, actual nested-call ABI,
  workload fit, observer hook ordering and the final source delta. Four hook
  controls pass; all four image layouts pass and 12 invalid layout controls
  reject. The original strict X44 counterexample is re-executed unchanged.

The same independent fixture reviewer checked the retention bootstrap and
verifier. Two verifier defects were corrected before finalization: the full
case-hash/audit schema is now compared correctly, and the 40 image mappings
must be complete, unique and identical to the comparison. Seven targeted
controls cover these checks and rejection of an unfinished staging package.
The builder creates a fresh package, so stale staging files cannot silently
become part of the final manifest. The review and raw controls are retained
as research/fixture-review/retention-review.md and its adjacent reports.
After the budget-only source change, a second review passes sixteen targeted
controls covering the original predicates, distinct implementation/baseline
identities, all 146 actual Git file pins, the unchanged production subtree,
the independent source report and rejection of stale or inconsistent pins.
Its separate record is research/fixture-review/budget-retention-review.md;
the earlier seven-control result is retained as historical evidence.

The X44 strict case still rejects actual LDS r20,0x0094 at PC 0x26ef0,
cycle 1613824, for the closed TCNT read interval [1613824,1613825]. The exact
old rejection fields, original audit driver and new raw stderr/result are
retained. The sensitivity hypotheses do not resolve actual silicon order.

## Contents, provenance and reproduction

The reconstructed linked-dms-s3-124.zip is a retention package, **not an original
GitHub Actions artifact**. Its manifest.json hashes every other member and
records original uploaded ZIP identities, selected original members and all
40 unchanged-image mappings. Full canonical Task0032/host/A73 reports,
native pair/inventory/CMake reports and per-board resource verification are
retained without altering their original bytes. original-members.json
maps each retained report back to its original artifact member.
The independent final review's own README, original-member ledger and
manifest are preserved under comparison/original-review/. Their paths
describe that original review directory; the package's original-members.json
provides the retained artifact-member mapping used by the portable verifier.

The source directory holds 146 captured Python files, including the replay,
selected interpreter and their dependencies, plus the current rules,
handover/contract, changed workflows and
relevant production DMS/pressure source. The Python pins were independently
checked against the actual pushed Git object. provenance/source-commit.txt
preserves that exact Git commit object. Earlier local preparation is
clearly separated under research/dms-replay; historical attempts are not
relabelled as CI output.

replay_retained.py accepts the extracted package, the immutable canonical
image archive and a separate output location. It verifies source/report and
image hashes, uses the captured existing AVR interpreter and runs all five
cases on each image. It compares each complete resulting case object to the
actual #1835 object, with no case-field removal or normalization. The
recorded final execution is reproduction/complete-case-reproduction.json.
Optional older foreground and peripheral case selections use the same
engine; they are not claimed as newly executed merely because those options
exist.

verify_retained.py accepts the package ZIP or extracted directory. It
checks every retained byte, exact commit object, source pins, recorded CI
provenance, independent raw DMS audit and complete-case reproduction hashes.
With the retained component predecessor and both immutable image archives,
it also checks the old complete board objects and all 40 image identities.
This verifier itself does not execute the CPU. build_retention.py requires
the successful exact-source comparison before staging and a successful
retained-source 20-case execution before finalization.

The large unchanged image files remain in their already retained immutable
archives rather than being duplicated. Their exact member hashes are
checked against the current original #1835/#271 outputs:

| Input | Immutable retained location | SHA-256 of selected ZIP |
| --- | --- | --- |
| Canonical images | [#1825 selected ZIP](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip) | 220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0 |
| Native images | [#261 selected ZIP](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/native-261/selected.zip) | e6977ffb0e3604945596b7d84c930a965038f216ba020eb0ab1040762d86563a |
| Qualified component ancestor | [#1833 retention](https://github.com/Nibbels/Repetier-Firmware/blob/74aa6336a47a2335021082b59702ca059be17008/task0032/2026-12-03/dms-component-1833/component-review-1833.zip) | 627da5f9be81a4e7af3514e3bf5724112223bbeeb25eefbb1cfa56f2abd0e3af |

The [previous foreground handover](https://github.com/Nibbels/Repetier-Firmware/blob/39fe575a1f97802bc30f04962a1858850d2e82ac/task0032/2026-12-03/linked-foreground-1832/README.md)
preserves its original 32-case reproduction and older raw evidence. The
source Task0032 documents describe this increment before its push and
therefore say that its own CI is required; the final inspected result is
recorded here. This does not turn earlier local diagnostics into CI proof.

Preliminary failed assertions are retained with their frozen sources:
an overly strong requirement for a STEP edge inside every short interval,
and a 120-ms RX burst that had already drained before bus work. The accepted
121-ms input establishes the requested actual overlap. The hardware overlap
report was subsequently narrowed to STOP/cancellation rather than delayed
firmware completion. These changes and their raw observations remain
reviewable; none are silently normalized out of a CI comparison.

## Initial cancelled push and narrow CI repair

The initial implementation push 224399a8efcd2eaf10c33fa5f481d35e057ec535
did not qualify. [Canonical #1834](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47180991358)
ended cancelled after exactly 35 minutes against its 30-minute job budget,
with no uploaded artifact. The completed-job log remained unavailable with
BlobNotFound. The elapsed time is consistent with budget exhaustion plus
GitHub's five-minute cancellation period, but that cause is an inference,
not a recovered log assertion. The final linked step contains twelve
sequential Python programs; without the log, the program or case active at
cancellation is unknown. No particular DMS case is blamed or marked passed.

[Native #270](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47180991429)
finished its builds/CMake checks but its actual log explicitly reports a
timeout waiting for the exact canonical artifact. Its uploaded partial
artifact is identified by size/digest; thirteen available original members
and all sixteen unchanged native image identities are retained. Missing
pair/inventory/overflow reports are explicitly listed and never synthesized.
[Supplemental #790](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47180991232)
succeeded. The immutable raw run/job/artifact metadata, available native log,
missing-log response and partial-artifact analysis are under failed-initial-push/.
The original source commit and changed-file bytes are separately retained
under provenance/initial-linked-push/.

The repair only increases workflow budgets and updates the task record. It
does not remove cases, change their timing assumptions, weaken assertions,
alter firmware or introduce a second workflow. The independent source-path
triage in research/fixture-review/ci-runtime-triage.md checked that the local
driver's profiling flags do not change DMS execution, prior cases do not
leave relevant mutable state, and the full entry point runs exactly twenty
DMS trials. That read-only analysis does not substitute for successful CI.

GitHub documents [job timeouts](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idtimeout-minutes)
and the [cancellation sequence](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-cancellation).
Those platform rules support the stated inference, not an invented missing log.

## Limits and concrete continuation

The hardware contract is one polled master, slave 0x49, fixed TWBR72 and
prescaler1, three-byte reads, one-byte trigger writes and no TWIE. Byte
duration, START/STOP delay, sensor completion and CPU/MMIO ordering remain
explicit diagnostic inputs. Unknown modes, byte-overlap conversions and
unresolved event ties reject. The warm carry-in conversion is prehistory;
the next accepted trigger has separate actual in-trace provenance.

The new cohort uses one explicit ADC-start order and the early TCNT endpoint
hypothesis. Old full sensitivity pairs and the strict X44 rejection remain
unchanged. Selected cases observe timeout at a supplied service age of
3 or 4 ms. Delayed already-signalled TWINT progress after at least 3 ms is
witnessed on RF1000 and RF2000, not on all four boards. None of these facts
establishes a universal wall-time response bound. Fault retries scheduled
at 224–229 ms are beyond this less-than-200-ms cohort.

Next, as the same sole combined Task0032/0039 worker, refresh live AGENTS,
TASKS, the task checkpoint, manager handover and this retained result. Keep
the completed main/RX/thermal/DMS engine. The read-only next-step design is
research/twi-review/NEXT_TX_UDRE.md: extend the same USART register owner
with an actual TX holding buffer/shifter, hardware progress and real UDRE
vector execution. A coherent declared warm ring drain is a separate first
increment; later foreground publication must use a supported real producer.
Ring retirement, wire completion and host receipt are distinct observations.

After TX/UDRE qualification, add actual command/ACK admission and the still
open independent arrival/service/E/ECMP lag evidence. Active compensation,
full pressure-protection windows, arbitrary electrical/sensor timing,
cold startup, general UI, later recovery, host retransmission and global
response/safety closure remain open. This checkpoint does not close those
obligations. Downstream tasks retain their prerequisites.

**Task0032 IN PROGRESS. All C–H completion conditions open.
releaseProof=false. FLASH FORBIDDEN.**

## Final package integrity and direct review files

[reconstructed linked-dms-s3-124.zip](package-parts.json) contains the complete retained
package described above: **32,290,061 bytes**, SHA-256
`e1aedf9ae0a84d8ab64061a37024eca6626a96882f546b81a688f8c9c7b7fe38`.

The final [verification.json](verification.json) records PASS for **1,398
hashed members**, all three successful CI families, all twenty independently
audited and reproduced full DMS cases, the complete old board-object
comparison and actual byte checks of all forty reference image files. This
offline verification was executed on the finalized ZIP with the immutable
component predecessor and both reference image archives.

The [reproduction.json](reproduction.json) is the identical executed 190.620-s
result contained inside the ZIP. The [original-artifact comparison](comparison-1833-final.json)
is also provided separately for direct review, without changing its bytes.
The [concrete TX/UDRE follow-up](NEXT_TX_UDRE.md) is a byte-identical copy of
the read-only note inside the package; it was prepared on implementation
224399a8, whose Python and production bytes are identical to qualified
932c8e20. These review copies do not change the package's recorded identities.
