# Beta scan retirement and evidence map

Owner direction, 2026-12-03: select one beta implementation and remove
superseded scan paths. The qualified rollback is
[bc7f925f](https://github.com/Nibbels/Repetier-Firmware/tree/bc7f925f306b07f089607f56139d8043d3101ff7).
The complete completed-research source, rejected variants and instructions are
preserved at
[f2c70a17](https://github.com/Nibbels/Repetier-Firmware/tree/f2c70a173cc5186cf20e2c9fce387f1e788d15aa).
The selected point replacement is commit
[d2b7a81f](https://github.com/Nibbels/Repetier-Firmware/commit/d2b7a81f71cf44fb712005d7d3a83fa607d8b403).

## What is removed and why

The shipping fine reapproach/release phases are removed, together with the
unused slow-approach and old idle-pressure-delta settings. Keeping two
executors would duplicate force, freshness, retry and publication obligations.
The beta has one guarded approach, one monotone observed withdrawal and a
single continuous plateau/line estimator after full physical clearance.

39 completed research workflow/generator/fixture files (396076 source
bytes) are removed from the current tree. This is source maintenance reduction,
not a claim of linked Flash savings. The [machine-readable inventory](evidence/beta-retired-paths.json)
pins every original Git blob and its retained source revision.

The retired branch-private workflow reran old coarse/fine source-mutating
variants. It cannot validly qualify the new state machine. Global canonical,
native/CMake/pair and active Task0032 supplemental workflows remain untouched.
The selected tests are ordinary auto-discovered host tests; their actual logs
are carried in the existing canonical artifacts.

| Retired family | Reason and retained obligation |
| --- | --- |
| Coarse/fine interval, early-window, approach-witness and bidirectional variants | One selected monotone unloading path; finite motion, actual clearance, freshness and overload checks remain active. |
| Retry, bounded-recovery, fine-floor and predicted-grid experiments | Their exact historical results remain; current caller tests preserve recovery, deferred cells, storage, hidden-surface and clearance behavior. |
| Dynamic/scaled caller source mutators | Their assumptions and unique results stay archived; the active beta dynamics runner compiles the selected source without recreating old production alternatives. |
| Contact-witness observe/veto modes | Conditional prior contact did not prove final height; the retained late-release and free-space imitation counterexamples must still be evaluated. |
| Community and N1/N2/N3 comparison generators | Completed pinned comparisons remain in the actual result archives. Beta decisions use two fresh values plus independent raw extrema; there is no runtime averaging selector. |
| Passive hinge/mesh observation generators | Completed identical-tuple evidence remains. Active point acquisition now differs, including an explicit minimum compression target, so passive numbers cannot be relabeled as beta outcomes. |

## Coverage and evidence that stay

- `tests/pressure-analysis.py`: drift/capture/epoch contracts and float
  firmware estimator compared against an independent double implementation.
- `tests/scan-hinge-fit.py` and `tools/scan-hinge-fit.py`: independently
  checked host mathematics, including QR/dense references and countermodels.
  Model B here is a test/reference tool, not a shipping firmware option.
  The test's detailed output is optional so canonical discovery can run it.
- `tests/scan-beta-probe.py`: raw guards, headroom, contact polarity,
  loaded support, capture bounds, plateau agreement and clearance.
- `tests/heat-bed-scan.py`, `tests/z-offset-scan.py`: complete callers,
  drift waiting, cancel/fault/EEPROM/publication behavior, actual ADC reuse.
  Normal HBS invocation also runs the eleven traverse/partial-clearance cases.
- `tests/scan-dynamic-plant.h/.cpp`: independent mechanical/aperture model.
  The beta dynamics regression retains absolute geometric truth, known
  noise/wave/late-release cases and frozen-reference comparisons.
- `tests/scan-probe-cadence.py`: bounded conversion start/age contracts.
- `tests/scan-motion-policy.py`: exact rational per-axis acceleration bounds.
- Existing raw CSV/JSONL/GZIP/ZIP results and CI audits under `research/`
  remain byte-for-byte; no unique positive or negative evidence is deleted.

Historical reports under `docs/z-offset/` describe their pinned sources.
The current implementation is owned by [the beta checkpoint](beta-scan-implementation.md)
and [scans and persistence](scans-and-persistence.md). Reproduction of a retired
experiment means checking out its pinned source, not adapting source-string
substitutions until a new algorithm appears to reproduce the old result.
