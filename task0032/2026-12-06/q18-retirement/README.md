# Task0032 — remove retired Q18 acceleration storage

Dependent candidate on #150 head 0e9015c6460f79a15fdb4531c8a8ba97551855b4. No release authorization; hardware/flash forbidden. [Prior exact arithmetic proof and layout audit](https://github.com/Nibbels/Repetier-Firmware/blob/79b1d98623d068fbab8802d109c95c75d27b42bc/task0032/2026-12-06/qualification-2044/README.md).

- Remove the unused StepProfile::fAcceleration field, its two writers and HAL::ComputeV. The sole retained acceleration owner is lookahead.accelerationPrim; direct profiles still use the existing distance-energy limits.
- Preserve the exact old integer admission interval 62 <= steps < 1023999968. The upper endpoint is the binary32 ties-to-even midpoint of 1023999936 and 1024000000. Do not expand any float calibration, geometry, rate or safety domain.
- Expected AVR StepProfile 12 -> 8 B, PrintLine 69 -> 65 B, queue 1661 -> 1565 B, direct 69 -> 65 B. Expected 100 B static SRAM benefit (not yet measured). The union and acceleration offset stay at 24 and 48; profile offsets become 52/54/56/58; remaining/task become 60/64.
- Migrate current linked DWARF verifier and shared archived seed adapter. For the new 65-byte slot, skip the obsolete Q18 seed; it would overwrite live lookahead acceleration. Keep historical seed/layout branches only for archived evidence. Existing historical host trace retains its original constant 655 test-only and original checksum.
- The independent retired float predicate is kept only in the motion-domain test: 5,000,003 comparisons including exact integer boundary, one million lower inputs, two million upper-neighbor inputs and two million full-width RNG inputs. Real projected acceleration replay covers the two boundaries and verifies rejection preserves the live acceleration value. Rebind reviewed source pins, not previous timing claims.

Required: actual canonical, native/CMake/pair and supplemental qualification on all four images, review linked ELF/layout, flash/SRAM/stack, Timer1/Timer0/PWM/ADC/E/UART, existing motion and host regressions. Confirm actual main push of #149 then #150 before this candidate is integrated. Compare with #150 exact green predecessor. No skipped acceptance or new group/rate policy. No test result or measured resource delta claimed by this commit.

## Integration resumption

Reapplied the exact candidate hunks on `098b95d1238919071d9abb8734904c4ddfa607c9` (including #152/#154/#155/#156). Rebound only the four changed refill source pins and two changed settled-epoch source pins; no timing proof carried over. The original #2047 `replay_joint_foreground` hardware-order disagreement remains open. Actual main and subsequent integration candidates require fresh qualification.
