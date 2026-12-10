# Positive executed extrusion demand — Task0043 (2026-12-10)

## Question and acceptance

The current scalar P comparison does not require the prime-rate interpolation or a per-step rate estimator in the printing ISR. Does the earlier geometric first-layer path classification alone imply positive executed E demand in each ADC aperture or each 500ms block? Reuse actual E phase/admission and ADC event code and the existing scalar FreshBlock. Compare geometry-only, positive E demand over the block, and positive E demand in every constituent conversion. No selection of a shipping gate or rate limit.

Use exact StepExecutor E admission fragment (after its earlier capacity check, before XYZ), StepErrors::start/advanceQueued and direct advance/account, actual ExtrusionCompensation, actual axis accessors and PrintJob guard, real StrainGauge event-return comparison and existing MCP342x model. The candidate sticky bit is set at the successful **first** base addSteps(dir) only for queued positive E; ECMP additions do not need another mark. An independent sink records all actual addSteps calls, plus a separate integer nominal/ECMP count oracle on the supplied path. Every real Started dispatch clears the candidate bit; each old Published result is consumed before simultaneous Started. This is a conservative comparison on coherent modeled service boundaries, not a sensor-weighting or TWI acknowledgement proof.

## Local result

Source pins match the original Main #2727 compiler sketch after removal of build-generated #line and exact prepared parent 18a14688: StepExecutor.cpp d2dd1c6cae975f7d9a34a52d1660d198d8929f1d; StepExecutor.h df24310352dec5d850a6b1b61b4be51a906ab03c; Motion.h 8cac6244bb9ada3acff6512ac4084af66b569ba7; ExtrusionCompensation.h ab03a4ae41cd60c7d7bf64b823209356bd22c484; StrainGauge.cpp 2607e4c38828060aec57c68b7e68cb6f22248529; StrainGauge.h 6c080aac50d334c1068069ff895e1670ef5201f6; PrintJob.h 1087e68736d8c3c72d1149fe97dde2740880c397; TwiTransfer.h 3cfd86c4f1acc14d1bec029834b208d0294b6c83. Exact device fixture dc0cba74a6c0c21e1ebdacee3468d84233dd6bda; local ADC event helper contains its relevant functions, local FreshBlock helper contains only its verbatim body/delimiter. New runner blob 3f0031905bd93ea2253440991769d2610d7b7127, CPP c22b5d8e3eb91afcae62bf688f41f956af0f6314. C++11/O2/Wall/Wextra/Werror/UBSan/no-recover PASS, stdout SHA256 `d4c3cbf144d3f94806a5af58358a17d847119c5da9c919e2b2791ea8c16d1385`.

48 actual E admission controls: queued/direct, positive/reverse, zero/full ECMP, ordinary/blocked E/blockAll/lease fault/actual terminal/queued overtravel. Only successful positive queued base additions set the bit. A suppressed nominal E pulse still accounts the existing Bresenham phase but does not publish an E addition.

2000 actual-fragment/driver cases: four E densities x125 phases x two clock origins x zero/5% ECMP. Four consecutive supplied segments of 1024 primary slots at 1ms/slot, all geometric context supplied eligible; simulated gauge Free conversion 129ms publication-to-start cadence, supplied 3000 digits/P1500. No closed-loop correction or physical pulse scheduling. Each density has 15380 publications and 3500 baseline blocks across 500 cases.

| E steps / 1024 primary slots | ADC apertures with zero E demand | Baseline blocks | At least one E addition in block | Positive E in every aperture |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 13880 | 3500 | 1500 | 0 |
| 4 | 7880 | 3500 | 3500 | 0 |
| 8 | 0 | 3500 | 3500 | 3500 |
| 64 | 0 | 3500 | 3500 | 3500 |

Four separately compiled local negative variants rejected by assertions: include direct positive E, include queued reverse E, omit reset at Started, omit reset of block demand evidence. All original maintained replays unchanged. Hosted new test pending.

## Disposition and limitations

Positive path/tag is not positive executed demand over every conversion, or even over every weighted block. Conversely a strict per-conversion positive-demand condition can entirely lose learning at sparse but genuine positive queued extrusion. Compare the whole-block witness first on actual captured tagged motion, including short legal joins and varied E densities; measure Advance physical signed pulses/debt separately. Do not select one E step per block as an adequate physical/material/force witness: a step admission is not pin delivery, and neither proves extrusion from the nozzle. This supplied path has no actual XY slot execution, physical E writer, capacity retry, thermal/geometry interruptions, ADC-service-internal interleaving or Z correction settlement; those independent qualified tests remain required. A real production witness must cover coherent service-to-dispatch boundaries, invalidation and actual motion ownership, with measured linked cost. No new numeric rate target, production changes, hardware authorization, DMS history reduction or generated evidence committed.
