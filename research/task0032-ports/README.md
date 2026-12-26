# Shared RF2000 single-tool replay

This directory contains finite simulator diagnostics for Task0032. The historical workflow in this branch targets an earlier pair of programs. These diagnostics exercise one shared production program twice, with the EEPROM choice X19 On or X44 Auto. They are separate from CI qualification and cannot authorize a hardware run.

## Inputs

Use Python 3.11 or 3.12 with assertions, NetworkX 3.4.2 and pyelftools. The entry point is [replay.py](replay.py). Its five positional arguments in order are the clean firmware checkout, the clean observation-tool checkout, the trusted canonical Arduino evidence ZIP, its complete SHA-256 and one case from the table. Use a separate process per case with no previously loaded observer modules.

- The firmware and matching ZIP must both be from [ce532c78](https://github.com/Nibbels/Repetier-Firmware/commit/ce532c78757fd675aa8905cb166600bee2ee52e3) or both from [9e6e2d97](https://github.com/Nibbels/Repetier-Firmware/commit/9e6e2d97873ee6af36b05377f2df4c624b55a80f). Use the former for reproduction. The latter is the first build. Its two failed DMS overlap witnesses were repaired by test changes only. The checkout does not have to be a full-history clone.
- The observer checkout is [0e71ea8a](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2). The sibling tools on this diagnostic branch supply the [timing](../../tools/task0032-single-timer.py), [joint](../../tools/task0032-single-joint.py) and [extrusion](../../tools/task0032-single-debt.py) checks, plus the [stream](../../tools/task0032-single-replay.py) and [pause](../../tools/task0032-single-resume.py) drivers.
- The ELF, HEX and AVR listing body have independent fixed hashes. The temporary directory in the objdump header varies. Its form is checked separately, and the full listing digest must match the transport report. The timing and transport reports must identify the same ELF. The replay specializes copies of the observer source in a temporary directory. It does not patch the AVR program.

## Cases

`--port` takes `X19` or `X44`. `--speed` selects the stated integer in each row. This is a case selector, not a scale factor applied to machine settings.

| Case | Inputs | Checks |
|---|---|---|
| domain | ce532c78 only | Reprice COMPA for every board and verify the sufficient per-line periods and phase bounds. Independent of a stream replay. |
| intervals | ce532c78 only | Rebuild linked Timer1 graphs for four images and check Timer0 waits at fixed I ≥ 18 under both motion path restrictions |
| timing | once per image | E response, Timer0 wrap and PWM under the normal queue assumptions, including the EEPROM allowance |
| stream | both ports, each of 100, 99, 98, 90, 45 | 256 heated V2 commands at 0.20 mm and 100, 99, 98 or 90 mm/s, or 0.0625 mm and 45 mm/s. Exact X periods, E events, RX opportunities, wire ACKs, ADC and PWM |
| prefix | both ports, each of 100, 99, 98 | Critical completion of the first new byte after 32 warm commands at 10.0, 9.9 or 9.8 mm/s |
| burst | same as prefix | Replay both complete commands at that critical time. Both the computed and replayed UDR times must agree |
| gap, bad, stale, idle | each port | Missing N48, corrupted N48, old N47 and premature N49, or delayed retry at clock 12,800,000. Each run verifies a single execution of N16 through N63 and the full retry trace |
| stop, fe | each port | N53 M112 after the successful retry, or a framing error on the very first retry byte. Trace from actual USART completion through masked heater pin clear and duty shutdown |

The stream uses the historical 4,253-clock service allowance, conservatively above the recomputed 4,225 for this ELF. The burst check uses 4,225. The opportunity analysis is conditional on the observed schedule. In [recovery.py](recovery.py) the five-command window stays charged until its numbered ACKs. Sync bytes contribute to wire time. [validate.py](validate.py) independently reconstructs the V1 frames, pin ownership, ring discard, transmission, motion and E totals and tests twelve invalidated records per successful recovery.

The [previous server probe](https://github.com/Nibbels/Repetier-Firmware/blob/6f314737099d686e5d90033d2a92c1067188949a/tests/task0032_server_probe.py) supplies the verified V1 format and 256-frame digest. This replay models the host clock and credit policy. Matching a 16-bit sequence number and checksum cannot prove freshness across wrap. The stop case starts after recovery, when the receiver can accept M112. It makes no claim about a command arriving during a pending resend, the machine's physical stopping distance, USB delays or coverage of all possible interrupt phases.

## Variable ACK receipt and E tracking

For the optional `stream` argument `--ack`, [ack_phase.py](ack_phase.py) changes only the host observer and checks the resulting receipt timestamps independently. Omitting the argument preserves the earlier trial. The tested matrix uses the archived ce532c78 image. Each run starts a new process.

| Value | Host receipt after actual wire completion |
|---|---|
| `fixed` | 640 CPU clocks, with the additional position and UART analysis |
| `0`, `256`, `512` | For zero-based command j and offset k, delay by `1 + 257*(j+k) mod 640` clocks, with the modulo applied before adding 1. The three trials together visit all 640 delays. |
| `batch` | Next strictly later multiple of 16,000 clocks. A host polling example with no USB transport model. |

The five complete packets occupy 110 of 127 bytes until matching acknowledgements arrive. The output `ACKPHASE` reports three margins with the **observed RX vector selections fixed**. The first permits extra gaps between bytes. The second requires exact 640-clock byte spacing inside each packet. They both allow zero additional host delay after each wire acknowledgement. The last uses actual arrivals. All use 1,280 clocks from byte completion as the deadline and include the 33 clocks from selection to UDR read. Earlier, unused opportunities remain in the separate `JOINT` report. The E report measures signed physical position relative to base plus ECMP and the longest continuous interval of one or more outstanding steps in a given direction, with lead included in the outstanding count.

The [domain checker](domain.py) uses the same IRQ analysis as the timing run. The conditional E inequalities cover fixed calibration, with no tool handoff, inhibit or reset inside a service interval. The register test checks the actual Timer0 split for 8,128 intervals and five large values. The original timing case requires every autonomous chunk to meet the 36-tick spacing and all separate restart assumptions. The separate intervals case below uses a narrower set of motion paths. For host controls, [follow.py](follow.py) takes one argument, the clean ce532c78 checkout. It runs the existing E clock test, then uses its HAL adapter and the actual pulse owner for an additional [tracking and drain replay](follow.inc) with undefined-behavior checks enabled. Use a host C++11 compiler. These are finite control cases.

## Port storage after power loss

[eeprom.cpp](eeprom.cpp) is an independent host test. Use a C++11 compiler with warnings as errors, optimization and assertions enabled. It includes `EepromZoneRecovery.h` directly from the qualified firmware's `Repetier` directory. The two build definitions select the four current profiles.

| Target | PORT_PROFILE | NUM_EXTRUDER |
|---|---:|---:|
| RF1000 | 0x0d10 | 1 |
| RF2000 single | 0x0e10 | 1 |
| RF2000 dual | 0x0e20 | 2 |
| RF2000v2 | 0x0f20 | 2 |

The input enumerates each valid port record, including both light values. A single-field update goes through the actual commit routine. Each byte program in that trace is interrupted with every possible byte value, including unchanged and complete. A second pass simulates a stuck byte and checks write rejection. Every case reopens the store, checks admission before repair and runs the normal recovery policy. An eligible record must match the old or the intended record. Repair of an uncertain port block must restore defaults with an alert. Reads and writes to the retired slots are forbidden. The shared profile also rejects the former 0x0e11 identity even with a structurally valid new slot.

Repeat each transition with the bed uncommissioned and with a test cutoff of 85. A cutoff must stay blocked or retain exactly the confirmed value. The revoked count covers interrupted and stuck writes after which a formerly commissioned bed is blocked. These are enumerated cases, not failure probabilities. Other payloads are synthetic. Record validation, live GPIO behavior, menu integration and ordinary commissioning have separate firmware tests. This host model does not exercise electrical transients or a second power cut during recovery.

## 98 mm/s and alternative receive selections

The qualification checkout and archived Arduino ZIP from #2988 are required for reproduction. [packet_check.py](packet_check.py) lists the full SHA-256 values of the ZIP, shared ELF and input bytes. Use Linux with a single-threaded Python process for each sweep. [packet_phase.py](packet_phase.py) forks a copy just before the charged packet enters the wire. The children share no simulated time after that point. Each child checks the UDR reads of all 22 bytes and the two deadlines across the preceding packet boundary. Its result stops at the last target read. It does not cover the rest of the queue.

Use case stream and the following values for the arguments port, speed, ack, packet and optionally poll. The packet number and byte IDs start at zero. Poll is an additional absolute clock for the batch policy, applied to all wire-complete acknowledgements. First omit delay to sweep 0 through 639 clocks after the earliest legal start in that execution. Then supply the listed delay to run a fresh execution through the drain. Zero explicitly selects a full run. Each delayed packet retains its entire 640-clock byte spacing. Later starts use actual credit and bus availability.

| Port | Speed | ACK | Packet | Poll | Delay for full run |
|---|---:|---|---:|---:|---:|
| X19 | 98 | 256 | 227 | | 0 |
| X19 | 98 | batch | 214 | | 275 |
| X19 | 98 | batch | 214 | 23722926 | 316 |
| X44 | 98 | 0 | 133 | | 432 |
| X44 | 98 | batch | 214 | | 535 |
| X44 | 98 | batch | 222 | | 77 |
| X44 | 98 | batch | 222 | 24509473 | 316 |
| X19 | 99 | batch | 194 | | 0 |
| X44 | 99 | 0 | 102 | | 411 |

Save each process's standard output separately using the pattern `PORT-SPEED-ACK-PACKET-sweep.log` or `PORT-SPEED-ACK-PACKET-DELAY.log`. If poll is present, insert `-pollNUMBER` directly before the extension. For both rows with an additional poll, repeat the full execution with the optional argument stall set to 800000 and then 2400000 clocks. This holds the immediately following packet after charging it. Add `-stallNUMBER` after the poll suffix. RESUME gives the successor index, earliest legal start, actual start, ACK publication and the initial, lowest and final queue counts in that interval.

Pass the directory of 22 logs to [packet_check.py](packet_check.py). It recomputes 5,760 minima, compares the full 22-read vectors at the selected offsets and checks 63 corrupted records. A later byte elsewhere in the full execution can have a smaller margin than the selected packet. Neither model represents arbitrary combinations of successive delays, USB buffering or physical printer operation.

## Timer0, service and changes of calibration

[intervals.py](intervals.py) applies to a healthy moving queue only. Require the complete normal paths from timer-waits and the positive landmarks from arrival-cover for every intersecting Timer1 invocation. Include boundary invocations. Keep the clock, ABI, memory ownership, foreground and PWM event assumptions of the original timer case. Exclude fault entry, owner changes, rejected steps, pure waits, external restarts and inherited incompatible cooldown. Assume a clean start or timely predecessors. Only Timer1 may restart a masked E service. The report orders PWM response bounds by zero, one and two earlier B flags. Zero in this tuple denotes an excluded overlap. The second value is wrap-to-ack. Evaluate both ranges separately. A short last chunk of a long cooldown must follow a whole 254-tick chunk unless the preceding sample lies outside the window. The argument does not bound the time needed to arrive at the moving state.

[profile98.py](profile98.py) takes the clean ce532c78 checkout, runs the exact queued-period test and compiles the request, root, pacing and cadence helpers on the host. For the shared factory configuration it compares a short-move floor of 2,179 clocks with a conditional ceiling based on the request alone. It uses the 4,225-clock response recalculated by the intervals case. The latter family requires a continuous ECMP remainder and a ratio at most 419,431 units out of 8,388,608. This restriction is an input to the calculation. Firmware accepts other ratios. The physical edge interval must honor the armed period. BASE_CAP lists the largest number of whole base bookings meeting the 10% criterion on a 30-step line at 1,072 and 2,179 clocks with the limited ratio, then at 2,179 with the full ratio. Each boundary includes the first rejected integer.

[follow.py](follow.py) additionally runs [handoff.inc](handoff.inc) in the same source adapter. It crosses 13 old and 13 new intervals, 64 starting phases, four old output states, three change modes, three instants around the next flag, both signs and both new Advance settings. It releases the old lead before reconfiguration and checks that no old pulse leaks into the new balance. The assumed interrupt response is a test input. The surrounding UI, tool offset movement and total switch time are outside this model.
