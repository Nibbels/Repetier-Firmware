# G-code wire masks — Task0032/0041 owner-requested candidate

## Current checkpoint
- Goal: one source for both wire words and decoded flags, without any change to accepted bytes, sizing, validation, M112/Resend semantics or storage.
- Base: `098b95d1238919071d9abb8734904c4ddfa607c9`. Separate review branch; Task0032/0039 remains sole production integration owner.
- Prepared: named masks in GCodeFields.h, all direct users in GCode, GCodeInput, BinaryFrame, ResendEnvelope and BedMeshCommands migrated. Independent historical-mask and exhaustive sizing checks added to serial-protocol binary scenario. ACK/frame source proof rebinds exactly changed spans and pins the new definitions. No hardware test or flash.
- Next: canonical, native/CMake/pair and supplemental PR checks; inspect all four linked resource and timing results, synchronize with current integration head, hand off to Task0032. No qualification claim yet.

Keep separate the framing marker, reserved primary bits, the second-word reserved mask and decoded-only format-error flag. Sizing still counts all sixteen extension bits and clipped text, while decoding rejects reserved extensions. Byte-wise emergency preview and frame completion use compile-time low/high byte masks, not a new runtime word load. V1 and V2 still supported as before. No change to admission policy or checksum, field widths or object layout.

Independent test checks primary values, all extension bits, combined masks, all 65536 primary flag combinations at four text lengths and all 65536 second-word combinations. Existing ASCII/binary, resend, text/extension and emergency-priority tests remain unchanged. Literal raw bytes in test oracles intentionally remain independent of production masks.

Changed ACK/frame source pins (old digests verified against the base):
- Repetier/BinaryFrame.h: `namespace BinaryFrame {` — `ab755c2c5dae94b6c3aa04737c87fdefb9f99e1fc5e9625af053ea9dc7beff31` → `5b31575e30ed0ebcbefcb059945cd3f9b12e637b109710279a00cde87ed66c25`
- Repetier/ResendEnvelope.h: `    static ResendEnvelope binary(` — `d130586c9d6dc955881e7dd2ed61e4023454cfc06a1ba3d53c593073c8e7ca3a` → `ff7e352268a53a0cb9ef0579bb549a789e2b7848837a9f552db33aca37773203`
- Repetier/GCodeInput.cpp: `struct ReceiveFrame {` — `c635da55f890e17e354fc8d8571579b221ce72de193d7c75a5da6e219032d6a3` → `9f2d69a552beaebafa2b7687af17e8a86d52fa4324af11c3cb29c7646a62c51d`
- Repetier/GCodeInput.cpp: `enum class LineOrder` — `777f0668b807826d91caecfff6174dc5ea7c1fca4106972e250a13d8bf36cbf6` → `939f6b9fece420039ef12d7ffd7feadb6c3380d61aac26599d2fca3e5de4e6d8`
