# PR 133 native comparison and linked numerical replay

The base is `9fb264ee63f16d806495b809f337a18eec6b6eb1`. The tested PR merge is `7641eb3d179086c147e46bd938c8764c5ddb85a6` and the PR head is `72ecd72aa6961f769008e7bd2d8e948f6bfe55c2`. The resulting executable HEX hashes, local ELF hashes, raw Flash, static SRAM, bootloader gaps, recovery tests and conditional stack inventories appear in [comparison.json](comparison.json). Debug paths affect ELF hashes. The linked oracle compared all 73 cases on each of four merge images against the [pinned earlier fit qualification](https://github.com/Nibbels/Repetier-Firmware/tree/5ace29ce24da17e14a7bb6b2a60785f5b642545a/zscan/2026-12-04/optimizer-pr133/lcd-thermal-b1397c4d). The per-board digest covers the ordered case names, counts, statuses, result fields and phase/index sequence. Observed numerical maxima apply to those cases. The stack inventory overapproximates feasible paths and retains the repository's ordinary guard assumptions. It provides a static diagnostic. These tests run without physical hardware.

## Reproduction

Use the [native CI build setup](https://github.com/Nibbels/Repetier-Firmware/blob/7641eb3d179086c147e46bd938c8764c5ddb85a6/.github/workflows/task0039-native.yml#L27-L50) with Arduino's AVR GCC 7.3.0-atmel3.6.1-arduino7 tools, stock bootloader fixture, readelf and Python with NetworkX 3.4.2. Place clean checkouts of the base and test merge in `$work/base` and `$work/source`. Supply absolute paths `$here` for this evidence directory, `$avr_bin` for the toolchain bin directory, `$boot_hex` for the stock fixture, and `$previous_fit_proof` for the earlier qualification's `fit-proof.zip`. The historical `review-board-abi.py` is reproduced byte-for-byte from that ZIP. It checks each new ELF's exact entry hash, compiler-generated argument locations and call sites before the fitness harness runs.

```sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 TZ=UTC
for mode in base source; do
  repo="$work/$mode"
  export SOURCE_DATE_EPOCH=$(git -C "$repo" show -s --format=%ct HEAD)
  for board in RF1000 RF2000 RF2000v2 RF2000-X44; do
    out="$work/out-$mode-$board"
    python3 "$repo/tools/task0039-native-build.py" "$out" --board "$board" \
      --avr-bin "$avr_bin" --bootloader "$boot_hex"
    python3 "$here/stack.py" "$repo" "$out" "$board" > "$work/stack-$mode-$board.json"
    if [ "$mode" = source ]; then
      python3 "$repo/tools/scan-beta-linked-fit.py" --evidence "$out" --board "$board" \
        --out "$work/inventory-$board.json"
      python3 "$here/review-board-abi.py" "$out" "$work/inventory-$board.json" "$work/abi-$board.json"
      python3 "$repo/tools/scan-beta-linked-fit.py" --evidence "$out" --board "$board" \
        --abi-manifest "$work/abi-$board.json" --out "$work/case-$board.json"
    fi
  done
done
python3 "$here/summarize.py" "$work" "$previous_fit_proof" > "$work/comparison.json"
```

## RF2000v2 display and thermal service

The archived [display driver and capture](https://github.com/Nibbels/Repetier-Firmware/tree/5ace29ce24da17e14a7bb6b2a60785f5b642545a/zscan/2026-12-04/optimizer-pr133/lcd-thermal-b1397c4d) also executed on the merge's native RF2000v2 image. Reproduce each JSON with `lcd.py --repo "$work/source" --image "$zip" --elf "$out/RF2000v2/build/Repetier.ino.elf" --points capture.json --out result.json --owner "$owner" --lcd-initial-age-ms 268 --finish-redraw --compensation-countdown 20 --align`. Use `bed-mesh` and `z-offset` as owners and `out=$work/out-source-RF2000v2`. The ZIP contains the selected native build's `summary.json` plus `RF2000v2/symbols.txt`, `RF2000v2/disassembly.txt`, `RF2000v2/build/Repetier.ino.elf` and `RF2000v2/build/Repetier.ino.hex`, preserving those paths. The driver validates the executable hashes and checks the firmware commit. Each JSON records the warm state and peripheral phases. A quiet UART, a bed already heating and a naturally due redraw are part of this fixture.

The same original driver and inputs completed on the base checkouts and binaries (`source` → `base` in the reproduction above). On RF2000v2 the measured time from return of the first fit to the next bed grant fell from 42.290875 to 14.281875 ms for the full mesh and from 42.305000 to 14.2503125 ms for the one-point scan. The intervals between successive bed grants fell from 139.1224375 to 109.7459375 ms and from 138.321625 to 109.1293125 ms respectively. All four executions transmitted 168 LCD enable pulses. Scaling uses the actual 16 MHz board clock. These results describe the stated foreground and peripheral phases.
