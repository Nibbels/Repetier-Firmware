# Shared RF2000 single-tool replay

This directory contains finite simulator diagnostics for Task0032. The historical workflow in this branch targets an earlier pair of programs. These diagnostics exercise one shared production program twice, with the EEPROM choice X19 On or X44 Auto. They are separate from CI qualification and cannot authorize a hardware run.

## Offline verification on RF2000-X44

[Run the joint checks](solo_auto.md) on the archived pair or the reviewed
date builds. This covers the conditional first RX gap, E cooldown, X/Z
inventory, strict software P0 and native comparison. For a common timing
bound, start with the limiting curves and the separate unresolved pairs.

## Mixed motion and joint timing on Arduino #2995

The following checks use the [1b16d032 source, observer and archive](solo_m400_timing.md). Use Python 3.11 with assertions, NumPy and NetworkX 3.4.2. The startup cases also require GNU C++. These are separate from the historical replay inputs below. Run the linked timing prerequisites named in each study first.

- Compare the [startup-rate conflict](solo_start_conflict.md) and [two-window counterexamples](solo_start_windows.md). Both checks run on temporary copies. The candidate is rejected.
- Follow the [N176 pairs through M400](solo_block_finish.md) and compare [all 44 event sequences](solo_block_stop_intervals.md). Those pages identify the optional trace inputs for the next group.
- Compute the [signed balance](solo_block_service.md), [maximum distance to a positive E pulse](solo_block_positive.md) and [final three-step bound](solo_block_terminal.md). The last gap needs its own nested service bound. The calculations do not use the observed arrival times.
- Check the [initial conversion](solo_adc_entry.md), [ADC alignment](solo_adc_grid.md), [return sites](solo_adc_queue.md) and [Timer3 wrap](solo_adc_wrap.md) in order. [Arbitrary sample counts](solo_adc_phase_free.md) still require the regular warm lead-in and continued planar operation. It does not qualify every RX arrival.

```sh
set -eu
for study in solo_start_conflict solo_start_windows solo_block_service solo_block_positive solo_block_terminal
do
    python3 -B "$R/$study.py" "$CURRENT" "$ARDUINO"
done
python3 -B "$R/solo_adc_entry.py" "$CURRENT" "$ARDUINO"
python3 -B "$R/solo_adc_grid.py" "$CURRENT" "$OBS" "$ARDUINO"
python3 -B "$R/solo_adc_foreground.py" "$CURRENT" "$ARDUINO"
python3 -B "$R/solo_adc_queue.py" "$CURRENT" "$ARDUINO"
python3 -B "$R/solo_adc_wrap.py" "$CURRENT" "$OBS" "$ARDUINO"
python3 -B "$R/solo_adc_phase_free.py" "$CURRENT" "$OBS" "$ARDUINO"
```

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

[intervals.py](intervals.py) reports INTERVALS for a healthy moving queue and WAIT_BOUND for the extension below. Require the complete normal paths from timer-waits and the positive landmarks from arrival-cover for every intersecting Timer1 invocation. Include boundary invocations. Keep the clock, ABI, memory ownership, foreground and PWM event assumptions of the original timer case. Exclude fault entry, owner changes, rejected steps, unclassified waits, external restarts and inherited incompatible cooldown. Assume a clean start or timely predecessors. Only Timer1 may restart a masked E service. The report orders PWM response bounds by zero, one and two earlier B flags. Zero in this tuple denotes an excluded overlap. The second value is wrap-to-ack. Evaluate both ranges separately. A short last chunk of a long cooldown must follow a whole 254-tick chunk unless the preceding sample lies outside the window. The argument does not bound the time needed to arrive at the moving state.

[profile98.py](profile98.py) takes the clean ce532c78 checkout, runs the exact queued-period test and compiles the request, root, pacing and cadence helpers on the host. For the shared factory configuration it compares a short-move floor of 2,179 clocks with a conditional ceiling based on the request alone. It uses the 4,225-clock response recalculated by the intervals case. The latter family requires a continuous ECMP remainder and a ratio at most 419,431 units out of 8,388,608. This restriction is an input to the calculation. Firmware accepts other ratios. The physical edge interval must honor the armed period. BASE_CAP lists the largest number of whole base bookings meeting the 10% criterion on a 30-step line at 1,072 and 2,179 clocks with the limited ratio, then at 2,179 with the full ratio. Each boundary includes the first rejected integer.

[follow.py](follow.py) additionally runs [handoff.inc](handoff.inc) in the same source adapter. It crosses 13 old and 13 new intervals, 64 starting phases, four old output states, three change modes, three instants around the next flag, both signs and both new Advance settings. It releases the old lead before reconfiguration and checks that no old pulse leaks into the new balance. The assumed interrupt response is a test input. The surrounding UI, tool offset movement and total switch time are outside this model.

## Low supply at 98 mm/s

