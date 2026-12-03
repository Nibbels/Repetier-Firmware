# Task0032 FIFO2 checkpoint — exact push #1829 / #265 / #785

Source: `f4e2f5566666cbe6bb83874c8d60dc592aaea031`, parent
`ab8eeb9e8eed3b7279deab52a5ff08c0d545579a`.
This is a constructed retention package, **not the original GitHub artifact**.
Original ZIP digests, exact member hashes, successful job metadata and source
snapshots are recorded in `manifest.json`. `releaseProof=false` throughout.

## Verified result

- Canonical #1829 (run47120218599), native/CMake/pair #265
  (run47120218472), and supplemental #785 (run47120218475) succeeded on this SHA.
- All 40 final ELF/image/recovery members compare byte-for-byte equal to the
  qualified predecessor within each build family: 24 canonical, 16 native, including
  eight ELFs. Resource and recovery fields are unchanged. Canonical and native
  are not claimed byte-identical to each other; the existing pair analyzer
  resolves their known build-family differences.
- All existing IRQ board objects and all A73 non-provenance fields are exactly
  equal. Removing only the 36 new `fifo2Certificate` values makes every existing
  linked-advance board object exactly equal, including motion/RX timing.
- All 24 finite movement traces certify two completed-but-unread slots and full
  drainage. Minimum observed successor slack (RF1000/RF2000/RF2000v2/X44) is
  **622/399/605/617 CPU cycles**. This is measured finite-trace slack, not a
  response upper bound or a worst-case global margin.
- Each board retains three controls: held-third-byte rejects the sufficient
  two-slot certificate while draining; hardware-overrun rejects and reports a
  lost ID; software-ring-full keeps hardware capacity and drains, while the
  firmware reports software loss. Rejection alone is not a silicon-loss proof.
- Hosted independent-oracle tests passed 22327 distinct-time histories,
  12634 tied/invalid-ID histories, 16 directed cases and 6 malformed contracts.
  The maintained USART suite passed its positive/loss/status and 20 boundary cases.
- Native intermediate objects are deliberately not called identical: 50 objects
  per board differ. Their stored hashes were verified against actual bytes;
  source/dependency/toolchain audit fields match. Raw maps/disassembly have
  temporary-path differences; the comparator records exact hashes and its
  narrow normalization. All final image bytes were compared directly.

## Reproducibility and contents

`verify_retained.py` verifies every retained member hash and exact-source CI
metadata. `reproduce-fifo2.py` runs the pinned checker and independent queue
observer tests, reconstructs all offered completion schedules (including IDs
lost in the hardware-negative control), and reproduces all 36 certificate
objects exactly from the retained canonical instruction trace. It needs only
Python's standard library. It does not rerun AVR instructions.

That reproducer optionally accepts the pinned predecessor retention ZIP as its
single argument. It then verifies the complete old linked-advance and IRQ board
objects still match after removing only the new certificates. The predecessor
is retained at commit `2cd73247fc6946d1bf00bfb3ce9274f777f4eaa6`, path
`task0032/2026-12-03/pwm-followup-1827/retained.zip`, SHA256
`03b7b298331b943a91a545c12c47b651bdbbdddd509b1411ed0fd5d7d3adad01`.

`comparison/compare-1827-1829.py` reproduces the complete binary/resource/audit
comparison when supplied the four original GitHub ZIPs in its documented order.
Their exact hashes are pinned. Its complete observed output is retained beside
it. Original artifacts have finite retention; this compact bundle keeps the
new proof inputs, source and results without copying unchanged large images.

The 40 unchanged image members map by exact hash to the already retained #1825
canonical/#261 native selected archives at immutable commit
`ff08330b064b40742c76e99fb52977b72a6799d5`; `referenceImages` and
`unchangedImageMappings` in the manifest give exact archive/member paths and
digests. The predecessor retention supplies the #1825→#1827 identity link.
This package does not reconstruct the original outer GitHub ZIP byte layout.

Firmware source did not change in this checkpoint. Joint PWM/OVF/ADC/Timer3/5,
real foreground completion, general UART/E arrival/service proofs, release and
hardware qualification remain open. No flashing or hardware experiment occurred.
