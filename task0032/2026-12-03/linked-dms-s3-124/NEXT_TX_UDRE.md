# Next concrete step: actual TX/UDRE on the existing CPU

Source pin: `224399a8efcd2eaf10c33fa5f481d35e057ec535` (`ai-firmware-review`, S3.124).
Read-only research, 2026-12-03. The exact integration CI was still pending when requested; this note claims no new test execution or approval.
Apply only after the current checkpoint's exact CI and retention gates. Same sole worker, same interpreter/main/stack/IRQ engine; `releaseProof=false`, FLASH FORBIDDEN.

## 1. Existing attachment points

| Source | Current fence / necessary extension |
|---|---|
| `tools/task0032/usart_rx.py`, `UsartRx.status` | Hardcodes `0x20` as idle TX. Keep the existing RX FIFO/event semantics; compose live RX and TX bits in one USART register owner instead of two competing owners of UCSR0A/UDR0. |
| `tools/task0032/nested_e_linked.py`, `NestedE.read/write` | USART reads currently require `rx_active`; all writes to `0xc0/1/2/4/5/6` reject. Route UDR reads to RX, UDR writes to TX, UCSR0B reads/writes to the shared mask owner before generic MMIO handling. |
| Same file, `boundary`, `begin_rx/finish_rx`, `run` | Reuse the actual vector/caller/RETI machinery for `__vector_26`; add TX context and whitelist, actual writes, cycles, preserved registers/SREG/far state/stack and unchanged motion owners. No host call to `transmitInterrupt()`. |
| `tools/task0032/foreground_fixture.py`, `Foreground.boundary` | Pending26 is UDRE0 AND UDRIE0; admission still requires SREG.I and the existing deferral/priority rules. Select after RX at main and at the Timer1 CMP window, after vectors 21/22/23/25. Preserve Timer1 self-mask, one instruction after RETI and nonnesting lower handlers. |
| `NestedE.now/boundary`, trial loop | Advance TX events on `entry + c.cy`, including during masks/other IRQs. Include TX completion in next-event/unfinished/end conditions; never make hardware advancement depend on servicing vector26. |
| `Foreground.report`, `WarmPeripherals`, `receiver_result` | Existing cases require TX head=tail=0 and UCSR0B=0x98. Retain those old-case fences. New TX cases require head=tail at the actual cursor plus drained hardware and UDRIE cleared. Keep prior complete diagnostic objects exact. |
| `tools/avr-motion-diagnostics/linked_motion.py`; `research/task0032-step-output/linked_timer1.py` | Existing pinned CPU charges STS/ST/STD before `write`, at instruction end; LDS/LD reads occur one charged cycle before instruction end. Observe those hooks; do not modify instruction timing or install a second CPU. |

## 2. Narrow hardware contract

Primary source: [Microchip DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf), §§22.6.1, 22.6.3, 22.6.5, 22.10.1–3; interrupt table §14.

| Data-space register | Required ownership |
|---|---|
| UCSR0A `0xc0` | RXC7, TXC6, UDRE5, FE4/DOR3/UPE2, U2X1/MPCM0. RX error association remains with the RX FIFO entry. |
| UCSR0B `0xc1` | RXCIE7/TXCIE6/UDRIE5/RXEN4/TXEN3; fixed mode keeps lower bits zero. Runtime publisher/consumer only alter UDRIE. |
| UCSR0C `0xc2`; UBRR0L/H `0xc4/0xc5` | Firmware's warm fixed values `0x06`, `3/0`: 16 MHz, 250000 baud, 8N1; 64 CPU clocks/bit, 640/frame. Reject live reconfiguration initially. |
| UDR0 `0xc6` | Reads consume RX; writes target a separate TX buffer. These must never share one data latch. |

- Hardware has a TX holding buffer and shift register. Buffer-to-shift transfer occurs when idle or after the preceding stop bit; record UDR acceptance, shift start and frame completion separately.
- UDRE means holding-buffer space; vector selection does not clear it. A UDR write clears it until transfer to the shifter. A write while UDRE=0 is ignored by hardware; the strict supported firmware path should reject/report such a violation.
- TXC becomes set after the final frame with no buffered successor; it clears by W1C or TX-complete vector acknowledgement, not merely by UDR write. TXCIE/vector27 are outside the selected runtime profile.
- Clearing TXEN takes effect after pending output drains; initially reject that unsupported runtime transition rather than invent immediate cancellation.

**Open timing inputs:** idle UDR-to-shifter latency, baud-divider phase, exact CPU-store/peripheral-edge ordering and flag visibility are not established by this byte-level model. Declare deterministic hypotheses and boundary rejection/sensitivity tests; do not silently select favorable equal-cycle order. Preserve existing RX detector/read-order uncertainty. USB bridge timing and host receipt are separate.

## 3. Actual firmware paths and gates

