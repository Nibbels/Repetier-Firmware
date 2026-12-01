# Task0040 restoration record — targeted Task0032 Flash text changes

Owner authorization in TASKS.md (771185b1): shorten noncritical explanatory verbosity only as needed for qualified performance. Parent 025668b985a4114066e8d48f97f652b6c2e921f6. These are human-readable labels/status messages, not numeric settings, commands, EPR record prefixes, values, units, safety warnings, actionable procedures, or LCD placeholders. No language-wide cleanup. Exact previous content is retained by the parent SHA. Restore/review in Task0040 after the final resource comparison. Nominal ASCII literal reduction 300 bytes; actual linked delta must be measured, including dead strings, pooling and LTO.

| File | Old literal | New literal | Source bytes saved |
|---|---|---|---:|
| Communication.cpp | Configuration stored to EEPROM. | Settings saved to EEPROM. | 6 |
| Communication.cpp | Configuration loaded from EEPROM. | Settings loaded from EEPROM. | 5 |
| Communication.cpp | Configuration reset to defaults. | Settings reset to defaults. | 5 |
| Communication.cpp | Protocol version changed, upgrading | Protocol changed; upgrading | 8 |
| Communication.cpp | X-axis resolution [steps/mm] | X resolution [steps/mm] | 5 |
| Communication.cpp | X-axis max. feedrate [mm/s] | X max feed [mm/s] | 10 |
| Communication.cpp | X-axis homing feedrate [mm/s] | X homing feed [mm/s] | 9 |
| Communication.cpp | X-axis acceleration [mm/s^2] | X acceleration [mm/s^2] | 5 |
| Communication.cpp | X-axis travel acceleration [mm/s^2] | X travel accel [mm/s^2] | 12 |
| Communication.cpp | Y-axis resolution [steps/mm] | Y resolution [steps/mm] | 5 |
| Communication.cpp | Y-axis max. feedrate [mm/s] | Y max feed [mm/s] | 10 |
| Communication.cpp | Y-axis homing feedrate [mm/s] | Y homing feed [mm/s] | 9 |
| Communication.cpp | Y-axis acceleration [mm/s^2] | Y acceleration [mm/s^2] | 5 |
| Communication.cpp | Y-axis travel acceleration [mm/s^2] | Y travel accel [mm/s^2] | 12 |
| Communication.cpp | Z-axis resolution [steps/mm] | Z resolution [steps/mm] | 5 |
| Communication.cpp | Z-axis max. feedrate [mm/s] | Z max feed [mm/s] | 10 |
| Communication.cpp | Z-axis homing feedrate [mm/s] | Z homing feed [mm/s] | 9 |
| Communication.cpp | Z-axis acceleration [mm/s^2] | Z acceleration [mm/s^2] | 5 |
| Communication.cpp | Z-axis travel acceleration [mm/s^2] | Z travel accel [mm/s^2] | 12 |
| Communication.cpp | X max print length [mm] | X max print [mm] | 7 |
| Communication.cpp | Max. inactive time [ms 0=off] | Idle timeout [ms 0=off] | 6 |
| Communication.cpp | Stop stepper after inactivity [ms 0=off] | Stepper idle timeout [ms 0=off] | 9 |
| Communication.cpp | Extruder cooler speed [0-255] | E cooler speed [0-255] | 7 |
| Communication.cpp | X pos Z-Offset-Scan [col] | Z-Offset-Scan X [col] | 4 |
| Communication.cpp | Y pos Z-Offset-Scan [row] | Z-Offset-Scan Y [row] | 4 |
| Communication.cpp | Z-Scan start elevation [mm] | Z-Scan start lift [mm] | 5 |
| Communication.cpp | X Stepper current [2A=126] | X motor current [2A=126] | 2 |
| Communication.cpp | Y Stepper current [2A=126] | Y motor current [2A=126] | 2 |
| Communication.cpp | Z Stepper current [2A=126] | Z motor current [2A=126] | 2 |
| Communication.cpp | E0 Stepper current [2A=126] | E0 motor current [2A=126] | 2 |
| Communication.cpp | E1 Stepper current [2A/126] | E1 motor current [2A/126] | 2 |
| Communication.cpp | 24V-Port X42 default [0=off 1=on] | 24V X42 default [0=off 1=on] | 5 |
| Communication.cpp | 24V-Port X44 default [0=off 1=on] | 24V X44 default [0=off 1=on] | 5 |
| Communication.cpp | 24V-Port X45/board fan default [0=off 1=on] | 24V X45/board fan default [0=off 1=on] | 5 |
| Communication.cpp | 24V-Port X19/case light default [0=off 1=on] | 24V X19/case light default [0=off 1=on] | 5 |
| Communication.cpp | Bed max PWM power [0-255] | Bed PWM max [0-255] | 6 |
| Communication.cpp | max PWM power [0-255] | PWM max [0-255] | 6 |
| BedMatrixCommands.h | M3902: -Z Bett hoch/Abstand kleiner; +Z Bett runter/Abstand groesser. | M3902: -Z Bett hoch (Abstand kleiner); +Z umgekehrt. | 17 |
| BedMatrixCommands.h | M3902: Z=0 Abstand bleibt; Offset in Matrix, dann Offset=0. | M3902: Z=0 Abstand gleich; Offset in Matrix, dann 0. | 7 |
| GCodeThermal.cpp | 24V X42 FET1-output = off | 24V X42 FET1 = off | 7 |
| GCodeThermal.cpp | 24V X42 FET1-output = on | 24V X42 FET1 = on | 7 |
| GCodeThermal.cpp | 24V X44 FET2-output = off | 24V X44 FET2 = off | 7 |
| GCodeThermal.cpp | 24V X44 FET2-output = on | 24V X44 FET2 = on | 7 |
| GCodeThermal.cpp | 24V X45/BoardFan FET3-output = off | 24V X45/BoardFan FET3 = off | 7 |
| GCodeThermal.cpp | 24V X45/BoardFan FET3-output = on | 24V X45/BoardFan FET3 = on | 7 |
| ZScrewAdjustment.cpp | Kalt starten, frisch aufgeheizt einstellen. | Kalt starten, frisch erhitzt einstellen. | 3 |

