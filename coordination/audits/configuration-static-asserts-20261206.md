# Compile-time configuration checks

1. **Acceptance.** Require the same valid and invalid configurations for Cartesian acceleration defaults, extruder count, required step pins and fan GPIO combinations. Compare the four linked firmware images with the base and verify the actual integration push.
2. **Base.** `3ae48fca2840e1dd7b30f5824fa358820f119447` (Task0032, #156). The concurrent DRV8711 channel ownership change in #155 already converts its channel-count guard.
3. **Candidate.** Six inclusive acceleration assertions and twelve typed integer settings. Convert ten other numeric guards in the board headers, Motion.cpp and Pins.h. Keep the existing macro-based board and pin selection. The M201/M202 replay now compiles 30 factory-configuration variants, covering both limits, an interior point and both just-outside values for each default. The Z-motion replay retains all pulse cases. The Task0041 test checks preprocessing independence of the typed settings.
4. **Next.** Qualify and merge through the Task0032 lane. The PR records the exact runs and linked comparisons.

The [first full run](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47706207775) built all four AVR variants. The refill-arrival replay rejected the old Motion.cpp digest. The reviewed diff replaces only the three leading pin checks. The rest of Motion.cpp is byte-identical. Rebind that single pin and rerun the replay and all linked checks.
