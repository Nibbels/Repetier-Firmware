# Task0032 joint peripherals — exact push #1831 / #267 / #787

Source: `3ad16afcfa982a5e7374b6d578edbfdf97bfbf0d`, parent
`f4e2f5566666cbe6bb83874c8d60dc592aaea031`.
This constructed retention bundle is **not the original GitHub artifact**.
The finalizer requires all three exact push workflows, the artifact comparison
and a fresh execution of the retained source against the mapped image bytes
to succeed. Original ZIP identities, retained member hashes and source pins
are in `manifest.json`. `releaseProof=false` throughout.

## Verified checkpoint

| Workflow | Run | Run ID |
|---|---:|---:|
| Canonical firmware | 1831 | 47128780477 |
| Native AVR, CMake and canonical/native pair | 267 | 47128779635 |
| Task0032 supplemental checks | 787 | 47128780088 |

All three completed successfully on the exact source SHA. The original job
metadata and canonical log are retained. The canonical artifact retains the
hosted maintained peripheral test output as well as the actual joint traces.
No firmware source changed in this checkpoint.

Compared with qualified canonical #1829 and native #265:

- All **40 final binary/image/recovery members**, including eight ELFs, are
  byte-identical within their respective build families. There are 24 canonical
  and 16 native members. Resource and recovery fields are unchanged.
- All existing IRQ board objects and all A73 non-provenance fields are exactly
  equal. Removing only each board's new `jointPeripheralCases` makes every
  existing linked-advance board object exactly equal, including the 24 RX
  traces, 12 controls and all other motion diagnostics.
- Native pair board results are unchanged and all build-family differences
  remain resolved. Canonical and native images are not claimed byte-identical
  to each other. CMake report differences are limited to source/hash provenance.
- Intermediate native object hashes are explicitly compared and recorded;
  they are not conflated with final image identity. Raw maps/disassembly have
  temporary-path differences. The comparator retains their hashes and its
  narrow normalization rules.

`comparison/comparison-1829-1831.json` contains the complete independent audit.
Its portable script accepts the four original GitHub ZIPs in its documented
order; `artifact-inputs.json` pins all four hashes. GitHub artifacts expire,
so this bundle retains the new evidence and maps unchanged large images to
already durable archives rather than depending on their live download URLs.

## Sixteen new finite joint cases

Every board runs two fixed warm states with two globally uniform ADC-start
event orders. The ordinary state has shared timer phase 0, ADC phase 0 and
TCNT3=0. The wrap exercise has shared timer phase 63, ADC phase 37 and
TCNT3=64512. The two orders are `write-before-edge` and `edge-before-write`.

Each case completes 192 prepared motion slots, 32 CMP rises, 96 real UDR reads,
400 real PWM services, 100 real overflow services, 400 ADC samples and twelve
32-sample publications. Real firmware time ends at 102 ms and fractional
remainder 50 (400 microseconds). It remains a heater/fan-off fixture with
released keys, no completed foreground work and an unrenewed fresh Timer5
progress permission. Posted maintenance flags remain posted.

| Board | Maximum observed PWM flag-to-rearm | Maximum observed TOV0-to-ack | Minimum observed FIFO2 successor slack |
|---|---:|---:|---:|
| RF1000 | 662 | 1495 | 652 |
| RF2000 | 724 | 1251 | 683 |
| RF2000v2 | 702 | 1067 | 798 |
| RF2000-X44 | 1319 | 1144 | 665 |

All timing values are CPU cycles observed only in these finite cases. No
global response bound, jitter allowance or stack reserve is inferred. The
observed per-board stack peak is 121 bytes. All sixteen FIFO2 certificates and
drainage checks pass. Timer0 overflow and B compare have zero coalescence;
Timer0 A still has physical occurrences/coalescences while its comparator
continues independently of service masking. Do not equate every timer event
with an enabled required interrupt. The wrap fixture contains one real Timer3
overflow, and its actual W1C preserves inactive compare flags.

The two ADC orders differ at ten distinct start coincidences over the eight
board/phase combinations. Their affected conversion starts and completions
move by exactly 128 cycles. Removing only the declared ADC order metadata and
internal start/completion timestamps leaves every other reported field equal,
including final CPU/SRAM digest, GPIO, peripheral service and RX/motion fields.
These are **two uniform order choices**, not all possible mixed per-event
choices, exhaustive phase coverage or a validated silicon bus model.

The source contract retains strict same-bit event/clear, retarget-equality and
MMIO-read boundary guards. It executes real PWM OCR writes, real overflow time
arithmetic, timer state, ADC result locking/channel rotation and maintenance
counters. It never replaces a delayed handler with an ideal periodic service
or increments firmware time directly from the hardware clock.

## Portable verification and actual replay

