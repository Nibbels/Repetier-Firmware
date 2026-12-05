# ZScan takeover — linked M360 foreground witness (2026-12-05)

Status: active evidence-only work, releaseProof=false. Task0032/0039 retains production ownership. No production files or device settings changed, no hardware experiment or release authorization.

## Basis
- ai-firmware-review observed at 0578ee568b9e703b6b61ca631d08ba12ba8b66aa; Repetier tree 2028146ad51ed09c168a3e4a4c394c0505256ef7 unchanged.
- Canonical #1939: f92f669bb8194ec1ef8c6edde355e3cec989eee9, artifact 15935388228, ZIP SHA256 2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8. Downloaded and checked.
- Prior fit bound and joint budget: [fit-domain-bound-s3151](../fit-domain-bound-s3151/README.md). Inherited 282624 own clocks, not a new speedup. At takeover the previous executed-scripts archive contained only its first chunk; the missing chunks were not recovered. Do not treat it as a complete reproducible bundle.
- Prior #1939 [thermal endpoint contract](../thermal-service-f92f669b/README.md); keep reservation, consumption and grants distinct. Older [combined host witness](../stationary-timer1-rebind/result-stack-host-2d3b1643.md) is not current image evidence.

## New finite witness
Archive [m360-linked-evidence.tar.xz](m360-linked-evidence.tar.xz), 7504 bytes, SHA256 5249329c8021ef599fab77b8300bbf05ff7fedad945faa7f8698f60c47aef825. Includes exact executed Python script, JSON (including report bytes/ELF identities) and stdout. Script SHA256 cabc9ca1f5e64d544aa1e947086b90208d873fb195f3067538cb0c1384cab9f8; JSON SHA256 795acb6bb0971bb5e4faf1fc9a53e260f3da3a4d522a97cd6f4ea4aae781b41a. Script validates ZIP SHA and executed disassembly against HEX. Reproduce using its CLI with the above canonical ZIP.

| Board | Report bytes | No-RX cycles | Max cycles of four fixtures |
|---|---:|---:|---:|
| RF1000 | 1019 | 611006 | 611094 |
| RF2000 | 1138 | 687261 | 687349 |
| RF2000v2 | 1138 | 687261 | 687349 |
| RF2000-X44 | 1019 | 611093 | 611181 |

16/16 finite fixtures passed. Actual linked Commands::executeGCode, UsbSerial::write, RX and UDRE vectors. Synthetic settings-ready initial state with fixed chosen configuration. Explicit UART model at 250000 8N1, 640 clocks per byte; modeled IRQ entry cost. Report identical across traffic fixtures on each board. No thermal-service, manageTemperatures or serial-parser entry observed inside M360. With initially empty RX, 127 bytes retained; 128th sets lossFlags (81335/81336 clocks in this fixture). Initially 63 bytes plus 64 arrivals also retained. Overflow fixture is a negative control, not an accepted host traffic guarantee. No TX failure. Return can precede final wire drain. No Timer0/1/3/5/ADC or connected main-loop in this isolated experiment; NOT a thermal deadline violation or general WCET.

## Current obligation / restart
Commands::commandLoop suppresses ordinary host dispatch for host-started ZOS while its pending flag remains set. Panel HBS and panel ZOS allow normal command dispatch; M360 synchronous report has no thermal pump, unlike M205 field-progress service. A tick posted late during a fit can be pending when the next normal host command is selected. Do not add independent fit upper bound and M360 witness and call it a reachable deadline failure. Rebind the existing stationary-timer1-rebind/host-replay.py warm actual-main/peripheral fixture to #1939; verify source/layout and record reserve, consume, Timer3 grant, Timer5 progress, periodic posting/service phase, UART arrivals and loss. Establish panel and host scan admission separately. Include LCD/DMS path and phase extremes; no display refactor. Moving-to-idle Timer0 chronology and admitted host envelope remain open. No unconditional thermal proof yet. Work in archive only; coordinate any actual production fix with Task0032.
