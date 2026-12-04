# Foreground renewal and stack after the first Z-scan fit

The linked baseline is Canonical #1883 artifact 15871107918, tested merge `73423f514c995be735e607614b561d6144ab946b`, SHA-256 `c5f27fde91a7955cc19af2f1c2e3b69521eb613d09fc73d4f7a2535de3fa384f`. All replay runs below use the RF2000v2 firmware, healthy stationary Timer1, admitted warm bed target and declared guarded-motion prehistory. Only the linked instructions perform pressure capture, ADC reads, serial and LCD service, and writes to the actual simulated heater and watchdog timers. [Linked baseline and retained image inputs](../canonical/README.md)

## Blocking foreground work

| Condition | Added foreground action (ms) | First fit return to bed lease write (ms) | Actual bed lease interval (ms) |
| --- | ---: | ---: | ---: |
| Bed mesh, naturally due four-row display | 39.7665 | 43.865 | 138.891375 |
| One-point offset, naturally due four-row display | 39.751 | 43.8369375 | 139.1086875 |
| One-point offset, M117 arrives during fit | 39.8876875 | 42.84925 | 141.4300625 |
| One-point offset, M360 arrives during fit | 42.9079375 | 46.1528125 | 144.61575 |

Both natural redraws begin after the first fit. The thermal flag is posted during the display transfer. The unmodified foreground consumes it only after the full frame. Each redraw emits 168 LCD enable pulses into the modeled GPIO. Both host cases traverse the actual linked RX ISR and execute the admitted command in foreground. The bed lease and Timer5 progress permission renew successfully in every table row. These values are observations for the specified phases and initial conditions. [Natural frame on bed mesh](lcd/mesh-after-fit-redraw.json) · [Natural frame on Z offset](lcd/offset-after-fit-redraw.json) · [M117 run](host/m117.json) · [M360 run](host/m360.json)

The drivers `lcd/replay.py` and `host/post-fit-host.py` accept the exact checkout, image ZIP, extracted RF2000v2 ELF and shared `lcd/capture.json`. Natural redraw cases use the 268 ms initial panel age, compensation countdown 20, `--align` and the respective scan owner. Host cases use their recorded command and wire-start cycle. The exact member hashes are verified even when using the lean restored image ZIP. Peripheral prehistory is a warm fixture, including the selected T0 pointer used by the stock display temperature fields.

## Preconditions for a general lease bound

A healthy warm ADC can complete within 1,792 clocks, including ADC clock phase. The linked worst response and no-loss Timer0 COMPB lattice ensure one successful conversion per two compares under the recorded stationary IRQ and foreground-mask premises. For RF2000/RF2000v2, that yields an upper bound of 1,054,003 clocks, about 65.875 ms, between publications for one channel. Reserving the prior sample within 34.22075 ms of its temperature tick is sufficient for a distinct new publication by the following tick. This sufficient condition needs more work when composed with the general first-fit bound of 49.1290625 ms. The ADC batch-start freshness guard also leaves a separate 17.7248125 ms from reservation to consume in this composition. [Conditional cadence calculation](adc/conditional-adc.json) · [Calculator](adc/conditional-adc.py) · [ATmega2560 datasheet](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf)

Synchronous M3900 services temperature inside its wait loop. Its ordinary foreground parser still owns RX consumption in the enclosing command loop. The linked warm quiet fixture renews across the fit. Under the modeled receive capacity boundary, the firmware instead enters its intended terminal communication state, discards the scan and revokes heating. Admission of a loss-free host stream across that wait is a separate premise from maintaining thermal control during ordinary foreground load. [Synchronous wait and ADC diagnostic package](adc/postfit-m3900-adc-1883.tar.xz)

## First-fit stack

The combined foreground and nested IRQ envelope is 1,270 / 1,274 / 1,274 / 1,270 B in RF1000 / RF2000 / RF2000v2 / X44 order. RF2000v2 has the smallest conditional remainder at 799 B during either caller's numerical fit. The proof uses the linked ownership and nesting premises, including the 129 B Timer1/COMPB envelope, and accounts for wider foreground call contexts. [Stack proof and reproduction](stack/README.md)

## LCD row service candidate

The scan-specific normal LCD renderer checks for real posted thermal work between complete rows and invokes only the existing temperature pass. A pre-existing terminal or communication error stays with the ordinary fault owner. A thermal fault newly latched during row service returns from the normal renderer, then the outer renderer displays the emergency page. The panel test covers idle refresh, a posted tick during a scan, communication error already pending and the terminal thermal transition. All four panel profiles pass.

The local native RF2000v2 candidate from parent `73423f51` with the LCD change, diagnostic commit `11e26597d61e9015dc6e688d0f608a510da4c513`, completes the same naturally due redrawing fixtures. The candidate writes the new heater and progress leases during the redraw, and all 168 enable pulses are still present. The time from fit return to the bed lease write drops to 14.360125 ms for bed mesh and 14.31275 ms for Z offset. Intervals between the actual bed writes are 109.3326875 and 109.204625 ms. The candidate runs used the documented native recovery build with the same phase arguments and `--finish-redraw` to observe the rest of the frame. [Bed mesh](row-service-native/candidate-mesh-lcd.json) · [Z offset](row-service-native/candidate-offset-lcd.json)

These runs target the blocking normal LCD path. The whole-program thermal and stack proofs, synchronous host-wait envelope, arbitrary ADC freshness/joint service and physical acceptance remain open. No physical equipment was involved.
