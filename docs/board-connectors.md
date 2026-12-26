# RFx000 board connectors and retrofits

[Pins.h](../Repetier/Pins.h) defines one canonical name for each physical signal in a selected board profile, including free retrofit connections. Additional connector labels sharing that signal are documented rather than defined as GPIO aliases. Fixed motor signals use their functional names; interchangeable switched outputs and ADC channels use the board connector name. Optional cooler assignments select those identities rather than define additional physical pins. RF2000 and RF2000v2 use the same firmware pin map and share [RF2000.h](../Repetier/RF2000.h). `MOTHERBOARD` still selects the model defaults and identifies the machine.

## Supported build profiles and hardware exceptions

The build matrix is defined by [task0003-baseline.py](../tools/task0003-baseline.py), the same profiles used by the native route. Check [RF1000.h](../Repetier/RF1000.h), [RF2000.h](../Repetier/RF2000.h), [Pins.h](../Repetier/Pins.h) and [Ui.h](../Repetier/Ui.h); the following are firmware defaults, not measured travel or all possible retrofits.

| Build | Tools | LCD | Z-max switch / default Z travel | External 0x51 identity |
|---|---:|---|---|---|
| RF1000 | 1 | 16 × 4 | absent / 195 mm | absent |
| RF2000 | 2 | 20 × 4 | X36 / 200 mm | present |
| RF2000v2 | 2 | 20 × 4 | X36 / 185 mm | present |
| RF2000-X44 | 1 | 20 × 4 | X36 / 200 mm | present; RF2000 identity |

