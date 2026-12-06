# Owner-requested constant ownership cleanup

## Current handover (2026-12-06)

1. **Goal / acceptance:** remove dead Printer status masks and accessors; move the seven live masks into their owning class without changing types, values, state representation, or behavior. Shorten the comment-only Arduino entry. Audit driver and calibration constants separately.
2. **Qualified reference:** integration owner retains its independently qualified reference; this candidate starts from `ed81e5e73e9a77fd65aa1a2dd0cd6014b5689959`. This candidate has no linked qualification yet.
3. **Secured source changes:** complete review of all 176 C/C++/sketch files in Repetier at the reference. The manual move, large-machine and animation masks and their seven accessors have no consumers outside their own dead chains. The seven surviving masks keep their original int values. XY bits and tool-homing recovery remain in flag3; ZMotion::homed_ remains the sole Z reference with its existing interrupt-protected invalidation. Do not duplicate it. Printer.cpp changes one identifier; TemperatureControl.cpp changes two identifiers. Refill-arrival pin is rebound only after comparing the full Printer.cpp change and validating its prior digest. No linked timing reuse. Arduino sketch is still comment-only, with license and attribution.
4. **Next:** review further constant placement and run the canonical, native/pair and supplemental PR checks. Integrate only through the sole Task0032 owner after synchronization with the existing #150/#151 lanes. No hardware/flash/release authorization.

The g28 and temperature-control source-extraction replays use the real class-owned mask declarations; the frozen values remain independently checked in task0041-constants.py. UI numbers uses an equivalent X-only homing fixture without exposing production internals. No state bit renumbering or SRAM packing is intended.
