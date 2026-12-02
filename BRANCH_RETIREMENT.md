# Branch retirement register — 2026-12-02

Status: SOURCE ARCHIVED; artifact retention pending. No branch deletion requested now.

All three exact heads are additional parents of this archive commit on archive/ci-evidence. This retains their complete Git histories without importing research workflows into production or replacing the archive tree.

| Branch | Exact head | Disposition |
|---|---|---|
| research/bedmesh-evidence-compare | `a018a9f19387ea4c2a04ac67d622dae9b921e1ce` | Retire after archive verification |
| research/bedmesh-linker-handover | `d624813217faf1085e98e9f5213ab9aed7954960` | Retire after archive verification |
| research/bedmesh-lto16-candidate | `e3b541ce7be896e6ba7ca469c4c8e86e79db94b9` | Retire after archive verification |

Integration verified at `9511b76fb43185a69f1bf06fc905465f3cabf59c`: LTO build script byte-identical to candidate; all 20 CMP functional/replay files byte-identical to candidate (comparison at 9511b76). Integration commits 3aac57d1 (LTO), 889de770 (CMP), push #1715/#151/#671 green; [archived integration evidence](task0032/2026-12-01/push-evidence-1715/manifest.json). No other production changes are needed from these branches. Research-only files remain historical, not production imports. PRs #122 and #123 should be closed as separately integrated, not merged.

[Research qualification report](https://github.com/Nibbels/Repetier-Firmware/blob/a018a9f19387ea4c2a04ac67d622dae9b921e1ce/research/bedmesh-qualification-20261202.md). [Original handover and research results](https://github.com/Nibbels/Repetier-Firmware/tree/d624813217faf1085e98e9f5213ab9aed7954960/research). Unique CI artifacts requested in [manifest input](requests/bedmesh-retirement.json). The final archive job will publish verified original ZIPs and a retirement status.

Owner will ask for PowerShell deletion later. Before giving any executable command recheck exact branch heads, archive ancestry, retained evidence, open PR dependencies and active ownership. Changed heads invalidate this clearance. Preserve archive/ci-evidence, ai-firmware-review, community_development and RF1000-Dual-DGLASS-Mod. FLASH FORBIDDEN.
