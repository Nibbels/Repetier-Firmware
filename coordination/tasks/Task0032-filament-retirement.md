# Automatic filament program retirement — isolated measurement

Owner direction 2026-12-01: no automatic filament load/unload, no legacy fallback; spend recovered resources on print-core improvement. Dedicated commit d1d5e7045488fcb0615fc89ed765cb019acb81c4, direct parent 0633605c11b87dd866101e72048f60c2639a388e. No other production optimization in that delta.

Baseline Canonical #1668 (46631207051), Native #104 (46631206982), Supplemental #624 (46631207005), tested merge 6f9a8b7da05062741843e547b06de6375b5efeef: all success. Downloaded CRC and SHA256 independently checked:
- canonical artifact15480766708 719a2fd79389f5878710460479702deecf6420626699bb003d6de6029822595f
- native artifact15481326558 26f24b0c2d35db767e37b43d3ea78424ac4c8953bf6676d11a85c172ce5ff3dc

| Board | Raw Flash | Padded Flash | Padding | Static SRAM | A73 foreground diagnostic | Conditional IRQ stack | Conditional free |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|RF1000|246578|250094|3516|5779|1590|131|692|
|RF2000|252846|253300|454|5743|1551|131|767|
|RF2000v2|252850|253298|448|5861|1551|131|649|
|RF2000-X44|248728|249342|614|5758|1547|131|756|

Baseline A73 diagnostic is not physical stack high-water or release proof. Raw Flash excludes recovery padding; actual raw delta may include LTO partition effects. Both 256 B reserves retained. No static phase-storage saving assumed merely from removing an enum member.

Source audit of all RF1000 sketch inputs in baseline confirms checkAbortKeys and its abort message are exclusive to the retired routines. Retain checkPlayKey, normal hotend handlers (typed parameter implementation is still the actual M104/M109 behavior), the A/B preheat settings and SCRIPT_RETRACT_MM for outputObject. Retain flashScriptRunning for output reentry exclusion. The phase enumeration was not persisted; the surviving order and admission/terminal transitions remain identical. Test fixtures remove only obsolete service paths, replace internal-program nesting/stop checks with the surviving output program, and exercise each of the five remaining job phases for terminal behavior. Contextual stack audit removes only the retired guard entries and keeps remaining phase relations; the new source/linked absence gate forbids their return.

#1669 (46634430042), #105 (46634429601), #625 (46634429534) tested merge b0b3d8422ec3e3a0857ea50d2382b047e3d87bef; supplemental success; full canonical/native and measurement pending at initial checkpoint. Do not equate any source deletion estimate with measured saving.
