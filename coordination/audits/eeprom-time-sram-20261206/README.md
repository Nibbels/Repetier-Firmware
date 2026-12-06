# EEPROM, time and linked SRAM cleanup (2026-12-06)

## Current resumption

1. **Goal / remaining acceptance:** owner requests remove unused EEPROM constants, place live internal constants in the owning class/namespace, review time arithmetic and identify immutable linked SRAM data that can be removed or moved to Flash. Preserve external EEPROM addresses/format, all thermal/scan safety and actual four-board timing.
2. **Qualified reference:** `ba28dac1f1fbeb76ecb0e413a89194fd7f4b1423` (merge #154, exact main #2057/#493/#1013 green); [canonical artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47701183444/artifacts/16009827522).
3. **Secured:** temporary read-only inventory workflow, reproducible ELF section/symbol inventory script. #155 and #156 already active, #151 remains staged; sole Task0032/0039 owns integration. No duplicate firmware build or competing direct main writes.
4. **Next:** use actual current branch grep and linked object inventory to classify every target, prepare small scoped changes plus focused regression, remove temporary workflow before PR. No hardware/flash/release authorization.
