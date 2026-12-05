# Exact current fit/preview stack and host arrival

Same four canonical images of 2d3b164321a34e41ec2d3a1ee325ec5fda55a82e
(#1920), archive 15908960699,
SHA256 69049d27e2d053f6418c48c578d7f27b36601dfcb3b8b6f695f0a2e0d77369e6.

[Successful run 47467833920](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47467833920):
stack artifact 15909603061, host artifact 15909509450. Full raw reports
under stack-host-2d3b1643, hashes and lengths in manifest.
Earlier diagnostic failures and preserved M360 witness: stack-host-first-attempt.md.

## Contextual stack

Reuse exact A73 frame graph and existing guard/reentry model, no optional
phase/ownership exclusions. Recompute the general A73 maximum, then
maximize only live paths containing the linked target frame, including all
descendants. The infeasible mixed-operation witnesses are conservative;
the linked evidence does not assert such concurrent operations happen.

| Board | Fit foreground B | Nested IRQ B | Remaining B during fit | M112 preview foreground B | Remaining B during preview | General A73 remainder B |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 1141 | 129 | 887 | 1454 | 574 | 464 |
| RF2000 | 1038 | 131 | 1022 | 1351 | 709 | 594 |
| RF2000v2 | 1038 | 131 | 904 | 1351 | 591 | 476 |
| X44 | 1034 | 129 | 1010 | 1347 | 697 | 595 |

These are conditional exact-image stack diagnostics, not hardware
measurements or a global release proof. The preview is separately bounded
because it does not run inside the pure numerical subtree.

## Linked host frames during first fit (RF2000v2)

The panel-started scan's actual linked foreground, warm active bed, normal
LCD, actual RX/TX ISR and DMS peripherals. One ASCII frame arrives during the
first numerical fit. The full offered bytes are consumed without modeled
DOR or firmware transport loss; dispatch occurs after fit. Actual next
thermal grant happens during M117's dispatch and after M360's dispatch.

| Frame | RX bytes | Heater grant interval (clocks/ms) | Fit return -> grant (clocks/ms) | Progress grant interval (clocks/ms) |
|---|---:|---:|---:|---:|
| M117 | 21 | 1770170 / 110.635625 | 213193 / 13.3245625 | 1770170 / 110.635625 |
| M360 | 5 | 2292370 / 143.273125 | 737626 / 46.101625 | 2292938 / 143.308625 |

The original host observer required the entire command to end before the
grant. M117 actually starts 2158124, grants 2361364, ends 2834917; the
renderer intentionally services temperature between rows. The new observer
records relation instead of asserting an unnecessary ordering, retaining
all other checks. These are finite phase witnesses, not arbitrary host
arrival or continuous line-rate guarantees.

## Remaining response proof

A73 largest foreground masks 924/1197/1197/998 clocks; wrap-correlated
refinement 778/983/983/826. Largest contexts are HAL::setHeaterDuty and
HAL::HeaterSample::read, not numerical fit. Healthy masks must be composed
with actual ISR return admission and recurrence, not multiplied blindly
as independent worst cases. Nonstoppable PWM phase-restricted body peaks
1308/1559/1559/1408. Current next task-private analysis bounds aggregate
foreground work with a finite number of eligible instructions while an IRQ
is pending, using same linked SREG/delayed-enable CFG and conservative
call/return graph. It does not remove any production mask or safety check.

No production modifications. Task0032 retains sole integration ownership.
