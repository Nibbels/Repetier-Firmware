# Task0032/0039 — CMP and LTO integration evidence, next transition window

Source `889de770d9d6ed5323c1aec9db3d9f7f94dab8a0`.
[Canonical #1715](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46826862869),
[Native #151](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46826862860),
[Supplemental #671](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46826862866)
completed success. Canonical original 15577549796 SHA256
`58491058fb4a3155b2b74748a63e625aadb29cda96e8ad5c485562e3ff8f0eb1`;
native original 15579077957 SHA256
`5f8e6f6a870de6e29ba6eba0b7a89f237252580664527914d658c834ee16d332`.
Independently checked archive CRCs, original hashes, exact summary SHA and
empty failures, 24+16 member hashes, pair canonical digest and exact SHA.
Both recovery margins remain mandatory.

| Board | Flash | SRAM | Padding | Boot margin |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 244044 | 5775 | 256 | 9908 |
| RF2000 | 250422 | 5739 | 256 | 3530 |
| RF2000v2 | 250426 | 5857 | 256 | 3526 |
| RF2000-X44 | 246364 | 5754 | 258 | 7588 |

CMP cost relative to qualified LTO-only #1714: +36/+36/+36/+38 Flash,
-1 SRAM each; no additional production owner or alternate execution.
[LTO integration archive](https://github.com/Nibbels/Repetier-Firmware/blob/fac849a1f9843c8c5c91227d6398c675a3161dac/task0032/2026-12-01/push-evidence-1714/manifest.json).
[Owner-authorized integration and exact candidate evidence](https://github.com/Nibbels/Repetier-Firmware/pull/117#issuecomment-7337371068).
Only the selected LTO build script and functional/active CMP replay files
were imported. No extra RF header cleanup or research workflow.

## Transition-window refinement (test/report only)

The earlier whole-chain bound of 2*Nsegments transition vectors in
every window is safe but expensive. Cluster retirement of entry i and
activation of i+1 at their common boundary. First and final boundary
weight one, inner boundaries weight at most two (a continuous join
combines them). For intervening segment n, at least the first through
penultimate primary anchors occur between the end of one boundary
cluster and start of the next. Credit only max(0,n-2)*P between
clusters. A final slot may itself be the retirement vector; do not
credit its anchor. Singleton/2-slot cases deliberately get no separation.
For a half-open window the sum of all intervening lower gaps between
intersecting boundary clusters must be strictly less than the window.
Maximize the sum of weights over such contiguous cluster runs, allowing
a window to overlap even the gap between separate retirement/activation
vectors. This overcounts rather than presupposing a particular join path.
Runtime and storage depend on segment count (at most 24), not primary
step count. The same count tightens transition-associated lead bounds
and the linked disjoint-class cost charge. All existing linked observed
window assertions remain; add deterministic synthetic half-open interval
tests (15003 cases). On 3x192 slots at 5000 primary/s the transition
count for 160000 clocks drops from 6 to 2. Singleton chains retain the
whole-chain bound. Other Timer1 arrivals, global foreground demand,
physical lag and complete admission remain unproved. FLASH FORBIDDEN.
