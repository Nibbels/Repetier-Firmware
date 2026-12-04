# Task0032 S3.132 masked E-clock restart

The exact push candidate is `765e372b7e4d699956ec37718c4291a026a23518`, tree `929591cfc8a96042211f1aa7173f3d60210021bf`, parent `58d3cee774b2fbb86f8279124ae70f1d27a68e18`. This archive retains every file from all four original workflow artifacts (2308 files), the full committed source tree, Git commit and tree objects, and the executed job logs. `releaseProof=false`.

| Gate | Exact run | Attempt | Successful jobs | Workflow-selected skips |
| --- | --- | ---: | ---: | ---: |
| canonical | [#1860](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303704026) | 1 | 1 | 0 |
| native | [#296](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303703907) | 1 | 1 | 0 |
| supplemental | [#816](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303703962) | 1 | 2 | 46 |

The RF2000v2 S3.131 sensitivity produced two physical E rising edges 261 CPU cycles apart at a configured calibrated minimum of 320. The same seeded replay on S3.132 records 864, 608 and 641 cycles in both old-match sensitivities. The bounds concern the declared warm state, event models and linked images. Prior reachability of every seed and physical hardware measurements remain open. [Immutable S3.131 reproducer](https://github.com/Nibbels/Repetier-Firmware/tree/8a68eacca6d544d4c1a1a2ea7889cc5c1bf17f6e/task0032/2026-12-04/e-restart-reproducer-1853)

| Board | Flash bytes (change) | Static SRAM bytes | Conditional pending to selection (cycles) | Conditional flag to rearm/disarm (cycles) |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 244930 (+12) | 5779 | 5243 | 5517 |
| RF2000 | 251384 (+12) | 5743 | 5804 | 6096 |
| RF2000v2 | 251392 (+16) | 5861 | 5804 | 6096 |
| RF2000-X44 | 247250 (+12) | 5758 | 5380 | 5651 |

On all four images the far restart takes at most 47 cycles from the counter read through the final W1C. The near path takes 2 cycles from the earlier clear through sampling and 9 cycles from sampling through OCIE enable. The derived nonnested vector body lower bound is 92 cycles. The same-image pending and own-time bounds keep the rearm/disarm response below the 16320-cycle old-target recurrence under the documented admission and ownership premises. The full per-configuration start-to-return costs and directed negative controls are under `diagnostics`. The hosted run retains all existing planner, peripheral and G1 input classes; `diagnostics/coverage-hosted.json` records the selected-input identity checks.

| Original artifact | ID | File members | ZIP bytes | Original SHA256 |
| --- | ---: | ---: | ---: | --- |
| Supplemental compare-phase-clock | 15825845708 | 4 | 10549 | `ef589c180c2a64488df42f0e7f793ee8f85000ba94af549e90023e717a9110e0` |
| Supplemental linked-costs | 15824867269 | 4 | 43437 | `45af238b625ad75e88340142d2c44bcbcc22c864d51563cd8d92169224e71e34` |
| native | 15825923410 | 718 | 26929451 | `e418c3897d4733c44c20459cd8abc23fb0424c1dc15d151f3f26ca5763fb3c85` |
| canonical | 15826926332 | 1582 | 57751788 | `395c639f6b52b5e5ff821012f6303dfd93946e796e95903491ecfd118c3bb5db` |

## Reconstruction

First reassemble and extract this package. Follow the linked S3.131 package instructions for its immutable S3.130 base and use the resulting `materialized-s131` directory. The stock S3.131 transfer manifest SHA256 is `1536af647190d611dc5101144973a3142baf47493ac0a1c5d8aac6d18fbf5380`. [S3.131 base archive](https://github.com/Nibbels/Repetier-Firmware/blob/3bdb52aeddecfae72064bfd1f557406c7b4c5f52/task0032/2026-12-04/host-e-s3-131/README.md)

```sh
python3 -B reassemble.py --out e-restart-s3-132.zip
python3 -m zipfile -e e-restart-s3-132.zip s132-package
cd s132-package
python3 -B materialize.py --base /path/to/materialized-s131 --out /path/to/materialized-s132 --original-zips /path/to/original-s132-zips
```

Use Python with assertions enabled, `zstd` with patch support and Node.js for optional original ZIP reconstruction. The qualifying Node was v24.22.3 with zlib 1.3.2.1-motley-285e94b. Omitting `--original-zips` reconstructs every uncompressed artifact member, file mode of the Git snapshot, and raw Git commit/tree object using Python and `zstd`. The verifier hashes each member and recursively checks the original Git tree against the verified source blobs. Full ZIP reconstruction also restores each original header, data descriptor, central directory and deflate stream and verifies each resulting original archive against its GitHub SHA256. `manifest.json` records field-level identities, deduplication and patch bases. `ci` retains the original GitHub run, attempt-job, artifact metadata and all four executed job logs.

## Repeat the linked diagnostics

```sh
python3 -B diagnostics/replay_starts.py --base /path/to/materialized-s131 --candidate /path/to/materialized-s132 --design diagnostics/design
python3 -B diagnostics/linked_mutation_controls.py --source /path/to/materialized-s132/source --canonical /path/to/materialized-s132/original-artifacts/canonical --out /tmp/mutation-controls.json
```

`diagnostics/design/lifecycle-note.md` gives the scopes and reproduction details for the owner-level direction reset, pressure and wake follow-ups. Its source files and finite inputs are retained. The local pure-production preflight used `1fd54118d58f819ab52c930bba11e201d82e1a9c`; the start-to-return observer and directed checks were repeated against the hosted S3.132 evidence. `audit.json` retains both image identities and the bounded start ranges. The full original artifact contents include the four-board IRQ, A73, finite-window, service, joint replay, recovery, CMake/native and paired image reports. The remaining C–H and physical acceptance obligations are open.