Use the ce532c78 checkout, #2988 ZIP and observer checkout listed above. For each of X19 and X44, the stream case at 98 takes one additional option, `--refill`. Its values are `four`, `three`, `two`, `one`, `zero`, `relaxed`, `edge`, `late`, `window` and `guard`. These values select all ACK, packet, poll and delay parameters internally. Store each stdout as `PORT-VALUE.log`. Keep the old packet logs separate. [refill_check.py](refill_check.py) takes the new directory and then the original packet sweep directory. It compares all four boundary pairs to independent unbranched executions. Preserve the case names even for the three expected depletions. A normal packet replay must still make it to the last command without an earlier drain.

[low_supply.py](low_supply.py) retains the 316-clock prefix from the previous sweeps. The additional pause starts after charging N230 or N238. The following offers have another 4, 8, 20 and 15 ms of silence at offsets 1, 2, 7 and 14. After the first delayed start the host additionally polls at successive phases of 250, 500 and 750 µs on a repeating 1 ms grid. The depth samples correspond to start of the packet, end of the last byte, ACK publication, entry to motion preparation, first protected lookahead read and the instant before publication. A zero exit on an interior move is counted even when the queue stays occupied. The relaxed case tracks four warmup slots through retirement. The observer releases each slot for ordinary definition and geometry checks on reuse.

[supply_window.py](supply_window.py) uses a separate Linux process per offset. All five packets are already charged and none has started at the split. Move their external start and completion times together. The `window` grid is 0 through 96,000 CPU clocks in steps of 500 before the no-refill retirement. The `guard` grid uses the same offsets before reaching two entries and includes the exact two- and three-entry controls. Each child stops at the logical commit of the first new move. Only complete executions cover subsequent motion, the final drain and net extrusion. No child is evidence about later packets.

## Linked spacing and passive waits

The intervals case also runs [edge_floor.py](edge_floor.py). EDGE gives X/Y minimum clocks from Timer1 body entry through STEP high, first unrestricted and then for Z clear and E set, followed by the minimum from STEP high to the counter sample. Require an unbroken interior queued arm, its full anchor, the CTC timing and compare-tail premises, no counter alias, no early cancellation and the same valid motion owner. Neither cross-segment nor direct intervals get this credit.

WAIT_BOUND extends the moving paths to the active 1,280-clock E poll and ordinary inactive paths crossing the idle gate with no E timer start and no retained active slot. Every intersecting Timer1 must qualify as a whole. A returning inactive suffix requires the next Timer1 to enter through the idle or CMP gate. No other owner may activate a queue entry. The E lead at inactive idle must be zero, as on ordinary settled exits. Preserve the Timer0 visibility, predecessor and ownership assumptions. WAIT_BOUND excludes rejected physical slots, restart during idle lead release, a tool change and arbitrary control paths.

[profile98.py](profile98.py) accepts the matching #2988 ZIP as an optional second argument to recheck seven blocks and the linked compensation arithmetic per image. [xy98.inc](xy98.inc) compares all secondary counts on short planar moves with positive E below the primary count. XY_MIN is the minimum integer request interval, maximum step rate and minimum armed period per XY setting. XY_CAP identifies the image, XY microsteps, E timer interval, Q23 limit, number of admitted primary/E count pairs, excess debt above a separately bounded lead and the caps at 7, 8, 15, 16, 30, 31, 38, 61 and 64 primary steps. These sufficient limits include the interior spacing only. Apply them after rounding and all extrusion factors. EDGE_SERVICE uses the specific 256 absolute E requests with zero initial carry. These are service bounds subject to the stated premises, not new planner limits.

RETRY_BOUND adds the pre-booking E capacity return on a healthy active queued slot, with the 512-clock fast timer path. No E arm occurs on the rejected path. New complete retries may return after only two opens. Count their full cost, nested selections and foreground return separately. At I from 18 to 254 each such return consumes at least one PWM service. At longer I, one short final chunk can instead buy a close pair of E services. The same exceptional pair cannot fund a second retry. This does not cover a physical Z retry or a tool switch. It does not time the next successful slot.

[follow.py](follow.py) checks [admission.inc](admission.inc) on the same host adapter before the existing handoff and tracking tests. The signed balance sweep is arithmetic only with the timer disabled. The second sweep runs the actual non-Advance owner across cold and retained outputs and verifies both directions before and after each compare service. Its three response prices are assumptions from the linked analysis. Use [profile98.py](profile98.py) to check the seven-step excess limit before applying the signed balance result to a family.

## Low-depth policy comparison

[pace_study.py](pace_study.py) takes the ce532c78 checkout and one of `reference`, `floor`, `pair` or `both`. Use a separate process for each variant and keep stdout as `POLICY.rows`. Its `compare` mode takes the directory of the four row files. The check counts the four identical zero-pause controls only once. The columns are initial steps per command, F, spacing in µs, batch length, additional pause in µs, X steps, net E, reverse E pulses, intermediate drains, inner zero targets, longest X gap and total motion clocks. Each path starts from rest. The first command and final rest are excluded from the zero-target count.

