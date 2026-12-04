# Task0032 S3.131 masked E-clock restart

The RF2000v2 Canonical #1853 image produces two physical E rising edges 261 CPU clocks apart in the retained-old-match sensitivity. The declared calibration requires at least 320 clocks and its configured feed ceiling requires at least 313 clocks. The alternative canceled-old-match sensitivity produces a 640-clock first gap on the same image. Both runs execute the linked settings application, main foreground and admitted interrupt routines. The recorded output contains settings, signed publications, pending values, selected IRQs, relevant MMIO writes and physical output edges.

The initial warm state declares the Timer0 phase (32), previous OCR0A (237), settled positive direction, three prepared 144-slot queue segments and a normalized compensation residue. The model explores two old-match interpretations. Prior physical reachability of all seeded values and the order on real silicon remain open. `releaseProof=false`.

## Replay

Use the exact `58d3cee774b2fbb86f8279124ae70f1d27a68e18` source checkout and the extracted [original Canonical #1853 artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47246711800/artifacts/15800690527). Alternatively use `original-artifacts/canonical` and `source` from the materialized [immutable S3.131 transfer](https://github.com/Nibbels/Repetier-Firmware/blob/3bdb52aeddecfae72064bfd1f557406c7b4c5f52/task0032/2026-12-04/host-e-s3-131/README.md). The transfer README links its base and includes the verified materialization command.

```sh
sha256sum -c SHA256SUMS
python3 -B reproduce.py --source /path/to/source --canonical /path/to/canonical --out /tmp/s131-reset-replay.json
```

`inputs.json` pins the original artifact ID, SHA256, byte count, board ELF identities and exact canonical members consumed by this replay. `reproduce.py` verifies these inputs, assembles the three linked interpreter members and compares the result byte for byte against `reset-witness-1853.json`. Python runs with assertions enabled and the fixtures use the Python standard library.
