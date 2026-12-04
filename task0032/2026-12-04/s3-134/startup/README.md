## First PWM response during a normal cold start

The first fresh COMPB flag has no preceding PWM handler. Until the normal boot display starts drawing its first glyph, there is also no admitted motion, heating request or E debt. The AVR can receive host bytes during this time. Timer0 overflow and both UART directions are included.

At admission the cold timer has a stable OCR0B of 64. The S3.134 initialization and register-phase replay cover every Timer0 counter and /64 divider phase, including a flag coincident with the selective clear. The next PWM target must be written strictly before 4,032 cycles have elapsed after the fresh flag becomes visible.

The exact S3.134 push `943a7625fef6fa1ccc6c2e1f0250bd2369956d7d` is bound to canonical run #1876, artifact 15868192766, SHA-256 `a54610846f3c6150d2771aa126c3d82a5367370a0bd48a16a306517ef4d30d31`. All four unrestricted-counter cold Timer1 bodies are bounded by 640 cycles. The four boards pass 184 concrete idle cases and eight mutation controls in total.

| Board | First fresh flag to OCR0B write, CPU cycles | Margin to last permissible cycle |
| --- | ---: | ---: |
| RF1000 | 2,413 | 1,618 |
| RF2000 | 2,827 | 1,204 |
| RF2000v2 | 2,827 | 1,204 |
| RF2000-X44 | 2,504 | 1,527 |

### Exact-image check

The certificate uses the existing linked vector-17 graph and A73 AVR constant transfer. A load acquires a known value only for the documented cold fields and the two timer masks. Values on different incoming paths are joined conservatively. DWARF identifies the active queue pointer and count, direct task, MotorWake ready mask, scan and homing flags, emergency lock, lead and relaxation fields. Their cold values are zero. The driver initialization resets MotorWake before Timer1 starts. Motion admission and compensation are idle on this path. A calibration publication with no pending E steps cannot start Timer0 COMPA. The new heater clock has no enabled Timer3 lease.

A first pass permits arbitrary TCNT1 values and an already pending or newly observed Timer1 flag at every flag sample. Its full non-nesting idle-handler bound establishes the time available before another compare. A second pass applies this independently justified counter range and flag state to the actual clamp instructions. All complete paths program temporary TOP 61,000, then 3,000, leave the remaining wait zero, and restore Timer1 admission. The restricted stock interpreter also executes the actual ISR with sampled byte-carry phases, stale and ordinary incoming TOP, and both correction-clock skip states. These concrete runs check the graph calculation independently.

The first Timer1 dispatch can be stale. A long phase-correct /64 startup timer precedes CTC ownership. The straight-line configuration bounds its entry counter even if the old compare flag was already pending. With I enabled, each intervening instruction may be separated by a complete lower-priority ISR. With I disabled, the bound charges the following foreground blackout instead. Later CTC events use the ordinary 3,001-clock period. The sum of the largest admissible entry counter, one complete idle Timer1, and a subsequent foreground interrupt closure stays below 3,000. Therefore a second Timer1 cannot precede a PWM that is already pending during or before that dispatch. A PWM that first becomes pending after a Timer1 return starts a new case and may meet the next dispatch.

The final bound includes an entire lower-priority carry, two foreground closures including their resumed instructions, one full Timer1 and the current PWM vector through the OCR0B write. The A73 Timer3 clock, valid object and nonterminal foreground premises apply. There is no older PWM handler on this first flag. One normal boot glyph invokes lcdWriteByte nine times. Four of its linked 320 µs delays alone take at least 20,476 CPU clocks. This exceeds one complete Timer0 revolution plus the worst first response independently of millis or overflow count. The proof therefore covers all cold counter/divider phases on the normal boot-display path before ordinary command admission. Recovery, reset, foreground that intentionally disables PWM, and warm print recurrence have different entry conditions.

The three scripts cold_first_flag.py, cold_idle.py and independent_idle.py run from this directory. Supply the canonical ZIP, exact tested SHA, verified ZIP SHA-256, corresponding source checkout, directory containing the archived pwm-fresh-admission-s3133 graph_adapter.py, and output JSON. Use Python with NetworkX, readelf on PATH, and assertions enabled. The optional --preflight mode is only for checking the graph/cost method against an older image whose startup flag may be stale.