An optional third argument `mixed` runs the existing mixed regression thresholds unchanged. The two early-estimate variants fail the alternating case. Preserve those failures when comparing a future replacement. All candidate edits are temporary host overlays. They never enter an AVR build.

## UART chains during E retries

The same `intervals` invocation also runs [rx_chain.py](rx_chain.py) on the four qualification images. It consumes the actual Timer1 graph, exclusive IRQ costs, the linked UDR and compare tails and the archived observer's PWM event graph. The one-hotend image replaces the old board-specific 1,125-clock regression value with 1,104. No other PWM event restriction changes. The `RETRY_BOUND` and `WAIT_BOUND` calculations still use the unrestricted prices.

`RX_CHAIN` lists the board, case, total competing cycles and pairs of UDR read and RX return bounds from the first byte completion. Charge at most the listed competing invocations across the **entire** chain including any carry. Require an initial fast E capacity retry or an exhausted active move polling nominal E. The normal Timer1 and ownership restrictions still apply. In foreground, require a new selection opportunity within six clocks when pending. Assume live CTC without arithmetic wrap or discarded motion waits and no fault, direct movement, flash or EEPROM stalls. A clean first flag means no old compare at the initial TOP check. Later checks need no such restriction.

- `retry_pwm` admits one PWM with at most one of heater frame, compensation or key scan and no ADC publication. `retry_a` allows one COMPA instead. `clean_pwm` and `poll_pwm` admit one PWM without ADC publication.
- In `clean_xef_ao` or `clean_xef_bo` all following Timer1 invocations must be either another fast retry, a continuation or a covered moving path with an X rise, E set and Z clear. One COMPA or base PWM and one overflow may compete.
- In `held_bo` and `held_bot` the only successors are nominal E polls or continuations. The former admits one non-ADC PWM and overflow. The latter allows a TX carry too, with the narrower PWM set from `retry_pwm`.

`RX_LIMIT` checks the maximum admissible sums for one competitor during retry, two for clean XEF, and two or three for repeated polls. The three residual values use an already occupied USART FIFO when the second byte completes inside a nested service. They bound the **remaining** service including its return during a retry, clean retry or active poll with no additional competitors. Each integer boundary is checked one clock beyond it. These are sufficient local tests. Failure to close an estimate alone does not demonstrate a lost byte.

## ADC, long masks and the second completion

Use the ce532c78 firmware, the 0e71ea8a observer and the archived #2988 Arduino ZIP identified above. Keep Python assertions enabled. Use Linux with fork support. Preserve the 22 logs from [the packet checks](packet_check.py) in a separate directory. Run the following cases through [replay.py](replay.py) with the same four input arguments as above.

| Case and options | Output to keep locally |
|---|---|
| `intervals` | One log covering the four ELFs |
| `stream --port X19 --speed 98 --refill adc` | X19-adc.log |
| `stream --port X19 --speed 98 --refill mask` | X19-mask.log |
| `stream --port X19 --speed 98 --refill uart` | X19-uart.log |
| `stream --port X44 --speed 98 --refill adc` | X44-adc.log |
| `stream --port X44 --speed 98 --refill mask` | X44-mask.log |
| `stream --port X44 --speed 98 --refill uart` | X44-uart.log |

Pass the directory of six stream logs, the earlier packet directory and the intervals log in that order to [window_check.py](window_check.py). The `adc` and `mask` runs charge the successor to the host before delaying its start. They check two selected packets in each complete 256-command run. [rx_observer.py](rx_observer.py) records vector work separately from foreground time. The heated test starts with PWM counter 204. Check the frame against the old counter and key scanning against the incremented one. An ADC publication every 32 services in this fixture coincides with a key scan. Event mask 12 applies.

[uart_sweep.py](uart_sweep.py) starts with the relaxed schedule. On X44 it advances already charged packet 223 and later offers together, with one preceding command still outstanding. On X19 it waits for all 256 acknowledgements and charges an additional N271 after the earlier depletion. The two sets of 640 branches finish at the final UDR read of the selected packet. They verify all 22 bytes and expose the critical phase-zero context. They make no claim about the subsequent parser, movement or real USB scheduling. An age of 1,280 clocks fails, as does 640 for a previously unread byte measured from the second completion. A tie at RX return keeps the chain open.

The intervals case preserves the original event, wait and retry checks. The extra rows have specific scopes.

