# Internal EEPROM settings and diagnostic history

## Current contract and ownership

Task0034 integrated the new settings owner in [#102](https://github.com/Nibbels/Repetier-Firmware/pull/102); this is not the former schema-3 experiment. The combined [#117](https://github.com/Nibbels/Repetier-Firmware/pull/117) introduced schema 4. The X24 simplification introduced schema 5. The current development layout uses **schema 6** with [one XY calibration](#shared-xy-calibration) and no legacy migration. The first install or an incompatible identity takes the fail-closed defaults/recommissioning path; an existing valid matching schema survives normal updates. Keep the lower legacy bank untouched. Historical raw-address M206 and third-party firmware can overwrite the upper bank; isolation is not hardware protection, and downgrade/upload EEPROM retention is not guaranteed. Re-upgrade may require recommissioning if physical calibration changed. See the [original owner decision and downgrade audit](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#evidence-and-capacity).

[Layout and field widths](../Repetier/EepromZoneLayout.h) are the authoritative physical inventory; [host field whitelist](../Repetier/EepromZoneHostFields.h) is the authoritative M205/M206 view, not an arbitrary address API. [Defaults](../Repetier/EepromZoneDefaults.h), [codec](../Repetier/EepromZoneCodec.h), [validation](../Repetier/EepromZoneValidation.h), [storage](../Repetier/EepromZoneStorage.h), [recovery](../Repetier/EepromZoneRecovery.h), [live publication](../Repetier/EepromZoneLive.cpp), and [runtime](../Repetier/EepromZoneRuntime.cpp) separate byte persistence, schema, recovery and live owners. The settings owner does not own hot-loop state or the heater lease.

| Internal range (inclusive) | Purpose |
|---|---|
| 0x0000–0x07FF | Legacy bank, not loaded by new settings owner |
| 0x0800–0x081F | Slot 00 admin/header |
| 0x0820–0x0A5F | Slots 01–18, fixed feature blocks |
| 0x0A60–0x0A7F | Retired slot 19, old lighting/accessories |
| 0x0A80–0x0ABF | Slots 20–21, part fan and system |
| 0x0AC0–0x0ADF | Retired slot 22 (usage); do not reuse |
| 0x0AE0–0x0AFF | Slot 23, Ports (logical ID 19) |
| 0x0B00–0x0BFF | Unallocated feature slots 24–31 |
| 0x0C00–0x0FFF | 1 KiB outside the settings bank. [Diagnostic history](#diagnostic-and-external-eeprom-boundaries) is external. |

ATmega2560 EEPROM is 4096 B. Settings slots are 32 B, address 0x0800 + 32 × physical slot. Feature offset 0–1 CRC16, offset 2 exact payload length, offset 3 onward at most 29 payload bytes. Slot 00 has magic/version/profile/header CRC16/master CRC32, intent and inverse, state and inverse, alerts and inverse. State values: Preparing 0x3C, Writing 0x5A, Clean 0xA5. Exact offsets and canonical values are in the layout source, not a duplicate manual field table.

| IDs | Function / payload length (B, in ID order) |
|---|---|
| 01–05 | Geometry 21, feedrates 24, jerk 8, acceleration 26, motor current 5 |
| 06–10 | E calibration 9 or 17, Wobble 7, hotend0 20, hotend1 20, bed PID 19 |
| 11–15 | Bed safety 1; preheat 8; manual Z 4; SenseOffset 7; pressure 12 |
| 16–21 | Scan 6, E0 motion 20, E1 motion 20, Ports 5, part fan 3, system 2 |

Fixed physical tool/driver placeholders remain canonical on single-tool images, not additional exposed host fields. Slot 04 retains a reserved packing word at 0x089B, not a live/host field; DblFq is retired. Schema 6 moved tool motion to slots 17 and 18. The [schema 5 record](https://github.com/Nibbels/Repetier-Firmware/blob/77348b4e93d1e8fd46a2ba9f1ceb4d8b45f5e89a/docs/eeprom-zones.md) describes the earlier reserved slot 18. Former RGB and baud payload addresses remain unused. X24 stores one carrier (0 = PDM; PWM dividers 1, 2, 3, 7) and two positive ordered raw endpoints. All three are local panel settings, absent from M205/M206. Legacy print usage is retired; no shadow counters or migration. Mains output stays off on boot and its on-state is not persisted. Preserve board-dependent defaults, WobbleFix and supported accessories. [Board connector exceptions](board-connectors.md).

## Integrity, transactions and admission

- Header and feature CRC16 (CCITT polynomial 0x1021, initial FFFF); master CRC32 (reflected IEEE polynomial 0xEDB88320, initial/final XOR FFFFFFFF). Feature CRC includes identity, ID, exact length and payload. The master covers identity and the ordered IDs/stored CRC16 values, **not payload bytes**. Recompute actual payload CRCs on load; a matching master cannot establish payload integrity, semantic validity or safety.
- Validate typed values and coupled fields before commit/application. Check existing affected data, durable Preparing before modifying intent, verified Writing before payload changes, verify changed bytes/CRC and master before Clean. No-op writes neither data nor metadata. Incomplete Writing makes intended blocks uncertain even if their CRCs match. Recovery persists alerts before replacing unresolved intent and cannot pass through a misleading Preparing state. Invalid complements are conservative failures. A CRC is not a proof against arbitrary corruption.
- Recovery uses durable ordinary-block alerts, explicit acknowledgment and conservative defaults; [Recovery policy](../Repetier/EepromZoneRecovery.h) resets all active settings on invalid header or at least two independently invalid blocks (invalid/semantic-invalid minus uncertain); otherwise repair invalid/uncertain blocks or inconsistent metadata. An interrupted write alone is not independent corruption. Geometry holds one XY resolution, one XY microstep mode, an independent Z resolution and three travel lengths. Z uses 16 microsteps. Geometry recovery, geometry edits and XY microstep edits invalidate external meshes before enabling use. An E microstep edit updates only ECalibration. A torn write or reset must result in the old/new complete settings or explicit inhibition, never silently accepted mixed settings. Bed safety is distinct from ordinary acknowledgment: an unknown cutoff never becomes permission to heat or silently raise a previous limit. [Runtime](../Repetier/EepromZoneRuntime.cpp) admits explicit cutoff 40–150 °C only in its safe idle/cold-target path; [BedTemperatureLimit](../Repetier/BedTemperatureLimit.h) admits no positive target while uncommissioned (0), limits the commissioned target to cutoff minus 10 °C and the setting to at most 150 °C. Cold uncommissioned monitoring defaults to 120 °C, not heat permission. Losing authorization does not increase a previously known lower monitoring threshold. Generic alert acknowledgment explicitly excludes BedSafety; only verified commissioning clears that alert. The thermal owner independently applies the grants. See [heater safety](heater-safety.md).
- Use fixed-width LE fields, semantic validation and verified coupled publication; keep motion, PID, pressure, scan and preheat live state with its owner. No EEPROM reads in the step ISR; queued SenseOffset activates the RAM snapshot. Retain immediate persistence for manual Z (including the 5 µm takeover), motor current and DMIN/DMAX live edit behavior. DMIN/DMAX alone are not new PID tuning identity or reason to stop otherwise valid heating; PIDMAX/sensor/gains have different implications. Volatile standby-current reduction is not normal persisted current. No storage I/O or waits under an IRQ mask; service thermal safety during storage waits. Do not add routine wear leveling or deferred saves without measured need and explicit durability policy.
- The heater PID power cap is a PWM byte. Active limits span 40–255. A stored zero disables that heater and carries no valid PID tune. The panel stops at 40 when decreasing active power; increasing a loaded zero selects 40. Changing power revokes the old tune and target. A cold, idle host edit can deliberately store zero.

## Host and operator entry points

M205 reports the supported inventory; M206 checks syntax, exact field address/type/width, board availability and live admission; it is not raw memory access. M502 explicitly restores configuration defaults under safe admission; M500/M501 and M503 alias are not current dispatched commands. The old bulk-save/load descriptions are historical. See [GCodeCommands.cpp](../Repetier/GCodeCommands.cpp), [GCodeSystem.cpp](../Repetier/GCodeSystem.cpp) and [runtime](../Repetier/EepromZoneRuntime.cpp). The LCD/panel and controller persistence helpers use the same validated storage owner. Do not expose metadata, retired or unsupported fields by reusing old IDs. Boot and full reset are not automatic thermal commissioning.

### Shared XY calibration

M205 reports **XY [steps/mm]** once. M206 accepts the common binary32 value at 0x0823 (2083). Both axes use 152.38 steps/mm at the factory setting of 32 microsteps. Their travel limits, speeds and accelerations remain independent. Changing XY microsteps rescales the common value once and validates it against both travels. Z and the extruder calibrations are independent.

**Two different EEPROM layouts.** [community_development](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/Eeprom.h#L29-L30) stored X and Y at 0x0003 and 0x0007 in the lower bank. The new settings service leaves that bank alone and imports neither value.

The [Geometry layout](../Repetier/EepromZoneFieldDefinitions.h) has 21 payload bytes at 0x0823–0x0837. Its 32-byte slot keeps three metadata bytes. Eight consecutive bytes at 0x0838–0x083F are free for future expansion. Geometry neither writes them nor includes them in its CRC.

| Field | Physical start | M205 / M206 P (float, T3) |
|---|---|---|
| Shared XY steps/mm | 0x0823 | 2083 |
| Shared XY microstep mode, one byte | 0x0827 | Internal only |
| Z steps/mm | 0x0828 | 2088 |
| X travel | 0x082C | 2092 |
| Y travel | 0x0830 | 2096 |
| Z travel | 0x0834 | 2100 |

The former Y float and its zero placeholder have both been removed. Putting the mode byte before Z keeps every retired public address out of the [host whitelist](../Repetier/EepromZoneHostFields.h). Refresh the host inventory with M205. M206 rejects the former Y, Z and travel addresses (2087, 2091, 2095, 2099 and 2103) for every wire type.

**Upgrade impact.** The [exact length check](../Repetier/EepromZoneStorage.h) rejects every previous 25-byte Geometry record, including the zero placeholder from PR #267. Schema 6 and the other block lengths remain unchanged. With only this block affected, startup restores factory XY and Z scales, all three travels and XY mode, revokes stored meshes and requests acknowledgment. Check these settings and rescan before relying on compensation. A second boot after acknowledgment keeps the valid new record. The general recovery rules above still apply if additional blocks are invalid. [Tests and resource comparison](task0044-xy-calibration.md)

### Saved port modes

Schema 6 keeps the logical block order. The new **Ports** record uses physical slot 23 with its own length and CRC. No legacy port data is read, written or migrated from slot 19. The [exact fields](../Repetier/EepromZoneFieldDefinitions.h) are consecutive bytes.

| Address | Field | Default for an available output | M206 |
|---|---|---|---|
| 0x0AE3 | X19 | Off | Available accessory only |
| 0x0AE4 | X42 | Off | Available accessory only |
| 0x0AE5 | X44 | Off | Available accessory only |
| 0x0AE6 | X45 | Auto | Read-only, use the panel |
| 0x0AE7 | X43 lighting | Board-specific RGB setting | RF2000 family only |

Modes use **0 = Off, 1 = On, 2 = Auto** for X19 through X45 in this table. Lighting has its own value domain. X39 has no field. Read M205 again after the update. A successful port edit applies only the addressed field. Reserved pins, retired addresses and invalid values are rejected. [Port tests](../tests/task0014-accessory-output.py)

**Upgrade.** An absent or invalid record follows normal recovery. A changed hardware profile, including removal of a dedicated cooler assignment, can restore all defaults. Check recovery notices, calibration, mesh validity and both cooling assignments before operation. The panel stores each selected mode. A latched thermal fault and the deliberate reset cutoff do not change the stored preference. [Startup and Auto behavior](board-connectors.md#switched-outputs)

### Stepper inactivity timeout (CU-002)

M84 S accepts whole seconds 0..3600; 0 disables the stepper inactivity timer. M84 without S retains its explicit motor shutdown path. The panel and M206 stepper idle timeout use the same maximum (3600000 ms); the M206 address/type and EEPROM field size are unchanged. Invalid M84/M206 values are rejected, not wrapped or silently applied. The former M3121 case-fan delay is retired; X45 Auto uses measured temperature.

Existing CRC-valid schema-5 records within the previous storage domain are not reclassified as corrupt just because the stepper timeout exceeds the new limit. The live owner and M205 report bound that stored preference to 3600000 ms; no EEPROM write or recovery alert occurs solely for the legacy value. Explicit valid edits replace the stored value. CRC/length errors and out-of-domain storage corruption still use the existing recovery policy. Do not silently clamp other System fields or reset the whole zone.

## Diagnostic and external EEPROM boundaries

The [diagnostic service](../Repetier/EepromZoneAvr.cpp) and [mesh storage](../Repetier/BedMeshStorage.h) share the external I²C EEPROM at device address 0x50. The following offsets are relative to that device.

| External 0x50 range (inclusive) | Purpose |
|---|---|
| 0x0000–0x3FFF | [Diagnostic ring](../Repetier/EventLogPage.h), 256 slots of one 64-byte page each. The current record uses 56 bytes per page. |
| 0x4000–0x7BFF | [Format-10 profiles](../Repetier/BedMeshProfile.h), 1,536 bytes each. Slot 0 holds the flat/off profile. Slots 1–9 hold measured meshes. |
| 0x7C00–0x7C3F | Dedicated [profile selector page](../Repetier/BedMeshProfileStore.h) |

[DiagnosticMedia](../Repetier/EventLogMedia.h) bounds each transfer to the diagnostic region. A single foreground service owns the ring. It must keep other users of the same EEPROM address pointer out during an active transfer. Capture thermal and scan failures without delaying fail-off or retreat. [M3950](../Repetier/DiagnosticHistory.h) reads history only. It has no authority over the active fault latch, admission or settings recovery. Reporting must remain bounded and must never wait on storage or serial under an interrupt mask. See the [page replay](../tests/cu066-page-transaction.py) and [integrated history replay](../tests/task0034-event-log-integrated.py).

[M3902 Z0](z-offset/scans-and-persistence.md#critical-transfer-operation-m3902-z0) updates the current profile header or saves and verifies a different destination before selecting it. It does not stage data in the diagnostic region. Geometry recovery invalidates stored profiles. The separate [board identity device](../Repetier/RF.cpp) at 0x51 is present on the RF2000 family and absent on RF1000. Never erase board identity during a settings reset.

## Qualification and historical records

[Host storage tests](../tests/eeprom-storage.py), [zone engine power-cut replay](../tests/eeprom-zones.cpp), [four-profile defaults](../tests/eeprom-zone-defaults.cpp), [thermal emergency EEPROM replay](../tests/thermal-emergency-eeprom.py), [Task0034](../coordination/tasks/Task0034.md). The exact combined build and test provenance is in [native AVR evidence](native-avr.md#exact-combined-candidate-evidence-2026-12-01); green canonical #1679 is not a new independent physical EEPROM, endurance or joint latency qualification. Keep interrupted repair, typed host rejection, live update, external mesh invalidation, no raised cutoff, bounded service and actual linked resource tests. End-to-end storage/service gaps and physical EEPROM retention remain to be qualified.

The previous document is immutable historical evidence; the following section mapping is intentional, not deletion of its information:

| Former section | Current authority / archive |
|---|---|
| Owner decision, evidence and capacity | Current contract above; [original legacy audit](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#evidence-and-capacity) |
| Compact layout and block 00 candidate | Current layout source; [original design and all slot/metadata tables](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#compact-32-byte-slot-layout-owner-refinement-2026-11-27) |
| Field inventory 01–22 (every old address, width and retired metadata) | Current layout/host whitelist; [complete historical inventory](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#field-level-address-inventory-block00-candidate), including [retired addresses](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#historical-metadata-and-retired-addresses) |
| Integrity; host/UI API/tests; handover | Current integrity/admission and host sections; [original integrity proposal](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#integrity-the-master-is-not-a-substitute-for-payload-verification), [API/test proposal](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#host--ui-api-and-tests), [handover](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#handover) |
| Write-frequency and latency audit | Current durability requirements; [pinned historical source/usage/endurance analysis](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#write-frequency-and-latency-audit-2026-11-27-pinned-1bbbaf2af44d1f51506261f59ad6df723afc5a0a); do not treat old counters or old M500/501 as current |
| Owner refinement and first implementation | [Original checkpoint](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#owner-refinement-and-first-implementation-checkpoint-2026-11-27); current storage/IRQ policy above |
| A70a, nested interruption/status pair | Current storage/recovery sources; [original engine and interruption evidence](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#a70a-executable-storage-candidate) and [nested interruption](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#a70a-follow-up-nested-interruption-and-status-pair) |
| A70b, step-queue isolation | Current defaults/codec and RAM snapshot; [historical factory provider](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#a70b-factory-block-provider-and-codec), [queue isolation](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#step-queue-isolation) |
| A71b and live edit constraints | Current validation/admission; [semantic validation](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#a71b-semantic-validation), [owner live-edit clarification](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/eeprom-zones.md#live-edit-constraints-owner-clarification-2026-11-27) |

No duplicate hand-maintained address table, obsolete migration path, or historical candidate status in the active contract. Retain the immutable historical evidence and behavioral assertions; no changes to firmware or tests are implied.

## Tool-motion menu transactions

`EEPROM::storeToolMotion` requires its caller to drain AllOutputs and exclude reentrant panel actions. It validates the complete committed tool block and proposed field before verified commit, then publishes only that field under the same Session ownership. A durable no-op still publishes a differing live value. Unedited volatile M233 fields survive. Inactive-tool edits do not update active motion or Advance state. Terminal checks surround read/commit/publication; publication failure after commit keeps outputs inhibited and does not roll back durable bytes. The configured jerk remains a setting; `Extruder::motionJerk()` supplies the selected tool's derived planner minimum. See the [C1 contract and qualification](../coordination/tasks/Task0032-tool-motion.md).
