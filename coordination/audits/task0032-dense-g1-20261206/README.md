# Task0032 private dense G1 preparation diagnostic

Pinned exact already qualified PR143 tested merge d15be417fe098cf3af739abcb4bed963478029b9, canonical #2032 artifact 15991670595, independently verified ZIP SHA256 26a4df1a39555fae2d8cef5e16a38233d3dc64874c396a88e3060f16a09cece7. Source branch base 09de75ee has identical tree. No production changes, no rebuild of known images, no parallel production owner. The two ongoing main/PR qualifications are independent.

Question: how much own linked CPU does the real decoded G1 dispatch require at each warm queue occupancy, including actual tail lookahead and no-motion fractional target commits? Acceptance: all 24 occupancy classes, real queue publications, independently derived XY/E counts and E carry; no output, old slot overwrites or physical pulses in the isolated preparation run. Two declared synthetic geometries, one with eight X / six Y / two E steps and one with fractional step targets; explicit Binary V2 frames retained for follow-up. At this stage no simulated concurrent IRQ or serial parser and no physical motion, no claim of actual sustained wire throughput or release. The existing linked warm one-command and older dense credited evidence are complementary; a later coupled actual RX/ACK/pulse replay remains necessary. This task-private workflow is only for the otherwise unsupported diagnostic and will not be merged into the production workflows. Keep failures and fix fixture assumptions rather than weakening checks.

M3912 and host qualification proof: https://github.com/Nibbels/Repetier-Firmware/tree/459734d4642042869498a7c3f4e35d544fc9db12/task0032/2026-12-06/m3912-qualified-d15be417

Main 91957a22 (#142) actual push #2034/#470/#990 and refreshed M3912 8bf2566a #2035/#471/#991 are the active integration owner's lanes. No writes to those refs in this diagnostic.

Diagnostic #1 (47660650587) downloaded and verified the pinned ZIP and reached RF1000 measurement initialization. The substring symbol lookup found both the exact callable symbol and its ::__c flash-string label; switch to exact name and verify code membership. No actual G1 result yet; no weakened assertion.
