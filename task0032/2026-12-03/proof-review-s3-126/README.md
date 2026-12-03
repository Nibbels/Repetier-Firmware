# Task0032 — independent arrival, service and counterexample review

This is the completed parallel review of common qualified source
`7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, tree
`63418c2d9c588787136836ba95deae896c4419d0`: canonical #1836, native/CMake/pair
#272 attempt2 and supplemental #792. Root alone integrated and archived the
results. The reviewers changed no production files or branches.

The exact review ZIP `proof-review-s3-126.zip` contains **71 members**,
2,516,121 bytes, SHA256
`b7d9f387b988c07bf8c9a86df2d8c82c4596cef39bf65f23b8f2b48137c17b15`.
`bundle-manifest.json` binds every retained non-manifest member by size and
SHA256. The individual readable reports below are also present unchanged
inside that ZIP.

## Reviewable results

- [Common interface](proof-interface.md): half-open integer-cycle windows,
  carry-in, independently supplied arrivals/service, eligibility, signed
  balances, surviving-request age and mechanical error.
- [A: independent E/ECMP arrivals and capacity](arrival-a.md): a
  service-independent signed-excursion bound for Q=P−L, dynamic/constant
  ratio distinction, explicit split-store carry, Advance/DigitFlow,
  directions, E-free transitions and mechanical/age prerequisites.
- [B: joint service and real-time obligations](service-b.md): compose the
  qualified wrap-correlated Timer3/foreground bound into existing E
  response and pulse-service functions; keep original P0 and unknown
  foreground demand unchanged. Separate FIFO, software ring, TX, safety,
  saturation and fault obligations.
- [Independent A/B crosscheck](a-crosscheck.md): last-crossing algebra and
  the initial-extra ordering requirement, with preserved counterexamples.
- [C: adversarial review](counter-c.md): runtime-versus-persisted tool
  domains, additional timer phases, TX/MMIO ambiguity and mandatory
  Timer1→foreground mask composition; missing domain/completion tables.
- [Root transfer to separately qualified S3.126](root-transfer-7c-to-542.json):
  44 bound source files unchanged, eight relevant report families compared,
  40 image/recovery files independently read. Twelve listing/map digest
  metadata changes are retained separately; calculation results and P0
  fields are exact. Private C phase/control traces keep their original
  model/seed attribution and are not silently relabeled.

### A — conditional capacity, independent of service

For supplied coherent Q0, 0≤L≤Lmax and maximum positive/negative contiguous
input excursions D+/D−:

```
min(Q0,-Lmax)-Dminus <= Q <= max(Q0,0)+Dplus
```

Lead publication leaves Q unchanged and physical delivery moves it toward
−L. No service rate is used. Dynamic Q23 ratios require weighted excursions;
constant ratio permits a stronger separate formula. An omitted open ECMP
extra at a fresh window start must be included and completed under the
still-closed interrupt mask before service. Capacity checks are distinct
from time bounds and accepted mechanical deviations.

The executable controls cover296626 small complete ratio/sign/residue
cases,12000 full-Q23 service/lead traces,269990 signed window checks and4000
mid-pair cuts. Both original-CI and permanent retained-source reproduction
produce exactly the same mathematical outputs. Negative controls include
reversals invalidating an unconditional absolute +5% work claim, changing
ratio invalidating constant-ratio bounds, residue resets and held reverse
Advance singletons.

### B — a smaller conditional E response term

| Board | Previous pending→selection | Refined | Gain | Conservative pulses/10ms example |
| --- | ---: | ---: | ---: | --- |
| RF1000 | 5243 | 5097 | 146 | 16→17 |
| RF2000 | 5804 | 5581 | 223 | 15→16 |
| RF2000v2 | 5804 | 5581 | 223 | 15→15 |
| RF2000-X44 | 5380 | 5208 | 172 | 16→17 |

Response values are16MHz CPU cycles from visible, continuously enabled E
pending to selection. Pulse examples explicitly use stable intervals36/40,
fixed-sign eligibility, two alignment charges, two edge blocks and the
existing64-cycle reserve. They are not universal runtime calibration caps
or selected rates. The narrower Timer3 premise remains explicit.

Both reproduction paths preserve56 complete existing CI subobjects,
validate24 neighboring integer thresholds and reject three invalid proof
inputs. General foreground completion, actual planner arrivals, UART
deadlines and arbitrary request age remain open.

### C — preserve negative evidence and existing defenses

A valid persisted tool tuple S2/a10000/feed1/jerk1 derives live jerk141.
A normal feed menu increment publishes141 before checked persistence
rejects it. The actual source replay on all four boards performs zero
EEPROM writes, blocks motion and revokes outputs. This exposes domain and
publication-order obligations; it is no claim of unprotected continued
motion. One additional timer phase increases observed stack/response peaks.
A specific TX completion coincides with the actual RX status read and is
rejected by the strict model. A linked witness proves current Timer1's
suffix and resumed foreground CLI can contribute consecutively, preserving
B's additive bound.

## Permanent reproduction inputs

The review does not depend on the seven-day lifetime of original GitHub
artifacts. Obtain the [S3.125 package](https://github.com/Nibbels/Repetier-Firmware/blob/10ba11b04485bff6089f9d6142f5b575414e5687/task0032/2026-12-03/linked-tx-s3-125/README.md)
and the [immutable canonical1825 selected image ZIP](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip).
Their expected SHA256 values are respectively
`19aef3e5d864e02ea0aa91eb06c33082e52f27d017d213278e152660a657f893`
and `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.

Extract this review ZIP and the S3.125 package into separate directories.
Use the exact portable invocations in `arrival-a/report.md`,
`service-b/report.md` and `counter-c/README.md`. Their validators bind
retained source/report hashes and actual images to qualified7c/1836;
using the byte-identical1825 image container does not change attribution.

C's portable repeat preserves all eight original reports, reproduces five
complete linked trace files byte-for-byte, and reproduces seven generated
C++ source/include files byte-for-byte. Three metadata-bearing reports
match after only named path, host-walltime and archive-container changes.
Firmware-cycle values and event order are not normalized. The manifest
retains original drivers plus an AST core/seed identity check.

S3.126 source542 is independently qualified and fully retained at
[archive51b1f608](https://github.com/Nibbels/Repetier-Firmware/blob/51b1f6083e3861b4e36f6597b1268b11a3eb5295/task0032/2026-12-03/linked-commands-s3-126/README.md).
The root transfer file distinguishes unchanged derivation sources/images
from changed foreground observers. The new G1 candidate and its separate
audit are not members of this common-reference review bundle.

**`releaseProof=false`.** This closes the stated conditional proof steps,
not all Task0032 C–H gates. Mechanical tolerance, actual general
planner/refill input envelopes, global foreground/transport/safety
response, calibrated domain tables, final rates/groups and final-image
stack/resource/P0 qualification remain explicit obligations. Downstream
tasks remain waiting; no hardware experiment or flashing is authorized.
