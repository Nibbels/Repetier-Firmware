# Qualified four-board firmware and native build

`qualified.json` identifies each original hosted ZIP and the base used to restore it. The canonical compressed delta is stored in two consecutive parts.

```sh
cat canonical-delta.tar.xz.part1 canonical-delta.tar.xz.part2 > canonical-delta.tar.xz
sha256sum canonical-delta.tar.xz
```

The joined file is 14200412 bytes and has SHA-256 `6b44ba955b0951f2f0e2d820b5d423d4dfd7e8182d0ffbec39ffb461c5de6fd7`. The native delta is complete as stored. Each tar contains its own `restore.py`. The restored ZIP bytes have been compared to their hosted originals.
