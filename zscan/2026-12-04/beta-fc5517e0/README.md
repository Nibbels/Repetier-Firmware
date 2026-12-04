# zScan cooperative candidate — retained failed qualification

Candidate `fc5517e0cb3985889b7158346133e6713cd7b1a2`, tested merge
`9dab26e8c8531e38b1acac39a26a30e1947760b1`, target parent
`18f79ad84a78be750eadb2295366026fb4eeb90d`. This package retains actual
Canonical #1845 and Native #281 failure artifacts. Supplemental #801 passed.

The requested host tests passed; all four recovery-image builds failed their
resource requirements. RF1000 cannot place the required whole LTO partitions
with both256-byte margins. The other three raw images already exceed the
boot boundary. Subsequent linked, CMake and canonical/native pair gates were
skipped, not passed. No hardware execution or release qualification.

| Board | Raw Flash B | Globals B | Minimum further saving B |
| --- | ---: | ---: | ---: |
| RF1000 | 253596 | 6090 | 156 |
| RF2000 | 259990 | 6054 | 6550 |
| RF2000v2 | 259994 | 6172 | 6554 |
| RF2000-X44 | 255918 | 6069 | 2478 |

The Arduino and native map sections agree exactly. Minimum savings assume
a hole-free placement before both reserved256-byte margins; actual recovery
partition placement can require more. The limits and compiler flags remain
unchanged. See manifest.json for every original artifact/member hash, source
identity, workflow/job ID and resource section. These are failed probes, not
deployable firmware files.

[PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128) remains draft.
The complete implementation/fit/caller/UI resource handover is on the task
branch under docs/z-offset. Integration belongs to the sole Task0032/0039
production owner.
