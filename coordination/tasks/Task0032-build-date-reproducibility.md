# Native/CMake midnight reproducibility

Exact integration `6d1dc21b2eaaf3682d201777a5a12addadc2609b`: Native #215
([run](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46999353100))
failed the exact RF1000 standalone-vs-CMake HEX comparison; CMake itself built.
Its original artifact 15669460725 SHA256
790df4107387a02ee7faf979e23308ea3168c9e9030e193a07d9e2e76328f48b
has empty standalone failures. Compare to fully green Native #208, artifact
15666889871 SHA256
6781d59502127a32b3d2baeeff856a6eefc5f5faf6d61d6d870120fe1831b06a.
Both outer hashes, CRCs and all 16 ELF/map/image member hashes checked.
The RF1000/RF2000/RF2000v2 native HEX images are byte-identical.
X44 differs at exactly one decoded HEX byte 0x1bbc: ASCII 2 -> 3.
Disassembly and source identify `Communication.cpp`'s M115
`COMPILED:` `__DATE__` string (Dec 2 -> Dec 3); symbols identical.
The #215 CMake side of the failed comparison was not retained, so the
same date diagnosis there is a strong inference from the midnight
crossing, not a byte-level comparison of the missing CMake image.

Pin GCC SOURCE_DATE_EPOCH to the exact checked-out commit's committer
timestamp and TZ=UTC in both canonical and native jobs, before all builds
(including CMake children). The existing M115 field, same-SHA pair and
literal HEX equality checks remain intact. CI `COMPILED` now denotes
the reproducible source timestamp rather than runner wall-clock build
date; local non-CI builds still use their compiler environment. Verify
actual pinned GCC behavior on the new exact image; do not claim
qualification from the prior date-only comparison. No source/clock/
compiler-version or runtime changes; FLASH FORBIDDEN.