- `RX_MASK` uses cumulative foreground costs from [mask_windows.py](mask_windows.py). Exclusions apply to the entire masked transaction intersecting a cut. Regular rows omit heater revocation and E drain. Short rows also omit the five contexts listed in SHORT. A suffix `one` allows one synchronization per snapshot. [phasebounds.py](phasebounds.py) lists the competitors charged through each chain.
- `RX_ADC` and `RX_IDLE` use the ADC-only class for their separate controls. For the heated cases use `RX_KEYS`. [adc_phase.py](adc_phase.py) preserves the full PWM graph and checks the projection onto the original table. The released-key bound requires all eleven inputs high, no key change, braking or direct stop, zero X24 demand and no Timer3 overflow handling or retry. It excludes compensation and a heater frame. Temperature and scan stores have separate prices. `RX_PLATEAU` additionally requires **each** latched heater value to differ from the old counter and charges both stores. Requested duty alone cannot establish that condition.
- [intergate.py](intergate.py) reconstructs Timer1 opportunities and reprices the suffix from the first gate. Require a live timer, zero stepper wait, a settled correction and the indicated ordering. Moving cases require the final CLI before correctionDeadline, a top below 65,280 and a new planar X/E rise. Inactive cases use [grant_mask.py](grant_mask.py) from the end of the positive heater CLI through the instruction after SREG restore, channel zero only, other heaters off, no lease failure or Timer3 wrap and saturated Z age. Allow one PWM and one overflow, then at most one COMPA after the first RX selection. No other competitors. The optional fraction rows require a value below 122 before overflow. Missing read arrays denote failure of that sufficient test.
- `Z_RETRY` also permits rejection on the physical Z guard of a retained active slot under the earlier fixed-interval assumptions. [z_retry.py](z_retry.py) checks whole PWM sequences against exhaustive enumeration. `Z_UART` covers the listed competitors only. The unrestricted ADC and occupied-buffer controls must remain unresolved.

## Combined tool and calibration transitions

Run [bridge.py](bridge.py) with the clean ce532c78 firmware checkout as its sole argument. It uses CXX or c++ with C++11, warnings as errors, UBSan and float-cast-overflow checks. [bridge.inc](bridge.inc) crosses real tool selection, settings, EEPROM transactions, wait ownership, PrintJob and Timer0 E output in the source adapter. The stop check includes finishPrintStop through the E inhibit. The host supplies queue progress, XY displacement including clipped returns, motor state, the terminal injection and interrupt times. The expected total across four profiles is 113,408 trials. No bound on mechanical travel, complete stop handling or elapsed time follows.

## Cold start and upload model

All checks below run without a printer. Use the Python environment above with assertions enabled. Keep the original ZIP intact. The #2989 input is the canonical Arduino artifact at 9b6cb964, SHA-256 `13c0ada2dd10c40e06dda2abf6f4d2d51837a0c64ee345e71faa74fa8f5b39e2`. The #2988 input at ce532c78 has SHA-256 `d54c0c85719cac0ee9d306e1fd1dc7a2a3d04f938aa0f8cca69046e920d152ef`. Their RF2000-X44 application files agree.

- [cold_boot.py](cold_boot.py) takes one input, either ZIP. Run each separately. The pinned linked interpreter starts at the application reset vector. The negative board probe stops before recovery. The three accepted board cases cover erased settings, a repeat with the resulting settings and an incompatible test pattern with two external format-10 markers plus an older sentinel. Compare the dialog strings, serial replies, EEPROM changes and selected output latches. Expect four passes per archive. Released inputs, immediate peripheral responses, scheduled interrupts and synthetic reset causes do not establish bootloader handoff, peripheral timing, hardware interlocks or physical movement.
- [upload_replay.py](upload_replay.py) takes the #2989 ZIP, the Linux x86_64 Arduino CLI 1.2.2 executable and the Arduino data directory containing packages, in order. It copies pinned parts of Arduino AVR Boards 1.8.6 and AVRDUDE 6.3.0-arduino17 to an isolated directory and connects only to a newly allocated pseudo-terminal. The four expected outcomes are successful verification, detected corruption at 0x20000, signature failure before programming and a misleading EEPROM backup with 2,048 unique addresses in 4,096 returned bytes. The peer models the Mega bootloader address arithmetic without running its code. No device port is accepted.

## Timer3 arrival at the hot receive windows

[timer3_window.py](timer3_window.py) uses the first four replay inputs above at ce532c78 with #2988, followed by X19 or X44. Use Linux with fork. Run once per port without another argument to exercise local sensitivity. Run again in separate processes with one additional initial TCNT3 per run, 27648 and 27647 for X19, 33792 and 33791 for X44.

The local runs change selected state at the interrupt mask and cover 66 X19 and 20 X44 variants, including deliberately late reads. Require the exact delay, PWM boundaries, Timer3 service, lost frame, overrun and receive flags. Expect 19 losses. The four additional runs change the initial clock before the powered replay starts and retain the resulting foreground and sender history up to the test injection. The first seven frames at that injection survive in all four controls. Neither mode establishes reachability from a physical reset or observes the rest of the packet.

## Standard startup and timer replays

These are offline checks. The corrected input is the unmodified RF2000 single application inside **Arduino #2992**, commit `357988099d0d52480b8ea785bb44b8549069eb46`. The branch name and connector labels do not select a different firmware file. All references to the previous #2989 input above describe a historical comparison only.

