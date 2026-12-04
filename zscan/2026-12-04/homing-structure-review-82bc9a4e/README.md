# Homing entry points and bed compensation

Independent local review of [ZScan 82bc9a4e](https://github.com/Nibbels/Repetier-Firmware/commit/82bc9a4e900aa804575f0efc46e34491284ecf1f). The production branch was read only. The earlier +230/+496/+496/+536 raw Flash comparison covers the entire 39-firmware-file mesh persistence and homing change. [Earlier controlled comparison](https://github.com/Nibbels/Repetier-Firmware/blob/82bc9a4e/docs/z-offset/update-checkpoint.md#mesh-persistence-qualification).

| Local diagnostic | RF1000 | RF2000 | RF2000v2 | RF2000-X44 |
| --- | ---: | ---: | ---: | ---: |
| Baseline raw Flash, bytes | 246648 | 253292 | 253296 | 249156 |
| Single shared activation check, delta | -8 | -8 | -8 | -8 |
| Separate normal/scan entries with explicit ownership checks, delta | +28 | +30 | +30 | +28 |
| Reference-only core without mode argument and separate wrappers, delta | +134 | +134 | +134 | +134 |

Every compared board kept its baseline global SRAM and 256-byte internal recovery padding. The RF2000v2 direct-split bootloader gap was 266 bytes. Each result comes from a clean local checkout, the same pinned AVR GCC 7.3.0 distribution, the pinned bootloader fixture, build date epoch 1796393062 and the branch's four-board native recovery builder using 16 LTO partitions. Raw Flash was compared before layout padding and checked against the final image minus its padding.

The direct split retains the original admission check after draining outstanding movement. A shared reference-only method returns refused, failed or referenced. The normal wrapper activates compensation after success. Both wrappers report position with the panel guard held. The explicit-ownership implementation shares its transaction wrapper and carries a scan ownership argument. Its scan-only entry also rejects calls without an active dispatching scan. An earlier prototype without the latter strict entry check measured +20/+22/+22/+20 and is included for traceability. The single-check change removes just the outer activation skip. A scan still enters the short atomic activation helper and leaves compensation disabled. The post-drain admission check and the contact-to-lift checks remain in every comparison.

[Measurements and reproduction inputs](measurements.zip) (SHA256 `fa10480a8b5364253be57fc667801a4c89dcfc5bad3f6dac40cc452a2948b2c2`). The ZIP contains independently applicable firmware diffs against 82bc9a4e, per-board native summaries, linked sections and verification logs, pre-padding probe statistics, the aggregate table and the test adapters used for the split implementations. To reproduce the resource comparison, build the base or the respective patched tree in a clean local commit, fix the compiler date to the epoch above, then use the pinned native job's board, toolchain and fixture settings. The measured production code, toolchain, linker settings and four board configurations determine the comparison. The input date and link settings are identical across variants.

The direct and strict splits passed the adapted real-source G28 host replay for single and dual extruder configurations and both scan host replays. The existing G28 replay passed unchanged for the single-check change. The scan fixtures cover the scan caller contracts with a simulated homing boundary. The original host suite's source extraction expects the old function shape. These measurements establish Flash and global SRAM for these exact alternatives. Full joint timing, stack and hosted integration qualification remain with the implementation owners.
