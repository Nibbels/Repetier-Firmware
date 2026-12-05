# Exact #1939 host and thermal endpoint replay

Source f92f669bb8194ec1ef8c6edde355e3cec989eee9, Repetier subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7, canonical artifact 15935388228 SHA256 2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8. RF2000v2 exact ELF SHA256 eb6c5e217f6aa7957045389d744283a6c1ba9c000607de3758d1e75915031d3b. No firmware change; Task0032 owns integration. ReleaseProof=false.

## Completed initial cases

Exact archive-only push [99e9ae4e](https://github.com/Nibbels/Repetier-Firmware/commit/99e9ae4e3ff6f1106b08fe6892b79fd31d8381fa) [CI 47536767888](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47536767888): 4/4 successful. [Complete raw reports](initial-reports.tar.xz) (3248 bytes SHA256 1fcf2db02862985690b34e9180797db9681c3587097e5f27f1153f1e22cdae4d), downloaded and individual raw JSON SHA256 checked against job log. Exact executed script and workflow are in 99e9ae4e. Actual 9-point source replay capture, conditional warmed state with stationary Timer1, active bed only, prior DMS conversion and two settled samples as declared prehistory. Two genuine positive grants, two distinct sample reservations and consumptions, two progress grants, actual RX/TX, no coalesced COMPB or OVF in fixture. No arbitrary phase/host/operand or moving-path proof.

| Case | Heater grant interval | Progress interval | Second tick to reserve | Reserve to retire | Tick to progress |
|---|---:|---:|---:|---:|---:|
| panel HBS M360 | 2287924 | 2287375 | 710491 | 13709 | 724867 |
| panel ZOS M360 | 2304933 | 2305280 | 727994 | 13020 | 742577 |
| host ZOS M360 | 1623116 | 1623116 | 43998 | 12124 | 56789 |
| panel ZOS M117 | 1619244 | 1618695 | 43201 | 12124 | 55992 |

Clocks at 16MHz. Observed endpoints fit the sufficient #1939 stationary budget: reserve <=1019528, consume <=878473 and progress <=1597183 cycles (store endpoints, not clock snapshot redefinition). Second tick originated at 2158653; after first fit for HBS and host ZOS, during final tail for ZOS. M360 dispatch takes 685681/686401 cycles in panel paths; host ZOS retains one queued command, does not execute it. M117 activates one actual LCD row; in the three M360 cases no row was rendered during the measured window. Do not claim a display-inclusive worst-case proof from these cases. No RX loss; 5/21 bytes received. This confirms finite reachability of added report latency, not a deadline failure.

Individual JSON report hash/artifact:
- panel-zos-m117: 25b68d0a38aef3063bd2651180308983c8b696489698f970e5215479865d5a8f / 15940095736
- host-zos-m360: b9ec6f8dd8a927bc3169ae4c55b1ddc22c0c9f9c8e28c3c7ab6a5b3a285616ec / 15940085395
- panel-hbs-m360: b2af727aca809f79d2d460b7d70c2a91242821f17cd34f8b82c08515e593abe2 / 15939855719
- panel-zos-m360: 592cafc142cd5a413fafc57fab8731c1d52693f3f8faa1f838aa279c92b4d25a / 15939796658

## Active follow-up

Five additional cases select COMPB tick phases during fit and naturally due display age. Three use a **synthetic conditional** densified 24-point trace, with all original samples and last clearance endpoint retained. This is numerical capacity stress, not evidence that the actual physical path acquires those exact 24 points. Actual final DMS sample, fit, parser, UART, renderer and thermal decisions remain linked. Record actual relation between tick and fit, not the intended relation. Await actual CI outcome; no result asserted yet.

Prior [thermal contract](../thermal-service-f92f669b/README.md), [fit domain](../fit-domain-bound-s3151/README.md), [isolated M360](../m360-linked-1939-takeover/README.md). Still open: uniform admissible foreground and transport envelope, all live heater combinations, transition Timer0 chronology and four-image connected qualification.