- `Repetier/UsbSerial.cpp/.h`: 64 allocated / 63 usable TX bytes; one foreground head publisher, nonnesting UDRE tail consumer. `write`, `tryWrite`, `tryWriteSpan` publish payload before head and then call `armTransmit`; capture actual bytes, head store, `txPublished_` and UCSR0B store.
- `armTransmit`: snapshot UCSR0B, enable only when UDRIE was off and tail differs from the published head. Preserve and test publication/drain/disarm/wake interleavings; do not replace this with unconditional wake.
- `transmitInterrupt`: empty path disables UDRIE and writes no UDR; nonempty path writes exactly one byte, advances tail, and may clear only the resend quarantine bit at `resyncTxMarker_`. Allow these precise writes, not arbitrary USART/SRAM mutation.
- `transmitRetired` counts software-ring retirement. `flush` waits only for ring empty; neither proves wire completion. `write` has budget4096, `flush` UINT16_MAX; masked/full or exhausted waits latch `blockingTxFailed_`.
- `Repetier/GCodeInput.cpp`: `serviceTransportTx` services the ACK intent and independent TX-retirement deadline; `readFromSerial` orders ACK/recovery/read visits. `Commands.cpp::serviceTransportFailure` owns terminal escalation. Retain these real calls on the shared CPU; no synthetic ACK or host progress.
- `Repetier/EepromZoneAvr.cpp::DiagnosticHistory::service` refuses ordinary history output during busy printing/queued motion. Do not bypass this gate to manufacture a convenient TX producer.

## 4. Smallest reviewable increment and completion criteria

1. First qualify the hardware owner with directed register histories: empty→shift→buffered successor, full-buffer write rejection, mask-off hardware progress, level-sensitive UDRE, terminal TXC/W1C, equal-cycle boundaries and time-advance partition invariance. Include simultaneous RX status/read and TX write independence.
2. Then run one declared warm TX-ring drain per board in the existing actual main/IRQ replay, plus an initially empty enabled-UDRE control. Seed head/tail/payload/`txPublished_` coherently as explicit prehistory; execute every UDR write/tail/disarm through the real vector. This establishes consumer execution, not foreground publication.
3. Use finite fixed RX schedules that actually overlap TX on that shared clock; preserve RX FIFO2 evidence and completed main/thermal/DMS witnesses. Report the observed overlaps; an early warm TX drain does not itself overlap the later 120-ms DMS transaction.
4. Cover hardware carry-in (shifter and holding buffer), ring wrap and final empty IRQ with small independent component cases. Actual foreground publication/wake requires a real supported producer path and its own witness; do not inject software TX bytes midway through a purported main trace.
5. Successful linked end: software head=tail; UDRIE=0; holding buffer and shifter empty; each in-trace accepted byte has one ordered UDR handoff and completed frame; declared hardware carry-in is accounted separately. No duplicate/lost byte, RX corruption, stale TX interrupt or invented early wire completion. Account final empty UDRE entry explicitly.
6. Preserve actual caller restoration, IRQ priority, stack peak, all motion/thermal/watchdog fences, real RX consumption and DMS provenance. Compare full old objects and all 40 firmware/recovery files; exact four-board canonical/native/pair/supplemental CI and retained source/raw reports remain required.

## 5. Existing tests to reuse, with their limits

| Entry | What it already supplies |
|---|---|
| `tests/serial-protocol.py` + `tests/usb-serial.cpp` | Current-source extraction; startup, ring wrap/full rejection, all TX-span cursor/occupancy/size combinations, ordered manual UDRE consumption and empty disable. These calls are host fixtures, not wire timing. |
| `tests/serial-protocol.cpp`, `stage-*` / `replay-*` | Actual current framing/ACK/loss/recovery/dispatch behavior. Keep the later command/ACK work separate from the first hardware/drain increment. |
| `tools/task0032/current-transport-linked.py` | Same-artifact RX/UDRE path sets and bounded writer instruction loops; exact ELF/disassembly pins. Bounds exclude pending-to-entry latency/preemption. Reuse its current vector paths, not historical fixed 73/74-cycle claims. |
| `tools/task0032/tx_wake_model.py` | Exhaustive abstract wake interleavings under stated single-owner premises; not instruction timing or payload proof. |
| `tools/task0032/tx-ack-replay.py`, `tx-blocking-preflight.py`, resend preflights | Historical candidates/controls; inspect their source pin/rewrites before reuse, not current-image evidence by filename. |

## 6. Subsequent command/ACK qualification

After real TX progress is qualified, add actual supported ASCII/Binary command admission, one ACK intent, queue/backpressure, resend marker and retirement watchdog cases on the same engine. Track offered RX, UDR reads, accepted frames, command publication/dispatch, planned/executed motion, TX publication/handoff/wire completion separately. ACK is not execution or host receipt. Preserve malformed/unsupported rejection and terminal failure behavior. A <200-ms trace cannot prove 2000-ms ACK/resend/no-retirement deadlines, host retransmission history, sustained 20000 RX B/s or global response bounds.