Use the same Python environment with assertions enabled and Linux fork support. The examples below run from this directory. Set `OLD` to #2989, `NEW` to #2992, `BOOT` to the Mega2560 stk500v2 loader HEX with SHA-256 `081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b`, `OBJDUMP` to the trusted AVR objdump executable, `CLI` to the pinned Arduino CLI 1.2.2 executable and `DATA` to its Arduino data directory. No test takes a printer port.

```sh
python3 startup_serial.py "$OLD" "$BOOT" "$OBJDUMP"
python3 startup_serial.py "$NEW" "$BOOT" "$OBJDUMP" --candidate
python3 startup_axes.py "$OLD" "$NEW"
python3 startup_phase.py "$NEW"
python3 panel_edge.py "$NEW"
python3 recovery_panel.py "$NEW" "$BOOT" "$OBJDUMP"
python3 recovery_panel_all.py "$NEW" "$BOOT" "$OBJDUMP"
python3 upload_replay.py --candidate "$NEW" "$CLI" "$DATA"
```

- The startup checks follow the actual code from the bootloader no-input timeout or application entry. The old build must reproduce the pre-enable transmit attempt. The corrected one must keep TX quiet. Serial status, availability of clocks, I²C devices, ADC and nonvolatile memory are simulated. The mock uploader uses a private pseudo-terminal and checks both normal and intentionally corrupted transactions.
- The panel tests sample actual pin combinations. The recovery replay uses button inputs, LCD traffic and real settings writes. Only the simulated device gets a confirmation. It has no host request stream. The quick run checks two interruptions. The extended run checks all 19 intermediate snapshots, the three completed boundary states and a retry. The power cuts retain completed byte programming only. The physical board, installed bootloader, timing, temperatures, cooler and wiring have not been tested.
- [startup_phase.py](startup_phase.py) pins the relevant counter setup, interrupt paths and PWM sites. The short early interrupt bound assumes the ordinary startup path, normal ABI, awake core, no other enabled interrupt and at least one resumed instruction after RETI. The startup phase enumeration treats both orders at a simultaneous flag clear. This calculation cannot establish a full hot state from reset.

Use the clean firmware checkout at the pinned revision (`FW`), observer checkout `0e71ea8a15103c89ce9c47b9260db9541e0947a2` (`OBS`) and archive digest below. Run one selection per process. Keep the prior #2988 checkout and digest separate. No #2989 or native bundle may substitute for either input.

### Current RF2000 Single checks

For ongoing work on the one-hotend RF2000 use these two selections with the original archive. Both print `SCOPE RF2000-X44 only releaseProof=False`. They keep the same ADC checks, response bounds and negative controls for this board. The domain check retains the board-independent contiguous-slice test. The timing check and X44 Auto and X19 On packet replays already exercise only the single-hotend program.

```sh
SHA=12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1
python3 startup_refill.py "$FW" "$OBS" "$NEW" "$SHA" intervals --single
python3 startup_refill.py "$FW" "$OBS" "$NEW" "$SHA" domain --single
```

### Solo verification on Arduino 2992

Run in the same environment with Python 3.11 or newer, Linux fork support, readelf and a C++ compiler with UBSan. Set the four inputs as above. These checks touch only the RF2000 single-hotend application. X19 and X44 name settings in that same program. Keep the output directory outside both checkouts. Run each long replay in its own process.

```sh
set -eu
out=$(mktemp -d)
SHA=12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1
python3 timer3_pending.py "$NEW"
python3 solo_limits.py "$FW" "$NEW"
g++ -std=c++17 -ffp-contract=off -Wall -Wextra -Werror -O2 -I"$FW/Repetier" solo_ranges.cpp -o "$out/solo_ranges"
"$out/solo_ranges"
python3 solo_flow.py "$FW" "$NEW"
for port in X44 X19
do
  for seed in 0 204
  do
    python3 timer3_prefix.py "$FW" "$OBS" "$NEW" "$SHA" "$port" first "$seed" --all-phases >"$out/$port-$seed.log"
  done
  python3 timer3_prefix.py "$FW" "$OBS" "$NEW" "$SHA" "$port" aligned --all-phases >"$out/$port-aligned.log"
done
python3 solo_windows.py "$out"
for policy in fixed batch relaxed
do
  python3 solo_stream.py "$FW" "$OBS" "$NEW" "$SHA" "$policy" >"$out/stream-$policy.log"
  grep '^ADC_WINDOW ' "$out/stream-$policy.log"
  grep '^JUNCTION ' "$out/stream-$policy.log"
done
```

