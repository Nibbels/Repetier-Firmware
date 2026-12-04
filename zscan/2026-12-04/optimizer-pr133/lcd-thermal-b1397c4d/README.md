# Z-scan thermal service during LCD redraw

PR #133 head `ad852be0ef2e0c683b06f87ed24e53ed1876647b` incorporates the main branch through `08f0646f5ef908519e28084682b695f7d5085530` with merge `2f321c1f0c77491e76b9c91f98e2e87e2e0e8af5`. All three GitHub workflows passed for the exact test merge `b1397c4df76048382b400435ec729c663ae0475e`. [PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) · [Canonical #1886](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47407593133) · [Native/CMake/pair #322](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47407593884) · [Supplemental #842](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47407593103)

- Canonical artifact 15881913979, ZIP SHA-256 `7b165e715da6fe3678b4f7468ca9da2d79b3eab41600f8bd597649cbe2dd3895`.
- Native artifact 15882486757, ZIP SHA-256 `f08f7445451bf102cba9e6c8a814a58ed003aaa159a922c638a51a55d4762df1`. The verified pair report resolves all executable differences on each board. [Pair comparison](native-pair.json)

## Display and positive grants on the hosted image

The normal renderer is cooperative while a scan is active. Between completed rows it consumes only an actual temperature flag and services it through the ordinary temperature pass. A pre-existing transport or terminal fault stops the normal frame. A newly latched thermal fault unwinds the normal renderer before presenting the terminal page. The panel test covers this behavior as well as an idle normal frame on every supported panel geometry.

| RF2000v2 scenario | #1883 fit return to bed lease write (ms) | #1886 fit return to bed lease write (ms) | #1886 actual bed lease interval (ms) |
| --- | ---: | ---: | ---: |
| Bed mesh with naturally due redraw | 43.865 | 14.360125 | 109.3326875 |
| Z offset with naturally due redraw | 43.8369375 | 14.31275 | 109.204625 |
| Z offset with M117 arriving during fit | 42.84925 | 13.314625 | 111.8503125 |
| Z offset with M360 arriving during fit | 46.1528125 | 46.1448125 | 144.5975 |

Every display case preserves all 168 enable pulses for the four 20-character rows. Timer3 and Timer5 renew during the redraw, with a freshly published bed sample and a real thermal decision. M360 runs as a separate ordinary report and renews after its output. The cases have isolated, admitted warm scan state and selected ADC and foreground phases. They establish the recorded intervals for those inputs. [Bed mesh](bed-mesh.json) · [Z offset](z-offset.json) · [M117](m117.json) · [M360](m360.json) · [Before the change](../sync-73423f51/post-fit-service)

## Resources and linked timing

The four-board raw Flash cost is 124 bytes each relative to #1883, with zero change in global SRAM. Both recovery reserves pass on each board. The linked worst foreground path adds 112 bytes of stack on RF2000v2 in the conservative A73 diagnostic, leaving 285 bytes after the 129-byte nested IRQ allocation. During the shared numerical fit at least 799 bytes remain on that board. [Native resources](resources-native.json) · [A73](lcd-canonical-1886-a73.tar.xz) · [Fit stack](fit-stack-1886.tar.xz)

The 1–5000 steps/s guarded transition again establishes regular Timer1 idle no later than 74,201 clocks after final validation RETI. The maximum is 4.6375625 ms. The first eligible final pressure conversion starts later. The A73 foreground mask ceilings, response composition for heater expiry and armed-to-commit checks match the previous profiles under their linked ownership premises. [Timer1 composition](compose-1886.json) · [Timer1 reproduction](timer1-transition-1886.zip) · [ADC arbitration](adc-arbitration.json)

## Reproduction and limits

The full hosted ZIP is pinned above. The lean reconstruction from [retained inputs](images/image-manifest.json) verifies the exact member hashes with [the pinned reconstruction tool](../linked-inputs.py). Its container SHA-256 is `d5b9f587dd69041ab483611ab929d8fe64ba210c465df7b27acb4aa934db7664`. The A73 and fit-stack wrappers were checked against both ZIPs. `lcd.py` reproduces the natural-redraw cases with `--owner bed-mesh` or `--owner z-offset`, `--align`, `--finish-redraw`, initial LCD age 268 and initial compensation countdown 20. `host.py` reproduces M117 with `--lease-during-display` and M360 with `--host M360`. Pass the retained [transport report](linked-transport.json) via `--transport-report` when running the host cases from the lean ZIP. Each driver checks the tested repository and linked image members. [Capture](capture.json)

The long synchronous host-output slices and ADC freshness at arbitrary consecutive thermal phases still need joint workload admission and timing bounds. Whole-firmware release and physical acceptance remain open. No hardware runs were performed.

The 292 numerical cases and four fixed-trace cases were rerun on #1886. Their result fields and phase sequences are bit-identical to the reviewed baseline. The conditional first-fit bound remains 49.1290625 ms. The limit on age at fit entry plus time from return to the next actual bed grant remains 150.775625 ms for RF2000 and RF2000v2. The ADC publication and consecutive-read sufficiency conditions are identical to #1883 across all four boards. [Elapsed composition](fit-elapsed.json) · [Fit replay](fit-proof.zip) · [Combined ADC reproduction](conditional-adc-1886.tar.xz)