All have external 0x50 for mesh storage and DMS 0x49. The historical build name `RF2000-X44` now selects the shared single-hotend RF2000 configuration. The operator assigns cooling in the Ports menu. [RF.cpp hardwareTypeMatches](../Repetier/RF.cpp) treats absent 0x51 as expected on RF1000 and a mismatch on RF2000 family, and maintains the family identity word. This is not a physical board revision detector or proof of wiring; do not erase identity or repurpose connector definitions. The RF2000v2 firmware Z default is 185 mm, distinct from physical switch travel; EEPROM can affect configured limits. Preserve model-specific homing, switch and heater routing. All stock LCDs have four rows, as mandated in [AGENTS.md](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/AGENTS.md#2-current-priorities-and-invariant-safety-rules); no 16×2 fallback.

The earlier four builds including the dedicated X44 configuration were checked on the exact [#117 candidate evidence](native-avr.md#exact-combined-candidate-evidence-2026-12-01). `WATCHDOG_PIN` is 37 on RF1000 and 29 on the RF2000 family; the RF2000 drawing/PA7 discrepancy is not resolved by the pin definition. Physical acceptance, including WDI routing and reset bias, remains open ([heater safety](heater-safety.md)).

## Switched outputs

The numbers below are firmware digital pin numbers. Connector contact numbers and wiring are in the drawings.

| Connector | RF1000 | RF2000 and RF2000v2 | Firmware role |
| --- | --- | --- | --- |
| X19 / OUT1 | `X19_PIN = 25` | `X19_PIN = 25` | Independent accessory, Off / Auto / On, default Off. On the water-cooled printer the pump is here. |
| X24 / OUT2 | `X24_PIN = 27` | `X24_PIN = 27` | Part cooling via `M106` / `M107`. On RF1000 the optional X20 connector shares OUT2; use `X24_PIN` for either terminal. |
| X42 / OUT3 | — | `X42_PIN = 33` (OUT3 / FET1) | `M3300 P1 S0` / `S1` and the menu, or an assigned automatic hotend cooler. |
| X44 / OUT4 | — | `X44_PIN = 32` (OUT4 / FET2) | `M3300 P2 S0` / `S1` and the menu, or an assigned automatic hotend cooler. |
| X45 / OUT5 | — | `X45_PIN = 58` (OUT5 / FET3) | Case fan, Off / Auto / On, default Auto. A latched thermal fault forces it on. |
| X43 | — | `X43_R_PIN = 6`, `X43_G_PIN = 7`, `X43_B_PIN = 8` | RGB lighting via Light and `M355`. Independent of X19. |
| X4 / HZ1 and X8 / HZ2 | `X4_PIN = 10`, `X8_PIN = 9` | Same | Heater circuits for T0 and T1. The active second heater depends on `NUM_EXTRUDER`. |
| X10 / HZ3 | `X10_PIN = 8` | `X10_PIN = 91` | Shared with the bed heater control signal. X10 is optional in the RF1000 drawing. |

**Configuration > Ports** saves a separate Off / Auto / On preference for each available X19, X42, X44 and X45. Only X45 defaults to Auto. These are switched outputs. The shared foreground service adds no PWM channel. For custom builds that explicitly assign a dedicated heatsink cooler, its pin is reserved and absent from the general port list.

[Auto](../Repetier/CaseFan.cpp) runs when any enabled hotend or the bed measures **above 50 °C**, or any stepper driver is awake, including wake-up and holding torque. A queued move alone does not count. Exactly 50 °C with fresh readings, no hotter sensor and all motors asleep permits Auto to turn off. An unavailable or stale measurement from an enabled sensor requests cooling. Only X45 overrides an explicit Off on a latched thermal fault.

X39 is the RF2000 family's **230V** entry. It uses `OUTPUT_230V_PIN` and `M3301`, starts Off and has no saved state or Auto mode. X43 lighting and X24 part cooling are independent. See [settings](eeprom-zones.md#saved-port-modes), [panel controls](operator-menu.md#extruder-and-configuration) and [host commands](gcodes.md#retired-x45-controls).

**Optional dedicated coolers.** The `HotendCoolers` namespace controls every pin assigned to an automatic hotend cooler. A hotend requests its configured speed when its target or measured temperature reaches the cooling threshold, or while that hotend is autotuning. A failed conversion, a sensor change or a reading older than 150 ms requests full duty until a valid conversion arrives. Two hotends wired to one pin use the higher current request; one physical PWM writer owns the output. `X45_IS_CASE_FAN` describes the X45 owner, not another GPIO. ADC channel numbers are distinct from digital pin numbers; for this Mega map channel n is digital pin 54+n. A latched thermal fault requests full duty on every assigned cooler and retains it when the heater targets clear. The PWM interrupt samples each physical output once per frame.

## Sensor and expansion connections

- X5, X6 and X9 use ADC channels 13, 14 and 15. X35 on the RF2000 family uses ADC channel 12 (`X35_ADC_CHANNEL`). The M105 temperature report gives this optional sensor's reading in its chamber field with one decimal place.
- The RF1000 X25 optional I/O header and the RF2000 family X33 and X34 expansion headers have `RESERVE_*` definitions in `Pins.h`. The comments identify the connector contacts. On the RF1000 board, X25 also exposes signals shared with the watchdog and bed heater. On the RF2000 family, X34 carries the existing I²C bus for the DMS and board EEPROMs.
- The RF1000 uses X13, X14 and X15 for X-min, Y-min and Z-min. The RF2000 family adds X36 for Z-max. The installed switches use active-low inputs with pull-ups.
- X21 is the stock four-line character LCD connector. The stock LCD wiring ties R/W low, so firmware writes use the existing 320 μs delay.

### Temperature sensor IDs

The sensor ID selects the ADC-to-temperature conversion. Set the hotend sensor defaults with `EXT0_TEMPSENSOR_TYPE` and `EXT1_TEMPSENSOR_TYPE` in [Configuration.h](../Repetier/Configuration.h). The hotend profile independently sets the temperature limit and factory PID values.

| ID | Conversion | Sensor |
| --- | --- | --- |
| `1` | NTC | EPCOS B57560G0107F000, shown as Pico/RepRap on the LCD |
| `2` | NTC | 200 kΩ thermistor |
| `3` | NTC | EPCOS G550, 100 kΩ, used in the Conrad Renkforce V2 hotend and listed as the Mendel Parts thermistor |
| `4` | NTC | 10 kΩ thermistor |
| `8` | NTC | ATC Semitec 104-GT2 for E3D hotends, with a 300 °C entry in the calibration table |
| `9` | NTC | Honeywell 135-104LAG-J01, 100 kΩ |
| `10` | NTC | Vishay NTCS0603E3104FXT, 100 kΩ, 0603 SMD, 4.7 kΩ pull-up |
| `11` | NTC | GE Sensing AL03006-58.2K-97-G1, 100 kΩ, 4.7 kΩ pull-up |
| `12` | NTC | RS 198-961, 100 kΩ, 4.7 kΩ pull-up |
| `13` | NTC | 100 kΩ, 3950 K, Conrad V3 calibration table |
| `14` | NTC | 100 kΩ, 3950 K, alternate calibration table |
| `53` | Pt100 interface | E3D PT100 board with analog voltage output to the ADC |
| `60` | Thermocouple amplifier | AD8495, scaled at 5 mV/°C |
| `100` | Thermocouple amplifier | AD595, scaled at 10 mV/°C |

The RF1000 and RF2000 hotends default to `3`, and the RF2000v2 hotend defaults to `13`. The heated bed defaults to `3` on all three models. The RF2000 family's X35 input defaults to `14`.

The LCD offers `1`, `3`, `8` and `13` for hotends and `3` and `4` for the bed. For hotends and the bed, the other conversions can be selected through the build defaults or EEPROM. A configured EEPROM sensor value takes precedence at startup. [Conversion code](../Repetier/TemperatureSensors.cpp)

## RF2000 single-extruder example with an E3D V6 or Volcano

Use the same one-hotend `RF2000-X44` build on both machines. The two-hotend RF2000 target remains separate.

| Installed cooling | Configuration > Ports | Expected after startup and settings restore |
|---|---|---|
| Air, cold-end fan on X44 | X44 Auto | Follows the common Auto rule |
| Water, pump on X19 | X19 On | Runs continuously while the firmware drives the output |
| Case fan on X45 | X45 Auto | Factory selection on both machines |

Select X19 Auto only if intermittent operation is intended. **Before any heating, verify the selected port and physical cooling after a cold start.** The previous lighting byte and fixed PWM assignment are retired. Factory defaults leave X19 and X44 Off. During deliberate reset all four switched ports go low. Stored On cannot guarantee power through reset, boot or loss of supply. These tests cover firmware outputs. Wiring, current capacity and cooling effectiveness need separate checks.

Choose the [sensor ID](#temperature-sensor-ids) for the installed sensor. The shipped hotend profiles are defined in [Configuration.h](../Repetier/Configuration.h). Stored PID settings take precedence at boot.

The historical individual retrofit used a room-temperature threshold of 25 °C. The shared build uses the common default of 33 °C.

## Board references

- Conrad I851 CTC V2.1 main-board drawing for RF1000, sheets 1–2, supplied as `001197630-sp-01-en-HAUPTPLATINE_I851_CTC_V2_1_KOMPLETT.pdf`. [RF1000 schematic](https://asset.conrad.com/media10/add/160267/c1/-/en/001007508CD01/circuit-diagramm-1007508-renkforce-rf1000-3d-printer.pdf)
- Conrad I851 CTC V3.0 drawing for RF2000, sheets 1–2 and 6, supplied as `001395717-sp-01-en-RENKFORCE_3D_DRUCKER_RF2000.pdf`. The firmware numbers in the table follow the board mapping used by `fastio` and the RF profiles. [RF2000 schematic](https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf)
- Conrad RF2000v2 installation and conversion guide, main PCB wiring diagram, page 66. [RF2000v2 wiring diagram](https://www.manualslib.de/manual/488186/Renkforce-Rf2000-V2-1563101.html?page=66)


[Previous connector document](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/board-connectors.md) preserves the original connector table, sensor descriptions, retrofit and schematic references. The only functional-role correction is X43 (retain the physical definitions, not the retired RGB runtime); the sensor link now points to its actual owner. The LCD and EEPROM exceptions above are source-verified, not new physical measurements. The original drawing references remain unmodified; no schematic reinspection was performed for this documentation review.

### Source trace for RF2000 board facts

| Board and drawing | Verified fact and firmware relation | Evidence |
| --- | --- | --- |
| RF2000 I851 CTC V3.0, sheet 6 | X44 is OUT4. The firmware names it `X44_PIN` (digital number 32, AVR PC5). The retrofit profile can assign the cooler to this output. | [Conrad drawing](https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf#page=6) · [Pins.h](../Repetier/Pins.h) · [FastIO.h](../Repetier/FastIO.h) |
| RF2000 I851 CTC V3.0, sheet 1 | QZ1 is specified as 16 MHz. The core clock also depends on clock selection and `CLKPR`. | [Conrad drawing](https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf#page=1) · [ATmega2560 datasheet](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf#page=47) |