## Second bounded pass after #1654

Parent f2cc2f5a28f5812b45a5581f3966090ef75d0f8b. #1654 host tests pass; raw dual-tool size 253470..253494 B exceeds the combined two 256 B margins (maximum unpadded 253440 B). These additional human-readable literals save 114 nominal bytes. Exact runtime/link delta not yet measured. This pass is combined with the exact upper-root arithmetic shortening, not a change to the recovery layout or any safety limit.

| File | Old literal | New literal | Source bytes saved |
|---|---|---|---:|
| Communication.cpp | X resolution [steps/mm] | X [steps/mm] | 11 |
| Communication.cpp | X acceleration [mm/s^2] | X accel [mm/s^2] | 7 |
| Communication.cpp | Y resolution [steps/mm] | Y [steps/mm] | 11 |
| Communication.cpp | Y acceleration [mm/s^2] | Y accel [mm/s^2] | 7 |
| Communication.cpp | Z resolution [steps/mm] | Z [steps/mm] | 11 |
| Communication.cpp | Z acceleration [mm/s^2] | Z accel [mm/s^2] | 7 |
| Communication.cpp | resolution [steps/mm] | [steps/mm] | 11 |
| Communication.cpp | acceleration [mm/s^2] | accel [mm/s^2] | 7 |
| Communication.cpp | Auto-Matrix-Leveling @X: | Auto matrix leveling X: | 1 |
| Communication.cpp | Settings saved to EEPROM. | EEPROM settings saved. | 3 |
| Communication.cpp | Settings loaded from EEPROM. | EEPROM settings loaded. | 5 |
| ZOffsetScan.cpp | Loading zMatrix from EEPROM | Loading zMatrix (EEPROM) | 3 |
| ZOffsetScan.cpp | Reusing existing zMatrix | Reusing zMatrix | 9 |
| ZOffsetScan.cpp | Approaching HeatBed | Approaching bed | 4 |
| ZOffsetScan.cpp | M3901: Use M3900 for Auto-Matrix-Leveling! | M3901: use M3900 for auto matrix leveling! | 0 |
| BedMatrixCommands.h | M3902: scan in progress | M3902: scan active | 5 |
| BedMatrixCommands.h | M3902: manual offset -> matrix | M3902: manual offset -> matrix | 0 |
| GCodeThermal.cpp | 24V X42 FET1 = off | 24V X42 FET1 off | 2 |
| GCodeThermal.cpp | 24V X42 FET1 = on | 24V X42 FET1 on | 2 |
| GCodeThermal.cpp | 24V X44 FET2 = off | 24V X44 FET2 off | 2 |
| GCodeThermal.cpp | 24V X44 FET2 = on | 24V X44 FET2 on | 2 |
| GCodeThermal.cpp | 24V X45/BoardFan FET3 = off | 24V X45/BoardFan FET3 off | 2 |
| GCodeThermal.cpp | 24V X45/BoardFan FET3 = on | 24V X45/BoardFan FET3 on | 2 |