`verify_retained.py` verifies all package hashes, successful CI metadata and
the sixteen finite observations. If given the pinned predecessor retention
ZIP, it also compares every old linked-advance and IRQ board object directly.

`reproduce-joint.py` executes the pinned maintained pure-peripheral test, then
reruns all sixteen actual linked cases. It compares each complete returned
case object with the hosted raw report. It uses Python's standard library,
the captured model/interpreter source and the already retained canonical
selected ZIP; no AVR compiler or network is needed.

Its `--images` input is the canonical #1825 selected ZIP retained at immutable
commit `ff08330b064b40742c76e99fb52977b72a6799d5`, path
`task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip`, SHA256
`220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.
The original container belongs to #1825; the firmware image members are
byte-identical through the independently checked #1827, #1829 and #1831 chain.
The manifest records every current/reference image-member mapping and digest.

The predecessor retention is at immutable commit
`9037a0d84d09d1f50d4818d46643f002e729dbdf`, path
`task0032/2026-12-03/fifo2-checkpoint-1829/retained.zip`, SHA256
`92c14c757084da947d233870b199c847b3687597fdf762729789e06a47520478`.
It supplies the preceding comparison and earlier reference links. The current
bundle does not recreate any original outer ZIP byte layout.

The full retained-source replay result is in
`reproduction/local-joint-reproduction.json`. The maintained test covers
16,414 independent timer-register histories and 128 ADC phases, together
with directed retarget, coalescence, event/clear, lock/channel and MMIO guards.

## Historical research is deliberately versioned separately

`provenance/research-versions.json` distinguishes these evidence layers:

- The raw original strict ADC-guard experiment in `research/historical-local`
  has twelve cases: five complete and seven early rejections. Its exact
  in-progress model bytes were **not captured**. It must not be assigned the
  final source hash or presented as a qualification run of that source.
- `research/strict-reprobe-3ad16afc.json` is a new, exactly pinned reproduction
  with final model source and #1829 image bytes. It reproduces all five complete
  outcomes and all seven first rejections, including the cycle, outer entry and
  prior completed PWM count. It proves equality of that table, not byte identity
  with the unavailable historical implementation. The portable driver retains
  the model hashes and records the image/input identities separately.
- `research/peripheral-review` preserves independent timer-retarget/MMIO/ADC
  oracles, 2,500 real linked OVF arithmetic probes, E retarget observations and
  the paired joint audit. Each report's embedded source/tool hashes remain
  authoritative. The joint audit's equality of full top-level CPU/RAM digest
  sequences was observed on its own earlier tool revision and #1825 images;
  it is separate from the final-source hosted and retained replays.
- `research/default-regression` preserves the 100-case local default-path
  comparison. It records an earlier loaded adapter hash and a source file
  change during execution. The final source's old-field equality is separately
  established by direct #1829/#1831 artifact comparison.
- `research/pure-model-review` retains the independent review script and test
  draft. The qualified maintained test is separately captured under `source`.

## Next-step research, outside this checkpoint's joint proof

`next-step-research` holds isolated continuation experiments. In particular,
the real `readFromSerial` component consumes four explicitly seeded RX-ring
payloads from image .data/BSS while firmware millis remains zero. Empty,
96-byte comment, 96-byte blank and 127-byte comment calls were observed at
765, 12653, 13985 and 16244 cycles respectively, with 120-byte stack peaks and
9-cycle observed masking maxima. Tail movement is exact; TX and command queue
remain empty. This is not a continuing main-loop, boot, IRQ chronology,
sustained receiver or global response result.

Any additional main-entry or thermal component research retains its own
initial-state and scope statement. None converts the current foreground NOP
fixture into actual foreground completion. The main-entry analysis uses #1829
images, static CFG/ABI live-in and stack inspection, plus execution of the
actual 55-instruction constructor. It does not execute a main service loop or
establish boot reachability.

The thermal component experiments use #1825 image bytes and recorded final
model hashes, then execute an isolated real `manageTemperatures` call after
published warm ADC batches. They explicitly add scratch-only Timer5 deadline
write and WDR observations; no IRQ dispatch or main loop runs during that
component, and no WDT hardware qualification follows. All four settings-
inhibited controls complete. A conditionally assumed compiled-settings
snapshot completes on three boards; **RF2000 remains rejected** by the
TCNT3 low-read window guard at [1646079, 1646080]. That is an unsupported model
boundary, not a physical fault demonstration. EEPROM/boot reachability of
the assumed settings is unproved. Both positive and rejected raw outcomes
remain retained separately from the green joint-fixture checkpoint.

Main-loop continuity, RX/TX/parser
and thermal completion, powered heater leases, general UART/E arrival-service
proofs, global P0/stack, release and hardware qualification remain open.
**FLASH FORBIDDEN; no hardware experiment occurred.**
