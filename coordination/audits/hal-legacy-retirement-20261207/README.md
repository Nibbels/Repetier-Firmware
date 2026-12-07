# HAL / Arduino legacy retirement — 2026-12-07

## Current resumption

1. **Goal / acceptance:** owner explicitly requests final HAL/Arduino compatibility cleanup and a separate DRV8711 owner API cleanup. Identify every live consumer of the requested names; retire unused ones, replace redundant aliases with actual fixed-width or flash-pointer types, preserve all I/O/timing, syntax and protocol. Do not edit the FastIO implementation or compete with active workers.
2. **Reference:** source faf937c0b67c0265d1869d4f7875e485f2779869, sole combined Task0032/0039 integration owner. Last fully qualified checkpoint from Task0032: 1ee8f676b13d082a2dbd16ae4648ff20ba68091c, exact #2132/#568/#1088 green. Current main is pipelined development, not release-qualified.
3. **Secured:** temporary consumer inventory on the exact source. No production changes yet.
4. **Next:** review live consumer inventory and maintained test/proof anchors; prepare both narrow PRs independently; remove temporary workflow from final trees. Require standard exact linked four-board canonical/native/CMake/pair/supplemental gates and hand off to 0032. No hardware/flash/release authorization.
