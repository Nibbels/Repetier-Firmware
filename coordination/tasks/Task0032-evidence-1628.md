# Task0032/0039 — exact archived evidence #1628/#64/#584

Head 6adf47c8126d30c520fb86f3844066bfe29727cb, tested merge 2be62d8701b8facdc13869e4323d8ca486f47bd3. All three workflows completed successfully; all four ZIPs downloaded and SHA256 and ZIP CRC independently verified.

| Run / job | Artifact ID / entries | SHA256 |
|---|---|---|
| [Canonical #1628](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46486445387), 142087324470 | 15409404931 / 1587 | efa6d777f625f55e5673fa875b1e914e60c4ca57f397a6d169e464a9518df3a3 |
| [Native #64](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46486445182), 142087385891 | 15411185664 / 763 | d39571eb9fc0800cc3647fc41a985a04cde1c76de7cf37f6ace2793e52e60546 |
| [Supplemental #584](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46486445344), 142087171869 | 15409104311 / 4 | 7af7b570a8add38445a8ca2c888d15cb078ad0b925341fa19962c2a73ebf63b9 |
| Supplemental #584, 142087173648 | 15408539713 / 4 | 94e8d868474dd62cb8bf5888f02963d2831e44320f5b281c8f2d1d6cc26de891 |

All eight ELF and application HEX hashes match #1621/#57 exactly; all EEPROM and canonical bootloader-combined image hashes likewise match [prior evidence](Task0032-evidence-1621.md). No production source changed. Independently recomputed all eight ELF/map/application/EEPROM and all eight canonical bootloader-combined image member hashes; all agree with these archived summaries. Map hashes (RF1000/RF2000/RF2000v2/X44):
- Canonical: 077c1ecf6732e07efd8fdd77d22ee9f521d111520d02a478cf20e82e3eedfbdc b5d73b812dbdf05666ab59e5861d71dd349da5b51f6eafd12c7d4eb31ac1a960 0f57899aea358ea58b38a854dc5faf8f4427b8a079745c6e5ad903793ae4b7e9 fa084eb01bc289bea9ee3f54a7e26b2a56630a183014a55a64b9d9991df6e386
- Native: 48e4d8a173b2932f1c14d4a5ae7d5aecff5cf74edfdc405a09692bfb387ee8a9 2680ad6abe4c891c898b02bcc79032d23f11530a0c958494f10fd547b519d336 9f267bdb087cec3cc1b9ee6bdf04ced3a4b558df5668718fdf017f0a5bfca8ea ed747ae335e650202067f1658ff1358b0c1defc74f4442b0546685c66f9bfd73

Report SHA256:
- canonical summary 5382c0c0d6253ffd2579fcba31a213d535b0033e6f124dd526987fd8aaba1270
- a73-linked 3abfe232d434683258bf17a5d85fb75e71e92a7ea850e80acb49080b7bdff9b2
- advance-service 0ec354393954462ed9c1dfbaf2c5b977492a7e36deca428d7cadb698758a6061
- compare-tail 1b3c85ee10a91fc2b66c5aab4bf7280de2b3ac6c74b95d8d3080be5d505a0cce
- finite-window-advance-example 92e2759ffa8815dbd838f48e2582fbf9e76fdd586723df717957b2ede8950b00
- finite-window-demand 37e4c2fcd1acf0e4d358dc0f62f578e1d2a4b80cb8d30570765a8a8bcec2694c
- irq-cpu f617312022e4da4e1e46757eca3e9bde10f3d778691effb5918d726a5069bcda
- linked-advance-debt bd40a13bce1814c118c63d9ea8b1296b35e6855a7595871118e40ba39211dcb1
- linked-cmp e3fa08e803f0ff030490c63eeaab3917f799fc408f8ffa0e58e31e233cb036af
- linked-decimal32 ff2e0a0ed51d171ad04541392210a7215009c6999d02acae5eb12bf033046b11
- linked-digitflow da5bfec99f8c11dce759c53a9745abd255262205a9cfca6cb77f7d5b7fa050b4
- linked-energy 740945244c73e8cd50368f9fd8c4b31dc2b9c6eb794ff1a8ffcc357497b863cb
- linked-queue-packs 220a8f992a05ab2f1abf5d1da16483587cc269895550ec8c5a2a42e4fc7872b5
- linked-ramp c0bbb970d86d6303900d56bad1233a6a7382baeddd673a84c9ba375c859380eb
- linked-transport e648b1aa664c0f9dffb17b108d35f2d138ec614242a1ec51765de11a2c4dcecb
- linked-z-chain acc66f9fdb66dbf4a95ef0ccc8d4efe3ce212562cd272f8c74e5b46b1eaa03be
- planner-window 2b2a5ab1ca8d4aa7171c7309935c5e7a129e0ea8023d8a86a22abc025b33cd4f
- uart-wire-bound babd8b00cb894842bfce8abc90b6d70358802cb28cc5789e6dbe513b669245db
- native summary e94264b9aea57c7bbcb3f7488d5369a82a65db6dc4120894b32e0774f52e0f7e
- build-comparison 5d605139afcbcf46c890c31bfe7e0aa9b8a777cd0b094d27b4baad9a28153777
- canonical-library-inventory f372d1e51dcb6d214f92f50ab9029be5504825ad177c38712adc5a9b06c15890
- native-library-inventory 672c0794ebdc7601eadd974340e46e80aa769dd8b49b829392c9df7193c3f1d0
- overflow-readiness 46c12f7b1a02463cdff5c39b4374c90f722d44574e10b20c70046c6125ca9737

Native Timer0 audit PASS: only RF2000v2 has the one excluded direct-write lookalike at 0x134ec in the verified scan switch table; runtime counts/callers retained. All conditionalAckUpperCycles remain null; releaseProof false. This is not the final safety/CPU proof.

Actual-source FastRoot98 composition confirms local pacing findings exactly: 20000 paired, 2267 changed, 2500 direct, 40000 joins (30658 moving), 0 rejected; maximum relative metric difference .000366210938, rate difference .0125 (80->79), junction absolute delta 24 steps/s. Positive queue count 51 (37 depth0, 14 depth1), +8 at 10759->10767 depth1, largest relative .000751314801 at 1331->1332 depth0; path .0523500443 mm/s; ceil cruise period -9 cycles; max nominal duration drop .000343541059. Positive direct count 8 (all depth0), +1, largest relative .000740740741, path .00696444444 mm/s, cruise period -8 cycles, nominal duration drop .000130878632. 5400 curve segments, 5346 moving joins, exact planned signed sums, max nominal curve time delta .000165356802. These remain nominal/geometry evidence, not actual edge-rate proof.

Owner 2026-11-30: select 1 step/s ordinary-host nominal minimum, pending qualification; lower internal reductions permitted, independent braking-to-zero and safety/direct/guarded policy. Prefer structural removal/decoupling of signed-32 total nominal duration over widening or artificial higher minimum. Qualify long waits with stop/pause/abort and periodic services. No additional microstep/factor restriction without demonstrated need. Accept observed ~0.075% positive pacing quality deviation subject to hard limits; no major pacing rewrite solely for that difference. Re-evaluate simple FastRoot98 integration after mandatory work and headroom.