- [Timer3](timer3_pending.py) assumes every OCR0B rearm is timely from startup. The earlier packet exclusion requires independent proof that the relevant byte was read on time. It cannot certify its own receipt.
- [All phases](timer3_prefix.py) retains the original maxima on the 27-point subset and checks every integer delay through the last UDR read of the second frame. [The log checker](solo_windows.py) requires all 18 series in order, independently recomputes both packet maxima and rejects five damaged inputs. These are selected histories. Seed 204 remains a deliberate stress case.
- [Full streams](solo_stream.py) use X44 Auto with initial heater phase zero and the warm simulated sensors. [The ADC check](solo_adc.py) uses the access times of the linked instructions. It compares each first status read to the preceding restart plus 14 prescaler ticks. This covers either order of a start at a divider edge for a fixed trace and constant input. The [motion check](solo_chain.py) pairs actual requests with their signed integer steps, residuals, activation and pulse intervals. It checks the natural RX overlap at the first Timer3 wrap. The batch trace pins the phase-zero origin used in the delayed host case. None of these fixtures models a cold machine warming up.
- [Linked single-axis preparation](solo_limits.py) and [host domain checks](solo_ranges.cpp) separate representable speed from motion under load. [Signed E demand](solo_flow.py) builds [a host test](solo_flow.inc) from selected source functions. Its service and edge assumptions come from the separate Single timing checks. None of these diagnostics certifies general scheduling or physical operation.

### Joint RF2000 Solo clocks

The standard #2992 application has a reproducible UART overrun on an X44 Auto
warm motion trace. This is a failing H2 case. Keep the 1,280-cycle strict
deadline. The 1,304-cycle detected-start tie is a separate model outcome.
These are offline observer commands. They do not address a printer.

Use the same pinned inputs, Python environment, bootloader and AVR tools as
above. Run each command in its own process with assertions enabled. Keep the
output directory outside both trees. The boot paths model immediate I²C replies,
ADC 977, EEPROM read stalls and the handoff register state. The saved X44 bank
comes from the recovery panel test. The additional simulated commissioning record
is built in RAM by [joint_bank.cpp](joint_bank.cpp). The two jog checks
use actual button contacts and allow the ordinary host command to end the jog.

```sh
set -eu
out=$(mktemp -d)
SHA=12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1
python3 joint_start.py "$FW" "$NEW" "$BOOT" "$OBJDUMP" --shifted
python3 joint_jog.py "$FW" "$NEW" "$BOOT" "$OBJDUMP"
python3 joint_jog_rx.py "$FW" "$NEW" "$BOOT" "$OBJDUMP"
python3 timer3_pending.py "$NEW"
python3 joint_phase.py
python3 solo_age.py "$NEW"
python3 solo_drain.py "$FW" "$OBS" "$NEW" "$SHA"
```

[The phase test](joint_phase.py) checks historical injection offsets against
two observed start phases and their fixed-instruction prescaler families.
[The Z test](solo_age.py) includes the saturating clock update. [The E test](solo_drain.py)
invokes the Single interval checks and exercises five real drain call sites.
These local bounds have entry and competing-service conditions.

[The warm replay](joint_z.py) uses the 98 mm/s input, 1 ms ACK batches and
initial PWM phase zero. Arguments after the four pinned inputs are the first X
knot in mm, optional preceding COMPB residue and boot q, then optional compensation
phase. Without the residue and q the prepared fixture starts both counters at
zero. Thermal demand, initial queue, mesh and sensor 512 are prepared. The
boot and warm runs do not constitute a single continuous execution.

```sh
run_joint_solo() {
    python3 -u joint_z.py "$FW" "$OBS" "$NEW" "$SHA" "$@"
}
for knot in 17 18 19 20 45 47; do
    run_joint_solo "$knot" >"$out/warm-$knot.log"
done
for q in 14528 15296; do
    run_joint_solo 19 0 "$q" >"$out/knot19-$q.log"
    run_joint_solo 47 512 "$q" >"$out/knot47-$q.log"
done
run_joint_solo 8 0 14528 >"$out/knot8.log"
run_joint_solo 45 768 14528 >"$out/knot45.log"
for phase in 29 91; do
    run_joint_solo 19 0 14528 "$phase" >"$out/coincidence-$phase.log"
done
```

[Epoch accounting](joint_analyze.py) checks every Timer1 epoch against both
the previous TOP and the physical Z rises. [Two-block windows](joint_z_windows.py)
report exclusive CPU time, including carry, RX service, masks and ADC restarts
around each overflow. The original opportunity check is unchanged by default.
The new opt-in check reports both its local estimate and a separate bound that
carries forward the wire floor through unused opportunities. It covers the
first earlier selection with all previous decisions intact. It cannot cover a
missed selection. Run the separate branches even if the unshifted trace passes.

```sh
run_joint_solo 19 0 14528 --fault >"$out/fault.log"
run_joint_solo 19 0 14528 --sweep >"$out/branch-14528.log"
run_joint_solo 19 --sweep >"$out/branch-19.log"
for phase in 29 91; do
    run_joint_solo 19 0 14528 "$phase" --sweep >"$out/sweep-$phase.log"
done
python3 joint_review.py "$out" --expect-loss
```

