# Independent local versus hosted comparison

Model source 9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22; #1821 tested merge 95e6c4f1a02da82ba81db09f2ee23fb4552f8d30 and #1822 tested merge b2f132b9dd67a43e4a5eea089b828410cdb2ef30. The candidate RX diagnostics ZIP has SHA256 f81520b20d97939e3553bce904576325560585440fbb078ca62e4099409763f0 and Git blob da174c5cc91fcd45098d5358581f2a7cd4614744. It retains all four exact local 1821/9f70 RX reports and the as-run driver.

The hosted comparator independently verifies all 24 movement and 12 control objects without field filtering or numerical tolerance. All canonical ELF/images and recovery payloads are byte-identical across 1821/1822. Root independently verifies both outer ZIP SHA256/CRC, all 24+16 member hashes and exact native/canonical pair; all 819+110 selected member hashes per pair match the original downloaded archives.

The final comparator supports the original inputs and a portable selected-archive mode. The selected mode was run in isolation with only the two selected ZIPs, pinned manifest and local-diagnostics ZIP; no original ZIP, extracted directory or loose local report was available. It verifies the pinned manifest, exact archive digests, exact member sets/CRCs/hashes and all five local-diagnostic members. Six mutated-input cases were rejected. Both modes produce identical semantic results; their provenance differs explicitly. See the selected and portability-check JSON reports.

The pwm-state-research folder retains a separate conditional full-graph refinement and an independently executed two-call helper check. The complete graph maximization retains sample-bit state across nested synchronizations and uses actual branch/skip edge costs. These new bounds are read-only research, not a replacement for qualified P0 fields or full workload admission. Additional independent graph-review and receiver-timing sensitivity evidence is retained separately when complete.

All evidence is software-only and scoped to declared finite events or explicit conditional analysis premises. No hardware experiment or release proof.
