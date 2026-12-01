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

## Isolated production measurement — #1669 / #105

All four canonical and native recovery images built. Canonical verification failed in seven host fixtures still referring to retired program paths (including shared serial-fixture variables accidentally removed); native failed the comparison gate against that failed canonical run. #625 supplemental passed. All seven fixture issues addressed in d49e48ed7b31d1bf56fe8f7a9252159296840a90, without further firmware changes. Source and linked absence checks on all four #1669 images found no retired entry point, program owner, menu/action or private constant. M3913/M3914 now fall through the ordinary unsupported-M dispatch without actuator action; no compatibility handler or explicit new error message.

All 80 canonical/native baseline and candidate manifest file hashes verified independently, as well as ZIP CRC and SHA256. Removal artifacts:
- canonical 15481337751: 4b50dc4a8fe4a3fbed0efe324fb778ddad6a59637c842dba0a1aaf44788c1573
- native 15481058204: fc0623158f3ae5b7355b37143f797531436cbf77846dc247953210db5f9935d2
- canonical summary SHA256: 361d4110d41f078e7f9daece4d4939e1c1bd42549fa0df6a942c464158d70377
- native summary SHA256: 11e6b712890b95e833831a9632a4e341e1d943d6cb0d7ba3172e64a9d291e311

| Board | Raw Flash | Raw saving | Padded Flash | Padding | Static SRAM | SRAM saving |
|---|---:|---:|---:|---:|---:|---:|
|RF1000|242630|3948|243032|402|5779|0|
|RF2000|249098|3748|251638|2540|5743|0|
|RF2000v2|249102|3748|251634|2532|5861|0|
|RF2000-X44|245028|3700|245350|322|5758|0|

Raw Flash saving includes linker/LTO effects; do not confuse variable recovery padding with program bytes. Both recovery reserves remain required. RF2000v2 now has 4338 B arithmetic raw headroom below the 253440 B raw ceiling before partition granularity constraints; this is not a guarantee of placement for arbitrary new code.

### Removed linked stack frames

Baseline disassembly independently inspected for all four boards: identical own frame sizes including 3 B return PC, excluding callees. Removed routines: loadFilamentPrepared 28 B (544 B code), unloadFilamentPrepared 37 B (1168 B), prepareFilamentProgram 5 B (174 B), runHard 6 B (304 B), runSoft 3 B (48 B), executeHard 4 B (40 B), executeSoft 4 B (48 B), checkAbortKeys 7 B (52 B). These are eliminated frames, not additive global worst-case stack savings. #1669 did not reach A73 because of host fixture failures; no global stack improvement claimed until comparable A73 output. Baseline A73 maximum foreground path did not contain these workers.

Requalification #1670 (46635521571), native #106 (46635521552), supplemental #626 (46635521612), head d49e48ed7b31d1bf56fe8f7a9252159296840a90, merge 54b0caf4a509d5a6557ada022aec63bac24bcbb7. #626 passed; other jobs running at this checkpoint. No merge or hardware test. Reserve the recovered code space for print-core performance and safety.