[Normal ACK timing](joint_fault.py) checks through the fifth byte position
including the firmware DOR flag. [The earlier ACK poll](joint_loss.py)
stops at the first read after a loss or at the last of 22 reads. The other
two sweeps use packet 150 and check 22 bytes through the coincident ADC and
compensation tick. [The independent reader](joint_review.py) requires exactly
640 unique phases for each of the five logs. It checks the common offsets, both
timing boundaries and corrupt-record controls. Without `--expect-loss` it exits
nonzero on this known failure. The option only verifies reproduction of this
historical defect. It does not qualify a new application.

#### Transport stop after the Z and RX collision

[The stop observer](joint_terminal.py) takes the same inputs as the first
`--fault` run above, replacing that option with `--terminal`. It branches at
ACK 150, at every offset from 282 through 319 inclusive. It checks all 22
byte positions against the peripheral records, including the missing byte
and the following DOR in each of the 36 failing branches. Both adjacent
controls must remain operational through the observation window.

The observer follows the actual foreground call from `serviceTransportFailure`
to its return address. Once transport fault 3 is stored, the abort can clear
the planner in one transaction. Each metadata store is checked against its
instruction, address, value and interrupt mask. The only extra foreground
TIMSK0 owner is the masked `resetClock` instruction. The duty and pin checks,
lease mask stores, motor lock, direct slot, pending steps, cancelled Advance
lead and timer wait are verified separately. Axis and E pulses are counted
from the actual FIFO loss. These checks cover a terminal stop on #2992. They
do not establish uninterrupted printing, restart or a general response bound.

#### Isolated admission experiment

[Rebuild and gate check](joint_gate.py) takes the clean reference checkout,
the #2992 archive and the path to the pinned Arduino CLI, in that order.
Run it with Python 3.11 or newer in the #2992 Arduino AVR environment.
It applies the single NOP and the two corresponding checker changes to a
temporary copy, runs all 14 exclusion tests, builds RF2000-X44 only and
checks the linked Timer1 graph. The HEX, symbols and complete text listing
are pinned. Only the object header with path-dependent debug section offsets
is excluded from the listing check. The temporary build is discarded.
The cost comparison excludes nested interrupts.

[Local comparison](joint_extra.py) is limited to a separately linked diagnostic
input. No experimental binary is in Git. For reproduction, use the same pinned
Arduino compile, RF2000-X44 profile, ATmega2560, recovery linker script, balanced
16 LTO partitions and 26 December 2026 build date as #2992. First reproduce the
original HEX byte for byte. In a separate local source copy add exactly one
NOP immediately before the first CLI after SEI and NOP at the temporary
TOP 61000 in Repetier/HAL.cpp. Keep the separate pending-E test. The diagnostic
expects the unchanged listing format from avr-objdump -h -d -S -C -z and the
symbol table from avr-nm -a -S -C. Set LOCAL to the parent of the RF2000-X44
directory containing those files and build/Repetier.ino.hex.

```sh
for mode in local-cut local-sweep local-whole; do
    python3 -u joint_extra.py "$FW" "$OBS" "$NEW" "$SHA" "$LOCAL" "$mode" >"$out/$mode.log"
done
```

The alternate HEX, listing body and symbols have separate pins. INPUT and
JUNCTION identifiers still describe the reference fixture. Never use these
logs as CI results. The two warm runs load the alternate program before the
first simulated instruction and translate displaced observation points.
Old cost classes are retained as comparison checks only. The local cut
uses the real reference execution through entry to the second Timer1
service. Only this one invocation and its nested children execute alternate
code, preserving the incoming SRAM, register and peripheral state. It ends
before returning to the interrupted foreground. Neither method replaces
the required new linked proofs and integration CI.

### Automatically linked three-opening Solo comparison

Use the same #2992 inputs (`FW`, `OBS`, `NEW`, `SHA`), tools and environment
as above. Set `THREE` to a separate clean checkout of
`d2be5cec649a1002d8c705218560e2c287bae441`, `CLI` to the pinned Arduino CLI,
and `out` to a fresh scratch directory outside the checkouts. All programs
below run offline. Keep assertions enabled and use one process per case.

```sh
python3 joint_build.py "$FW" "$NEW" "$CLI" "$out/two"
python3 joint_build.py "$THREE" "$NEW" "$CLI" "$out/three"
PYTHONPATH="$OBS/tools/task0032" python3 test_adc_tail.py
python3 -u joint_n106.py "$FW" "$OBS" "$NEW" "$SHA" "$out/two" >"$out/old106.log"
python3 -u joint_z.py "$FW" "$OBS" "$NEW" "$SHA" 19 0 14528 --fault >"$out/old169.log"
for trial in N106 N169 x8 x19 x19r x45 x47 x47r phase29 phase91 zero17 zero18 zero19 zero20 zero45 zero47; do
    python3 -u joint_three.py "$FW" "$OBS" "$NEW" "$SHA" "$out/three" "$trial" >"$out/$trial.log"
done
python3 joint_witness.py N106 "$out/old106.log"
python3 joint_witness.py N169 "$out/old169.log"
for trial in N106 N169; do
    python3 joint_packet_log.py "$trial" "$out/$trial.log"
done
python3 joint_ledger.py "$out"
```

