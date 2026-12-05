# S3.155 PWM-local UART service opportunity research (not a firmware change)

Exact source 0578ee568b9e703b6b61ca631d08ba12ba8b66aa, qualified Canonical #1942 / Native #378 / Supplemental #898. Canonical artifact 15940044269 SHA256 efd2831dd3f62f3ddb568872bc269409420fc084f8054f0c2ea2b9dfd416063d. All 24 image files match #1941. S3.154 is pushed at 246433aeec2c780fd37ee3fc187f57a4242e62b9, same production subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7; #903 green, #1947/#383 in progress.

## Diagnosis

The existing finite joint RX tests execute heater-off PWM/ADC; the standard joint peripheral schedule offers 96 bytes from 49152 through 110568 clocks. The first complete ADC publication is later (32 PWM events at 4096 clocks under that fixture); these traces do not exercise continuous RX at all heavy publication/Timer3/lease combinations. Exact #1942 linked trace maximum observed frame-completion-to-UDR across positive joint cases: RF1000 678, RF2000 882, RF2000v2 935, X44 1113 cycles. Zero observed lost IDs in those cases. These finite maxima are not service bounds; powered lease and arbitrary arrival phases remain open. The conservative PWM own body 1518/1799/1799/1608, even sample-coherent 1213/1375/1375/1288, must be accounted with higher/lower carry, resumed instruction and actual RX read prefix. Do not equate 1279 conditional FIFO2 deadline with arbitrary silicon timing.

## Independent partition of the current production PWM graph

Extract checkpoint-evidence.tar.xz (SHA256 f951a2b7e9ce3a6f5e49fdbad8c7760372bdeee08716273fa2be63ec0d390319) into an isolated directory; invoke checkpoint-probe.py with the canonical ZIP and output JSON path. Requires networkx. Uses original linked SREG/call-stack graph; all ordinary data branches retained, sole fixed-count LSR/ROR/DEC/BRNE loop independently checked at exact LDI 3 and expanded conservatively. All vector paths nonnested, return at RETI; verifies complete path visits and source-annotated opcode sites, ELF/disassembly identity. No one-wrap or sample-state narrowing. Whole unrestricted charge 1597/1886/1886/1684 exceeds prior canonical upper due to retaining data branches. The branch-edge alternative reduces only conditional-branch/skip cost, keeping all possible paths and conservative loop charges. See full checkpoint.json.

All entries body clocks excluding any added UART poll, hardware entry, compiler reallocation, other IRQs or foreground.

| Board | Single unconditional before ADC: prefix/suffix | Two unconditional before ADC and key: prefix/middle/suffix | Single conditional batch before clock: bypass/prefix/suffix | Two conditional batch boundaries: bypass/prefix/middle/suffix |
|---|---|---|---|---|
| RF1000 | 542/1055 | 542/728/327 | 906/582/1015 | 906/564/614/419 |
| RF2000 | 596/1290 | 596/963/327 | 960/636/1250 | 960/618/845/423 |
| RF2000v2 | 596/1290 | 596/963/327 | 960/636/1250 | 960/618/845/423 |
| X44 | 547/1137 | 547/810/327 | 911/587/1097 | 911/569/692/423 |

Two conditional checkpoints are immediately on entry of count>=32 and after publishHeaterSample returns (before temperatureAdcValues publication). With edge weights, maximum of all four regions is 846/893/893/845. One conditional checkpoint before heaterClockSnapshot has edge-weighted maximum 907/1098/1098/975, leaving less headroom. The checkpoint PCs refer to **original** binaries; code generation and polling cost are not measured. Neither option is yet a production choice. Prefer testing two conditional source-boundary opportunities over unconditional 3906 Hz checks; normal max rate 2*3906.25/32=244.14 opportunities/s. No change to heater snapshot/reservation internals, ADC conversion algorithm, hardware priorities or I state intended. A candidate must keep one UsbSerial hardware/status/ring publication owner and the same error/quarantine semantics, with no blocking, no loops dependent on future wire arrivals and no second independent receiver. Check source ownership before authorizing any actual patch; current ZScan uses this same production image. No new firmware owner or code in this archive.

## Next decision and gates

1. Qualify S3.154 and compare against archived curves. For a useful UART experiment, target actual UART phases at full ADC block publication and Timer3 rollover/lease-live states, using exact linked images and explicit model premises rather than treating heater-off short traces as proof.
2. If a candidate with bounded receiver service is warranted, compare one versus two opportunities in short-lived research, preserve original USART status-before-UDR and FIFO order/terminal loss behavior. Bound at most two reads per opportunity and prove actual UDR slot releases, including arrivals during service; fixed 640-clock contiguous input and existing FIFO2 certificate do not permit treating a missed poll as a read.
3. Re-establish all ownership and analysis gates affected by any new USART MMIO site, account receive work inside PWM without double counting USART vector invocations, link actual timing and stack/recovery resources. Heater lease, ADC sample freshness and key stop response must not be weakened. Verify global T1/E/foreground/PWM and carry, not just local gaps. An apparent local improvement is not sufficient for choosing the architecture.
4. Retain full current arbitrary-phase and scoped certificates. No production modification, no flashing, no release authorization. releaseProof=false.
