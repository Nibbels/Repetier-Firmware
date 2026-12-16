# Task0039 · Herkunft der Bestandteile von #2935 und #1371

**Bestandsprüfung für die Entwicklung. Die Freigabe zur Verteilung bleibt offen.** Geprüft wurden die beiden [Push-Archive mit SHA-256 und Fundorten](Task0032-joint-closeout.md#belege-zum-integrierten-stand) zu [6c5ca6c2](https://github.com/Nibbels/Repetier-Firmware/commit/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880). Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/distribution_inputs.py) liest offline zuerst das Canonical-ZIP, dann das Native-ZIP. Er prüft beide Archiv-Hashes, CRCs, Summaries, ELF-, Map- und Bildprüfsummen sowie die vier nativen Eingabeberichte. Die interne SHA-256 im nativen Bibliotheksbericht gehört zum früheren Paarvergleichs-ZIP. Die Member wurden gegen die endgültigen Maps abgeglichen.

## Welche Teile in welchem Paket stecken

- In jedem Anwendungs-HEX liegt ein zusammenhängender Bereich ab Adresse null vollständig unter `0x3e000`. Beide Linkwege nutzen das Geräte-Startobjekt `crtatmega2560.o` und vier Bibliotheken. Aus dem Arduino-Core wird kein Archivmitglied eingezogen.
- Das Canonical-ZIP enthält trotzdem vier `core.a` und je Board ein zusätzliches HEX und BIN mit Bootloader. In allen acht Kombinationen entsprechen die Anwendungsbytes dem jeweiligen Canonical-HEX und die 7.454 Bytes ab `0x3e000` exakt den Daten der nativen Testdatei. Die BIN-Lücke ist mit `0xff` gefüllt.
- Das Native-ZIP enthält die Testdatei separat. Deren 21.017 Bytes einschließlich Zeilenenden ergeben [Git-Blob 68d2e18b](https://github.com/arduino/ArduinoCore-avr/blob/42fa4a1ea1b1b11d1cc0a60298e529d37f9d14bd/bootloaders/stk500v2/stk500boot_v2_mega2560.hex) aus Arduino AVR Boards 1.8.6. SHA-256 `081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b`. [stk500boot.c](https://github.com/arduino/ArduinoCore-avr/blob/42fa4a1ea1b1b11d1cc0a60298e529d37f9d14bd/bootloaders/stk500v2/stk500boot.c) nennt Peter Fleury und GPL-2.0-or-later. Ein identischer Neubau dieser Datei aus den dortigen Quellen ist ungeprüft.

| Bibliotheksbeitrag aus den Maps | RF1000, X44 | RF2000, v2 |
|---|---:|---:|
| libatmega2560.a | 2 | 2 |
| libc.a | 21 | 20 |
| libgcc.a | 29 | 29 |
| libm.a | 23 | 23 |
| Mitglieder insgesamt | 75 | 74 |
| Flash / statisches SRAM in Byte, ohne Startobjekt | 4.123 / 2 | 4.109 / 2 |

Die Abweichung ist allein `libc.a(memset.o)`. `errno.o` belegt zwei Byte SRAM. Pro Board stimmen die Namen und Bytebeiträge aus `canonical-library-inventory.json` und `native-library-inventory.json` überein. Das ist keine Aussage über Bitgleichheit der Anwendungen. Die Hashes der Bibliotheken und des Startobjekts stehen unter `librariesAndCrt` im jeweiligen `native-input-audit.json`.

## Quell- und Lizenzhinweise

Für jedes Board stimmen die Hashes von 196 Projekteingaben aus dem nativen Bericht mit dem Canonical-Sketch nach Entfernung der jeweils geprüften ersten `#line` überein. Die Vereinigung umfasst 197 Dateien. Davon tragen 59 den geprüften GPL-3.0-or-later-Text und zwei die entsprechende SPDX-Kennung. Der generierte Arduino-Einstieg mit eigener SPDX-Zeile ist separat. 136 Dateien ohne diese beiden Muster bleiben der Prüfung ihrer Herkunft zugeordnet. [HAL.h](../../Repetier/HAL.h) und [UsbSerial.cpp](../../Repetier/UsbSerial.cpp) enthalten zusätzlich die Wiring-Hinweise von Nicholas Zambetti, LGPL-2.1-or-later. Alle acht geprüften Recovery-Linkerskripte enthalten den Hinweis zur Beibehaltung der Mitteilung.

Die 24 externen Header je Board wurden mit SHA-256 aus [avr-libc 2.0.0](https://github.com/avrdudes/avr-libc/tree/8c0baff524181d8a8a57889b352d2d326a1a08bb/include) und [GCC 7.3.0](https://github.com/gcc-mirror/gcc/tree/6184085fc664265dc78fd1ad4204c0cbef202628/gcc/ginclude) verglichen. **17 stimmen überein**, darunter GCCs als `stdint.h` installiertes `stdint-wrap.h` und die nach `include/avr/Makefile.am` mit Version 2.0.0, Nummer 20000 und Datum 20150208 erzeugte `avr/version.h`. Die sieben Abweichungen sind `avr/io.h`, `avr/iom2560.h`, `avr/iomxx0_1.h`, `avr/eeprom.h`, `avr/pgmspace.h`, `avr/wdt.h` und `stdlib.h`. Das [Arduino-Baurezept](https://github.com/arduino/toolchain-avr/blob/2c677fd49d17ce35ad7a86ae8f4cd636e6febe83/avr-libc.build.bash) verwendet Atmels Paket, Patches und separate Geräteheader. Damit allein ist die konkrete Abweichung je Datei nicht erklärt.

## Vor einer Verteilung

1. Den Inhalt des tatsächlich vorgesehenen Pakets festlegen. Bei zusätzlicher Weitergabe von Core, Bootloader oder Testarchiven deren Quellen und Hinweise separat zuordnen. Die Anwendung allein hat einen kleineren Umfang.
2. Quellen, Änderungsvermerke, Bau- und Linkskripte sowie die maßgeblichen Lizenztexte bereitstellen und den gewählten Weg für die Wiring-Anteile einschließlich der Möglichkeiten zum Neubau prüfen. Siehe [GPLv3 §§ 1, 4–6](https://gcc.gnu.org/onlinedocs/gcc/Copying.html) und [LGPL 2.1 §§ 2–6](https://gcc.gnu.org/onlinedocs/libiberty/Library-Copying.html).
3. Für die sieben abweichenden Header, das Startobjekt und die Bibliotheksmitglieder die exakten Herstellerquellen, Patches und Einzelhinweise abgleichen. Die [GCC Runtime Library Exception 3.1](https://github.com/gcc-mirror/gcc/blob/6184085fc664265dc78fd1ad4204c0cbef202628/COPYING.RUNTIME) anhand der beteiligten Dateien und der tatsächlichen Übersetzung prüfen. Die leere Liste `toolchain_license_notice_sha256` erfasst nur einen Dateinamenfilter im Compilerpaket. Keine juristische oder unabhängige Abnahme.

## Wer die früheren Kandidaten noch braucht

Geprüft wurde der Stand [6c5ca6c2](https://github.com/Nibbels/Repetier-Firmware/tree/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880) mit Canonical #2935 und Native #1371. Der Nachfolger 58ba267f ändert vier Aufgabendokumente. In den 512 archivierten Compiler-Abhängigkeitsdateien (je Board 77 und 51) fehlt jeder Verweis auf `tools/task0032/`, `tools/task0033/`, `research/task0032-` oder `/tests/`. Je Board und Bauweg führen jeweils 42 Einträge für `PreparedDirectProfile.h` und `StopTailEnergy.h` zum Sketch bzw. zu `Repetier/`. Nach Entfernung der einleitenden #line-Direktive entsprechen beide Sketchheader den Projektdateien. Die gleichnamigen Kopien unter tools belegen keinen zweiten Firmwarepfad.

[Supplemental #1891](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49877778523) führte von 48 Jobs zwei erfolgreich aus, `archived-linked-costs` (153704888769) und `current-compare-phase-clock` (153704889616). 46 wurden übersprungen. 37 erfordern historischen manuellen Start am nicht mehr gelisteten Branch `task/Task0032-resend-preflight`, fünf bestimmte frühere PR-Zweige, zwei einen manuellen Start und zwei einen manuellen Start oder frühere PR-Zweige. Die beiden laufenden Jobs benötigen weiterhin das CTC-Orakel, die Kostenmodelle und die gepinnten Transport-, Planer- und Schrittquellen. Alle zwölf CJS-Dateien in tools/task0032 gehen in das Prüfsummenverzeichnis ein.

Canonical startet alle 252 Python-Dateien direkt unter tests. Unter anderem benötigt `current-ramp-linked.py` über `current-direct-energy-linked.py`, `current-stop-tail-linked.py` und `linked_timer1.py` den Interpreter `linked_motion.py` mit Blob `0fa58346fd4220c88767e11a5516abed638e0784`. Der frühere Pin im Inventar vom 1. Dezember ist überholt. Transport und Decimal32 laden weiter `tools/task0033/isr-candidates.py` bzw. `tools/task0039-ascii-candidates.py`. Der Direct-Energy-Hosttest liest `current-stop-tail-replay.cpp` und `current-direct-energy-cases.inc`. Die [statische Verweisanalyse](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/candidate_consumers.py) ordnet 212 Dateien zu. 86 sind aus regulären und bedingt gestarteten Prüfungen erreichbar, 18 nur aus den regulären und 65 nur aus den bedingten. 43 bleiben unaufgelöst. Statische Namens- und Importtreffer sind Hinweise. Generierte Namen, gleichnamige Dateien, alte Git-Pins und externe Verbraucher verhindern einen Löschentscheid allein aus dieser Suche.

### Welche zusätzlichen Regressionen auf den heutigen Stand passen

Lokale Zusatzläufe mit Python 3.12.16 und g++ 14.2.0. Aus dem RF1000-Sketch von #2935 wurde je Datei die einleitende #line-Direktive entfernt. Alle 199 .h- und .cpp-Dateien stimmen danach mit ihren Git-Blobs überein. Jeweils die folgende Testdatei in einer isolierten Kopie verwenden. Alle übrigen Eingaben stammen von 6c5ca6c2. Die Prüfung umfasst die modellierten Hostfälle, weder eine Ausführung der Kandidatenfirmware noch gekoppelte AVR-Zeitmessungen.

| Herkunft der Testdatei | Zusätzlicher Befund |
|---|---|
| [#290 · task0032-ramp.inc](https://github.com/Nibbels/Repetier-Firmware/blob/c175da9afe89b407e554e5f817f502941eb4797f/tests/task0032-ramp.inc) mit `tests/task0044-grid.py` | 23 Pfade, 26.052 Slots, 61 Übergänge, 9 Wiederanläufe bestanden. In #2935 bleiben 19 / 18.852 / 50 / 6. Die Erweiterung prüft u. a. Maßstabsänderungen und gleiche Wurzeln bei verschiedener Energie. |
| [#291 · task0032-queue-junction.py](https://github.com/Nibbels/Repetier-Firmware/blob/30e53d36e7dd388df16f455600e3b7b66437855d/tests/task0032-queue-junction.py) | Nur den zusätzlichen Block `projectionCases` samt Aufruf übernommen. Blob der Kombination `ee447b10f4619fc0559870b91a6ec90a808a6381`. 1.440 Paare und fünf Grenzfälle sowie die bisherigen 20.000 Paarpläne, 320 Unterbrechungsfälle und drei Negativkontrollen bestanden. Vier Mutationen des fehlenden Optimierungspfades bleiben bei #291. |
| [#292 · heater-lease-integrated.py](https://github.com/Nibbels/Repetier-Firmware/blob/26e59328ca1fb3d2da9a4a16b4805d2d6bad3b88/tests/heater-lease-integrated.py) | 32 Fälle je Konfiguration mit zwei und drei Heizkanälen bestanden. Unmittelbare Prüfung des reservierten ADC-Zustands vor dem Freigeben, einschließlich Überlauf, Alter und gesichertem Interruptstatus. |

Die Kaltstart- und Warmprüfung aus #284 liegt heute in `tests/task0043-fresh-runtime.cpp` samt Negativkontrolle zum ausgelassenen Nachprüfen in der Python-Datei. #2935 bestätigt beide Startfälle und die 16 Negativkontrollen. Beim RF1000-Langlauf (1.000 Diagonalen, Advance 30) enthält #1371 in `task0044/diagonal-long.txt` 519 Vorwärts- und sieben Rückpulse bei netto 512. `tools/task0044/run-linked.py` erlaubt noch 18. Damit würde die 17er-Regression aus #291 diese einzelne Hürde nehmen. Die strengere Siebenerkontrolle der Entwürfe gilt nur für diesen Referenzfall.

**Die untersuchten Hilfen und Entwürfe bleiben erhalten.** Die drei lokal erprobten Erweiterungen erst nach einer Übernahme in die laufenden Replays und deren CI als übertragen werten. Auch die spezielle ADS-Kollision aus #294 und die Bremsgrenzen aus #293 vor einer Aussonderung gesondert vergleichen. Kein archivierter Aufruf und keine aktive Abdeckung wurden entfernt.

[Prüflauf für Archivbestand und Referenzen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800557917) · [Zurück zur Bewertung von Punkt 5](Task0032-point5.md)