[joint_witness.py](joint_witness.py) requires exactly the historical losses
and verifies the last observed byte, status and overrun times. Its success
only means that the old fault was reproduced. The [new packet check](joint_packet_log.py)
requires ordered, complete sweeps with strictly positive slack. The
[ledger](joint_ledger.py) checks for agreement between observations of
the same full trace before counting it.

[joint_build.py](joint_build.py) selects the RF2000-X44 profile and normal
automatic linker. The older two-opening comparison uses a temporary copy
of #2992. The three-opening program builds from the candidate sources.
[The observer](joint_auto.py) pins each alternate HEX, symbol table and
listing body to the three-opening build and checks the new ELF against the
generated IRQ report. It checks all Timer1 landmarks, initialized SRAM and
the two serial handlers before running the trial. The CI identifiers in
the original INPUT lines still name the reference fixture.

[The two N cases](joint_three.py) repeat the corresponding packet from
the changed program's own ACK history, using the original 1 ms polling
interval. N106 adds 13,024 clocks before the sweep. N169 adds none.
Each child verifies two preceding deadlines and all 22 UDR reads for
its packet. The 14 remaining cases run the entire stream and drain.
An early stop at the critical read cannot stand in for the full stream.
These finite comparisons do not close H2 or qualify a flash image.

[Observed packet windows and checksums](three-opening.md)

The relinked uncalibrated boot gives q = 15,040 at timer phase zero.
Keep the previous 14 cases to compare like inputs. Additionally run the
two warm projections below. These project only the counter phases.
The uncalibrated startup itself must reject the heat command.

```sh
for trial in cold19 cold47; do
    python3 -u joint_three.py "$FW" "$OBS" "$NEW" "$SHA" "$out/three" "$trial" >"$out/$trial.log"
done
python3 joint_ledger.py "$out" --with-cold
```

### Solo Advance and Timer1 timing on the automatic build

Use the preceding three-opening build and the same clean candidate checkout.
Supply the absolute path to this harness directory as `R`. Run the following
from a new report directory outside both trees and the build output.
`AUTO` is the absolute path to the `three` directory from joint_build.py.

```sh
for check in host advance energy nested chains bounds; do
    python3 "$R/joint_motion.py" "$THREE" "$AUTO" "$check" "$check.json"
done
python3 "$R/joint_motion_compare.py" "$NEW" "$AUTO" .
```

[The linked tests](joint_motion.py) check actual E pulse times, pending
steps, nested service of the Z correction, physical scheduling and the
foreground timing used in the rearm calculation. [The comparison](joint_motion_compare.py)
pairs the reports with their #2992 counterparts by input and observed
work. The response bounds assume an enabled compare and continuously
eligible E debt. A deliberately held reverse singleton is outside that
assumption. The replay cannot set a mechanical or global timing limit.

### Full reference replay

Omitting `--single` preserves the four-board interval and domain checks. Use that scope for cross-board comparisons. A Single result covers only RF2000-X44.

```sh
SHA=12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1
python3 bridge.py "$FW"
for check in timing domain intervals profile98
do
  python3 startup_refill.py "$FW" "$OBS" "$NEW" "$SHA" "$check"
done
for port in X19 X44
do
  for supply in edge late
  do
    python3 startup_refill.py "$FW" "$OBS" "$NEW" "$SHA" "$port" "$supply"
  done
  for seed in 0 204
  do
    python3 timer3_prefix.py "$FW" "$OBS" "$NEW" "$SHA" "$port" first "$seed"
  done
  python3 timer3_prefix.py "$FW" "$OBS" "$NEW" "$SHA" "$port" aligned
done
```

The two refill points differ by 500 host clocks. Run through drain and compare the real acknowledgement, publication and E output. The timer replays instead stop after 44 new receiver reads. They run the full prefix, then branch at a common observation point into 27 wire phases. Each first-wrap selection repeats with released inputs, Pause, OK plus Back, and all 11 inputs asserted. The pulses are shorter than the foreground debounce interval. Seed 204 is deliberately artificial. The aligned selection projects earlier PWM and counter history into a warm fixture. These checks cover no physical reset-to-print path, continuous arrival domain or complete command execution after the probe.

For the #2988 reference, use the four historical inputs from the packet section. Run [timer3_prefix.py](timer3_prefix.py) with each port and each of `first`, `zero`, `early`, without a seed. Use [timer3_z_age.py](timer3_z_age.py) with just those four inputs and separately with `--clock-only`. The latter tests standalone physical Z clock increments. The main run excludes certain age histories only for the specific late X19 replay.
