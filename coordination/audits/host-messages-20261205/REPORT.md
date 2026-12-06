# Host response audit M360 / M119 — 2026-12-05

**Status:** task-specific before/after response replay PASS (four canonical boards + RF1000-X19-cooler). Production fixes in 66bb5e20c5d974df627206fbca70b343c4291f26; integration remains Task0032's responsibility. Not a release or hardware test.

- Baseline: `acbca7e8a2a9438274995afefa1d8274ec37ad54`
- Replay-qualified PR head: `374835a86655ed6fc0fcdebb998efcfe2014acb5`; tested merge: `103885950210bec5b43e859e723c09c8e6cafa39`
- [PR #142](https://github.com/Nibbels/Repetier-Firmware/pull/142)
- [Successful before/after run #2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571899543/job/145836413094) — 60 scenarios (5 board configurations × 6 cases × original/corrected).
- [Full observed report and M119 transcript](replay-transcript.txt), extracted from job log; byte-exact CRLF assertions precede printing. Temporary workflow in history at `6226f0c6`, not shipped. Permanent `tests/host-messages.py` selected by canonical firmware CI.
- Initial canonical [#1967](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47570583038) built all four images but failed new host test because an EEPROM-only second-extruder string was extracted without its compile-time guard. Fixed test extraction in `374835a86655ed6fc0fcdebb998efcfe2014acb5`. Dedicated run #1 reproduced the error; #2 passed. Canonical #1975, simulation #931 and native #411 for the replay-qualified head still require final qualification; archive-only follow-up does not alter production/test sources. Check latest exact merge before integration.

## M360 — complete field comparison

Factory runtime settings; bed authorization revoked for this table (commissioned cases below). Observed values, arrow marks old → new. Each Config line and its order verified byte-for-byte, using actual Com formatting. Real board headers and derived jerk-floor code; live settings storage and hardware modeled, not a real EEPROM boot. ACK means receipt, not completion.

| Config field | RF1000 | RF2000 | RF2000v2 | RF2000-X44 |
|---|---:|---:|---:|---:|
| Baudrate | 250000 | 250000 | 250000 | 250000 |
| InputBuffer | 127 | 127 | 127 | 127 |
| NumExtruder | 1 | 2 | 2 | 1 |
| MixingExtruder | 0 | 0 | 0 | 0 |
| HeatedBed | 1 | 1 | 1 | 1 |
| Fan | 1 | 1 | 1 | 1 |
| Fan2 | 0 | 0 | 0 | 0 |
| LCD | 0 → 1 | 0 → 1 | 0 → 1 | 0 → 1 |
| SoftwarePowerSwitch | 0 | 0 | 0 | 0 |
| XHomeDir | -1 | -1 | -1 | -1 |
| YHomeDir | -1 | -1 | -1 | -1 |
| ZHomeDir | -1 | -1 | -1 | -1 |
| XHomePos | 0.00 | 0.00 | 0.00 | 0.00 |
| YHomePos | 0.00 | 0.00 | 0.00 | 0.00 |
| ZHomePos | 0.00 | 0.00 | 0.00 | 0.00 |
| SupportG10G11 | 0 | 0 | 0 | 0 |
| SupportLocalFilamentchange | 0 | 0 | 0 | 0 |
| CaseLights | 0 → 1 | 0 → 1 | 0 → 1 | 0 → 1 |
| EEPROM | 1 | 1 | 1 | 1 |
| PrintlineCache | 24 | 24 | 24 | 24 |
| JerkXY | 13.00 | 13.00 | 13.00 | 13.00 |
| JerkZ | 0.40 | 0.40 | 0.40 | 0.40 |
| KeepAliveInterval | 2000 | 2000 | 2000 | 2000 |
| XMin | 0 | 0 | 0 | 0 |
| YMin | 0 | 0 | 0 | 0 |
| ZMin | 0 | 0 | 0 | 0 |
| XMax | 245.00 | 180.00 | 170.00 | 230.00 |
| YMax | 245.00 | 245.00 | 290.00 | 245.00 |
| ZMax | 195.00 | 200.00 | 185.00 | 200.00 |
| XSize | 245.00 | 180.00 | 170.00 | 230.00 |
| YSize | 245.00 | 245.00 | 290.00 | 245.00 |
| ZSize | 195.00 | 200.00 | 185.00 | 200.00 |
| XPrintAccel | 1500.00 | 1500.00 | 1500.00 | 1500.00 |
| YPrintAccel | 1500.00 | 1500.00 | 1500.00 | 1500.00 |
| ZPrintAccel | 100.00 | 100.00 | 100.00 | 100.00 |
| XTravelAccel | 1500.00 | 1500.00 | 1500.00 | 1500.00 |
| YTravelAccel | 1500.00 | 1500.00 | 1500.00 | 1500.00 |
| ZTravelAccel | 100.00 | 100.00 | 100.00 | 100.00 |
| PrinterType | Cartesian | Cartesian | Cartesian | Cartesian |
| MaxBedTemp | 180 → 0 | 180 → 0 | 180 → 0 | 180 → 0 |
| Extr.1:Jerk | 12.00 | 12.00 | 12.00 | 12.00 |
| Extr.1:MaxSpeed | 25.00 | 25.00 | 25.00 | 25.00 |
| Extr.1:Acceleration | 6000.00 | 6000.00 | 6000.00 | 6000.00 |
| Extr.1:MaxTemp | 275 | 275 | 275 | 275 |
| Extr.2:Jerk | — | 12.00 | 12.00 | — |
| Extr.2:MaxSpeed | — | 25.00 | 25.00 | — |
| Extr.2:Acceleration | — | 6000.00 | 6000.00 | — |
| Extr.2:MaxTemp | — | 275 | 275 | — |

### Meaning and acceptance

- Upstream [Printer::showConfiguration](https://github.com/repetier/RepetierFirmware/blob/master/src/ArduinoAVR/Repetier/Printer.cpp): LCD describes controller presence, CaseLights available switching output, MaxBedTemp allowed target limit. All four boards have LCD (16×4 RF1000, otherwise 20×4); M117 supported, retired M3029 remains retired.
- CaseLights now uses the same Lighting::available() as M355. RF1000 X19 and RF2000-family X19/X43 available unless reassigned; X44 cooler leaves lighting available. Additional RF1000-X19-cooler test reports 0. No new pin or output ownership. Existing M355 bare-command toggle differs from upstream query behavior; separate host-compatibility follow-up, not changed here.
- MaxBedTemp reports TemperatureController::maximumTargetC(). Factory BedSafety authorization is 0; monitor fallback 120 is not authorization. Commissioned 120/150 °C gives 110/140 °C target. All four boards verify 180 → 0/110/140. No change to thermal admission, settings, or safety monitoring.
- HeatedBed:1 remains hardware presence, even when target permission 0. Extruder MaxTemp:275 matches active stock profile. Part fan via M106/M107 supported; electronics/hotend coolers not a second part fan. M80/M81, standard firmware retract and local filament-change capability absent; not a claim that all accessory controls absent. MixingExtruder:0, EEPROM:1 and Cartesian geometry correct.
- Buffer 127 usable RX capacity (128 minus sentinel), cache 24 MoveQueue capacity, keepalive 2000 ms. Negative homes / zero nominal origins; XYZ maxima equal configured print envelope, not extra physical carriage travel, nozzle offsets or Z overtravel. Acceleration, jerk, geometry and tool limits live getters. Derived Z jerk floor produces 0.40, not raw 0.30. Live-value case changes ZMax/ZSize to 123, XY jerk to 19, Y print acceleration to 800, first extruder speed to 31; exact output verified.
- No M360 timing claim; separate work remains with Task0032.

## M119 — observed responses

Known fixture inputs: X min active, soft X max inactive, Y min inactive, soft Y max active, Z min inactive, Z max active. Real endstop predicates and actual motion-wait body executed. Simulated periodic pump either clears both queue and CMP wait or publishes real PrintJob::beginStop braking state with both unsettled. No physical motion or full serial/periodic system simulation. In canceled case receipt ACK already sent; independent braking/stop completion messages outside captured window.

RF1000 settled (both source versions):

```text
ok 1
x_min:H soft_x_max:L y_min:L soft_y_max:H z_min:L soft_z_max:H 
```

RF2000, RF2000v2, X44 settled (both):

```text
ok 1
x_min:H soft_x_max:L y_min:L soft_y_max:H z_min:L z_max:H 
```

Original aborted wait: same report as settled on each board (incorrectly ignores false wait result). Corrected aborted wait on all four:

```text
ok 1
```

Endstop line includes one trailing space and CRLF, including RF1000 software Z-max label. Existing ACK and independent stop/cancel publication unchanged. No redundant error line: match other canceled waiting commands and keep stop reporting under existing owner. Replay verifies abort with motion unsettled, unchanged normal responses and no endstop report after canceled M119.

## Integration gate — Task0032 ownership

The replay-qualified merge's canonical #1975 ([log](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47571899553/job/145836493570)) built all four images, with exactly one host-suite failure: tests/task0032-refill-arrival.py. Native #411 built all four recovery variants and CMake variants, then its exact canonical/native comparison failed on the canonical summary's nonempty failures list; simulation #931 passed. Baseline push #1953/#389/#909 was green. The host-response replay itself passed in the full host suite as well as dedicated before/after CI.

Refill-arrival pins the entire Printer.cpp SHA256. Byte comparison of baseline versus candidate confirms that exactly the three M360 report lines (including their two comments) change, no motion code changes. Verified UTF-8 SHA256:
- previous Printer.cpp: fd093e84e0d2582ae83a04fa558fbe8a50f2ed49546c1e41e39da9eb88c5a784
- candidate Printer.cpp: e4b9d0bbbb766295a3a10baacce99bea052fa561812628126a1d43995f912947

The whole-file pin must be reviewed/transferred by the active Task0032 owner against the final combined source, not disabled or blindly updated by this worker. That is the remaining cross-scope blocker, not a failing M360/M119 behavior test. The actual linked-image resource/timing/pair gates remain required; no release authorization.

Archive-only head 7cd70ce178855703a7156ff11b93744c71710228 (same production and test inputs, temporary audit workflow removed):
- [RFx000 native AVR candidate #412](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47572384683): in_progress, not concluded.
- [RFx000 firmware #1976](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47572384631): in_progress, not concluded.
- [Task0032 simulation checks #932](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47572384717): completed, success.

## Handover

Only Printer.cpp report fields and GCodeSystem.cpp M119 return handling change production. No direct push to ai-firmware-review or hardware activity. Scope is content; no extra M355 protocol change or timing qualification. Task0032 integrates only after current exact-merge CI and resolves overlap with parallel work. Actual host UI interpretation, full EEPROM boot and physical USB/HW tests not claimed.
