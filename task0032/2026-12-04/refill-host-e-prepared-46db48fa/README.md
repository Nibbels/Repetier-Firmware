# Task0032: prepared true host-E refill diagnostics on retained S3.129 images

**PREPARED — NOT INTEGRATED — NOT QUALIFIED ON NEW FIRMWARE IMAGES.**
`releaseProof=false`. This is a frozen test-harness increment and its complete
targeted diagnostics, using firmware source/images
`46db48fa8dfacd26385158a315ecdb6a93f34361`. It contains no production change,
flashing authorization or general release proof. A later integrator must review
the overlay, preserve subsequent changes and qualify the exact resulting image
with Canonical, Native/CMake/pair and Supplemental.

## Retained bytes and results

- `candidate/` contains the exact eleven prepared files and their original
  `file-manifest.json`, including hashes of both old and proposed files.
- `runners/` contains the actual targeted replay runner and independent dataset
  auditor. `results/` retains all sixteen new cases, all eight complete old
  planner objects, two pinned strict-model rejections, numerical controls and
  the final dataset audit. No fields were removed or normalized.
- `logs/` contains freshly repeated numerical and peripheral control output
  with runtime identities. `base-source-pins.json` binds all 806 base source
  files; `base-image-identities.json` binds the four images and canonical report.
- `manifest.json` binds every package member. `verify_retained.py` verifies this
  inventory, the complete immutable base package, all observer hashes, exact
  old-object equality and the entire dataset audit.

The new four cases per board execute actual checked ASCII/Binary V2 G1 with
four nominal E steps through the planner and common scheduler, at the original
fixed RX command start 1936000. Each format runs both explicit Timer0 old-match
sensitivity hypotheses. Every case completes 440 primary slots and 650 physical
E rises, signed physical balance 436, zero pending/lead and both actual calibrated
extrusion guards. All sixteen cases pass their existing electrical, ledger,
parser, arrival and completion assertions.

| Board | New cases | Complete old objects identical | Peak stack observed | Maximum elapsed cycles | Maximum pending magnitude |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 4 | 2 | 474 B | 2970895 | 23 |
| RF2000 | 4 | 2 | 476 B | 2976130 | 25 |
| RF2000v2 | 4 | 2 | 476 B | 2980497 | 37 |
| RF2000-X44 | 4 | 2 | 476 B | 2972926 | 22 |

The unchanged strict model still rejects RF2000v2 Binary V2 at cycle 2794476,
OCR0A 143 to 145, with command start 1936000; and ASCII at cycle 2879414,
OCR0A 190 to 192, with command start 1936032. Both exact exception tuples and
the actual format are retained. The strict default is not relaxed. The explicit
`cancel-old-match` and `retain-old-match` hypotheses apply only to the narrowly
specified old-equality plateau. On RF2000v2 Binary V2 their complete results
differ at 302 raw paths, including IRQ/foreground/edge chronology and final
CPU/SRAM hash. Passing both is finite sensitivity coverage, not noninterference
or a silicon event-order proof. The other seven board/format pairs encounter no
such retarget and differ only in their three hypothesis labels.

Numerical/source controls cover 160 complete manifests, 20,480 full windows,
20,480 terminal-prefix windows and three invalid-transfer counterexamples.
Peripheral controls cover 16,414 timer cases, 32,768 explicit old-equality
outcomes, 128 ADC phases, 4,096 counter/latch cases and the existing guards.

## Immutable dependency and reproduction

The exact base source, Git objects, original four-board images, full canonical
report and assertion dependencies already reside in
[archive commit 9436d1a14f8945ed1bfce6667856c09220a84606](https://github.com/Nibbels/Repetier-Firmware/tree/9436d1a14f8945ed1bfce6667856c09220a84606/task0032/2026-12-04/tool-motion-s3-129).
This package deliberately reuses those immutable bytes. It does not depend on
expiring Actions download URLs. `dependency.json` and `dependency-parts.json`
give the exact commit, path, part hashes and assembled ZIP identity:

- `tool-motion-s3-129.zip`: 44,686,199 bytes.
- SHA256: `b04caecb2c12472fedaebd0cd18eab78ed3ad7d4f1f029f146ef4366adcc3df7`.
- Exact successful source runs: Canonical #1846, Native #282, Supplemental #802.
  These qualify the base firmware only, not this prepared overlay.

Retrieve both archive directories from their immutable commits. In each, run
its `reassemble.py` to validate and combine the binary parts. Extract this
increment ZIP to a new directory. Using Python 3 (the validated runtime is recorded in `logs/control-environment.json`), Git and GNU readelf,
run from the extracted increment:

```sh
python3 -B verify_retained.py --base-zip /path/to/tool-motion-s3-129.zip --base /path/to/base-extraction
python3 -B reproduce.py --base-zip /path/to/tool-motion-s3-129.zip --base /path/to/base-extraction --out /path/to/new-results
```

The verifier extracts the pinned base ZIP if the specified directory does not
exist. The reproducer restores only local Git metadata from captured objects
and runs all new/old/rejection/control cases by default. It checks full raw
output bytes against this package. Use `--only controls`, `--only rejections`,
`--only old`, `--only new` or `--boards RF2000v2` for a targeted rerun. Use
`--only prepare` to verify inputs and reconstruct metadata without running
cases. Output must be outside both immutable extracted packages. No AVR
compiler, printer, network or current working tree is required.

## Limits and next integration gate

The delayed-refill nominal upper bound is conditional on a complete ordered
manifest, immutable geometry/rate ceilings, complete segment execution and the
qualified compare/anchor premises. Whole-epoch terminal prefixes are allowed;
skipping/truncating individual segments and continuing is not. Service, work
class, lead, parser completion and mechanical lag bounds do not automatically
transfer. The prepared source is a frozen reviewed diagnostic snapshot; later
comment/service qualifications belong to the subsequent integration candidate.

No arbitrary phase or hardware ordering, sustained/full/wrapped admission,
full old-tail rewrite, active ECMP/DigitFlow drift, saturation/recovery, positive
heater load, global stack bound or general foreground completion lower bound
is established. General Task0032 C–H obligations remain open. The observed
stack/timing values are finite measurements on the named predecessor images.
