# Conditional stack bound in the numerical Z-scan fit

The linked inputs are Canonical #1883 artifact 15871107918 for `73423f514c995be735e607614b561d6144ab946b`. The original ZIP SHA-256 is `c5f27fde91a7955cc19af2f1c2e3b69521eb613d09fc73d4f7a2535de3fa384f`. [Canonical workflow](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602581)

| Board | Foreground (B) | Nested IRQ (B) | Combined (B) | Internal SRAM remaining (B) |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 1141 | 129 | 1270 | 889 |
| RF2000 | 1145 | 129 | 1274 | 917 |
| RF2000v2 | 1145 | 129 | 1274 | 799 |
| RF2000-X44 | 1141 | 129 | 1270 | 906 |

Both `HeatBedScan::measureMeshPoint` and `ZOffsetScan::measureSurface` reach the same numerical subtree through separate linked call sites under `dispatchScanWork`. The report pins each site and independently maximizes its foreground caller stack. The arithmetic subtree of `advanceFit` takes up to 136 B including its return PC. The direct main-to-fit path previously bounded at 273 B would leave 1671 B on RF2000v2 after charging the same nested IRQ envelope. The table covers the first advance and subsequent advances from wider admitted foreground call contexts.

The frame inventory follows AVR stack effects and repeats the canonical contextual diagnostic, anchored to the prepared sketch and linked image fingerprints. It preserves canonical reentry guards and uses neither the optional lifetime rules nor operation-phase exclusions. The conservative caller witnesses include infeasible phase combinations. Each row describes an upper bound under the existing A73 call, stack and peripheral assumptions, with no observed worst-case hardware stack claim.

The longest conservative nested IRQ envelope charges 93 B for Timer1 and 36 B for Timer0 COMPB, with both interrupted PCs included. Only Timer1 opens interrupt admission. Its linked OCIE1A self-mask excludes self-preemption, and the other enabled vectors remain nonnesting. This composes with the full fit foreground ceiling, including instruction boundaries where IRQs are masked. The internal SRAM remaining is the static-free count after `.data`, `.bss` and `.noinit`, minus the combined stack envelope.

The scope is the numerical fit through both scan callers. The exact A73 whole-foreground diagnostic has 397 B remaining on its limiting board under its conditional model. Global image-ownership/source admission and end-to-end software release qualification remain open. The proof does not cover hardware acceptance, the thermal gap between successful grants, or caller behavior after fit return.

## Reproduction

`stack-bound.py` accepts the tested checkout via `--repo` and the SHA-verified full Canonical ZIP via `--archive`. It prints the table data and foreground witnesses in `stack-bound.json`. The executable uses the pinned checkout's A73 stack tools and Python's standard library. The Canonical `a73-linked.json` member is pinned for the IRQ inventory. The foreground inventory is recomputed.

The lean `canonical-1883-inputs.zip` can be reconstructed from the sibling Canonical images using the archive's `linked-inputs.py`. Its SHA-256 is `53bfd3b8c9e03129454e2ab01bcc90e7cb623ddb60c9dbb2bdb984eca56cc3b1`. In that mode, `--retained` points to the directory containing `sketch-files.json` and `Repetier.ino.cpp`. The driver reconstructs the omitted prepared sketch files from the exact checkout, verifies every hash and recovers the original ABI/guard inputs. The result from the lean ZIP is byte-identical to the result from the full Canonical ZIP.
