# Task0043: factory-Off images and Main pair-planner composition

## Exact factory-Off round

Head `d4105126b4e23a3b0613712cdfe22c0969cbe809` was tested as merge
`a15cac16d09b58ec60ed1e8c0be72ee8ea67161f`, with actual Main parent
`9f3c5423ca211d2cc5f78f8028928042228e3cdd`. Its firmware subtree is
`df7b3714cbcf99811f362b4054caf17b0a04abc7`. The prose-only head differs from
code/test head `42b7a28850e1b211cfa9fe8802a2a2e62669a1af` in no build input.

[Native/CMake/Pair #1258](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48966426704)
and [Supplemental #1778](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48966426775)
passed. [Canonical #2822](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48966426756)
passed all host/four-AVR/A73, IRQ/CPU/service, source queue/direct-energy and
the linked predecessors. The repaired Slow-E source review and its finite-window
successor both passed in that hosted run. The first remaining failure was in
the active-CMP fixture during the full Advance/transport replay; the downstream
joint-chain report was consequently absent. The hosted run remains failed.

| Original artifact | ID | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| Canonical #2822 | 16613758799 | 39552487 | `8655c462a8ed4bfbfbe7a6caa9dd5ec94e50a76567862a417f4bda979a66dd15` |
| Native #1258 | 16614531165 | 30666065 | `2b664df9047593fc19ef7590b405facd965064509c8f49e02c401b9c293e4228` |

Both downloaded ZIP hashes and every member CRC are verified. The independent
original verifier passes image/map/recovery, actual native object/source and
199 canonical production-source checks per board, then correctly rejects the
missing joint-chain report. No original report is synthesized into the archive.
The successful native pair binds exactly the canonical outer ZIP above and
resolves all differences; it does not claim byte-identical Arduino/native ELFs.

## Measured resources: Digit CMP retained, factory-Off

| Board | Flash | Global SRAM | Lower recovery gap | Upper gap before bootloader | Growth after both required margins |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 244692 B | 4410 B | 256 B | 9260 B | 9004 B |
| RF2000 | 251922 B | 4551 B | 256 B | 2030 B | 1774 B |
| RF2000v2 | 251882 B | 4571 B | 256 B | 2070 B | 1814 B |
| RF2000-X44 | 246974 B | 4419 B | 256 B | 6978 B | 6722 B |

Canonical, native and actual CMake recovery builds agree. Relative to the
before-default firmware subtree `ea069b0f`, factory-Off adds **0 B Flash and
0 B global SRAM on all four boards**. It changes only the EEPROM factory byte
and initial boolean. The lower padding is already in the Flash total; growth
is `0x3e000 - Flash - 256`, without subtracting lower padding twice. These are
real image measurements, not complete Canonical acceptance or new Main-pair
resource values. The [full-removal reserve](../../z-offset/digit-cmp-flash-reserve.md)
remains unspent; valid saved On/Off selections remain supported.

## Bounded active-CMP fixture correction

`mesh_active_cmp.py::ActiveCmpWitness.prepare` strictly expected the original
24-byte `DigitCompensation` object and byte13=1, then immediately overwrote
byte13 with0. Every subsequent geometry oracle and both active/continuous-CMP
reports already required Digit-Z off. The candidate correctly initializes that
byte to0, so the first assertion fails before those motion cases begin.

The correction retains the exact24-byte layout, requires initial0 and removes
the redundant write. It neither accepts multiple layouts/defaults nor changes
the mesh, force, publication, physical Z/E pulse, UART or storage oracles.
`mesh_cmp_pair` inherits the same preparation. Existing saved-On behavior is
covered separately by the actual Session/decoder and explicit-On functional
replays; this bounded mesh witness continues to declare Digit-Z off.

An independent AST review confirms that only that guard and redundant store
change. A probe executes the actual initialization and complete preparation on
all four original ELFs: factory0 succeeds; injected On1 and object sizes23/25
each fail at the exact guard. All16 controls pass. These preparation checks
stop before the timed replay and are not themselves a motion result.

Complete original-image Advance/transport and downstream joint-chain diagnostics
must run with this correction. Their results are kept separate from the failed
hosted round. New complete hosted qualification remains required.

## Composition with Main 7b7110fd

Main `7b7110fd4ab08449385cd429d1f0bc191e2d6585` adds a functional pair-planner
change selected from Task0044. Its [integration record](../../../coordination/tasks/Task0032-cu070-selective-integration.md)
is authoritative for that slice. The composed production subtree is
`0549b1c86f4f5e9f4e7e6904ac92ed8b60e06894`. The first guard checks occupancy and snapshots
the previous tail's mutable length. Pair arithmetic runs without blocking the
published tail. The second guard rechecks occupancy before publishing its exit;
if Timer1 has retired too far, the new entry returns to zero and the old tail
is untouched. This is not a pure cleanup and does not install the rest of
multi-segment lookahead or change queue capacity.

Both planner files are taken byte-for-byte from Main. Its removed DMS zero
getter alias was already absent in Task0043, whose event/freshness API remains.
Task0043 marks only its unpublished new slot and later updates minimum and
observation state. It adds no queue producer or write to the planner geometry,
mutable tail length or endpoint fields between those guards.

Exactly two textual conflicts required decisions. The homeAxis fixture retains
Task0043's guarded old-observation rejection unchanged. The arrival fixture
retains both owners' restricted numerical rationale, all15 exact pins including
both SenseOffset callees, and the new planner SHA-256
`23808e03addd9cac760f75d512e3067400c2bc2b35be2f7e2ab4726af1b2fb5e`.
The auto-merged G1 tool retains the complete new `pair-snapshot-commit-v1` schema
and historical guards plus Task0043's exact preparation-span binding.

All14 focused runners pass. Seven planner/source runners cover20000 actual
pairs,192 retirement interleavings and three compiled mutations,7168 independent
slot references, schema/guard/commit negatives and160 arrival manifests with
40960 total subwindow/prefix cases. Seven Task0043 runners cover actual first/
minimum activation, short lower segments,1588 epoch cases, full/partial/failed
homing, the preserved observation assertion, explicit-On pause behavior and
all24 Slow-E pins with nine negative controls. The tested production inputs
were unchanged throughout these runs; no physical printer result is inferred.

The combined candidate requires its own Canonical, Native/CMake/Pair and
Supplemental qualification, actual four-board resource margins and linked
IRQ/service/queue costs. No previous endpoint profile, queue phase or linked
timing value is transferred as acceptance. [Task0043](../../../coordination/tasks/Task0043.md)
and [Draft PR #259](https://github.com/Nibbels/Repetier-Firmware/pull/259) carry the
current qualification boundary. Main production integration remains with0032/
0039; optional automatic M3912 reference selection and hardware remain separate.

Generated images, logs and reports stay outside Git. Only a genuinely needed
qualified reference or unresolved decision evidence is selected for external
retention; this intermediate factory-default failure is not automatically an
extra raw archive.
