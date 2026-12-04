# Exact native preflight for PR #133

Baseline `943a7625fef6fa1ccc6c2e1f0250bd2369956d7d` and tested PR merge `9c06479511cd13449fba4b359ba7808600c7a7cd`. The latter merges candidate head `f72c25a01b1796a133551e95a2610c224cdf0f83`. This checkpoint records the independent local pinned Native builds and 11 host replays. Canonical and native binary pairing qualification are tracked by the [draft PR](https://github.com/Nibbels/Repetier-Firmware/pull/133).

The four recovery images save 358–366 B of raw Flash and 17 B of global SRAM each. The complete held fit corpus preserves 292 statuses, results including binary32 fields, and phase sequences. The largest observed slice drops from 100,224 to 77,254 own cycles and the fixed representative first slice from 37,997 to 29,460. The conditional all-board own-cycle bound drops from 490,494 to 364,518 for setup and 373,424 for any advance. The direct foreground fit stack is bounded at 273 B before interrupt nesting, up 9 B.

The linked stock handover and custom-rate range cover the final counted Z pulse and the normalization of a sticky carry. The complete RF2000v2 native representative replay processes all three eligible clearance conversions and executes the first fit. Its next real Timer3 and Timer5 commits arrive 101.618 ms and 101.616 ms after their respective previous commits. The last-window phase control also renews when the thermal flag arrives during the first fit. See the input scopes and clock/phase premises in the packages.

[Resources and host tests](resources-native.json) · [Fit replay summary](fit-summary.json) · [Timer1 case bundle](timer1-transition-native.zip) · [Thermal case bundle](linked-clearance-thermal-native.tar.xz)
