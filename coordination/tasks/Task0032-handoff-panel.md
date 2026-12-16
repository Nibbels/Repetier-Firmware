# Task0032 · Resend und Bedienung am 16. Dezember 2026

**Entscheidung.** [#296](https://github.com/Nibbels/Repetier-Firmware/pull/296) behebt ein abgelaufenes Sendefenster. [#295](https://github.com/Nibbels/Repetier-Firmware/pull/295) enthält diesen Stand und verkürzt die Reaktion beim Loslassen einer Taste. Gemeinsamer Entwicklungsstand [5d4b3a18](https://github.com/Nibbels/Repetier-Firmware/commit/5d4b3a188efc128fde2696e277eb536787b5f308). Die Zeitbasis, Heizfreigabe, Abschaltung, Lüfter, ADC, Nachschubregelung und Advance bleiben unverändert. Kein Hardwareversuch und keine Freigabe.

## Zwei verschiedene Fristen

Bei einer beschädigten geprüften Zeile fordert die Firmware die erwartete Nummer erneut an. Vor der Korrektur konnte der letzte Interrupt des Anforderungspräfixes die Markierung löschen, bevor der Vordergrund die Sendefrist prüfte. Die Firmware wechselte trotz abgelaufener Frist in das Antwortfenster. Eine gepufferte Antwort konnte dadurch zugelassen werden.

[ResendPolicy.h](../../Repetier/ResendPolicy.h) prüft nun dieselbe Frist bei noch gesetztem und bei erstmals gelöschtem Marker. Der Interrupt setzt keinen Zeitstempel. Maßgeblich ist die erste Beobachtung im Vordergrund. Bei 1.999 ms beginnt das eigene Antwortfenster. Ab 2.000 ms gilt der Sendestau auch dann, wenn der Interrupt den Marker fünf Millisekunden früher gelöscht hat und die Antwort bereits im Empfangsring steht. Das ist eine bewusste konservative Entscheidung. Die letzte gültige Nummer bleibt erhalten, kein zweiter Dispatch.

Die [298 bisherigen Fälle](Task0032-rx-recovery.md) laufen mit dem heutigen Ring. Die [30 zusätzlichen Prüfungen](../../tests/serial-recovery.inc#L76-L142) umfassen ASCII, Binary V1 und Binary V2 mit 1.999, 2.000 und 2.001 ms, Uhrüberlauf, gepufferter Antwort, langsamem TX-Fortschritt und je einem weiterhin gesetzten Marker. Dieselben neuen Fälle scheiterten lokal mit dem ursprünglichen Header 18-mal. Beide Kandidaten bestehen alle 328 in [serial-protocol.py](../../tests/serial-protocol.py), zusätzlich 144 Rückstauvarianten und die bestehenden Notfalltests.

Für ein normales `ok` gilt die bisherige andere Reihenfolge. Zuerst wird versucht, die Quittung vollständig zu veröffentlichen. Ist sie danach ab 2.000 ms noch offen, bricht die Firmware ab. Zehn ergänzende lokale Varianten von `replayAck` bestanden mit frei gewordenem TX bei 1.999, 2.000 und 2.001 ms und weiterhin vollem TX bei 2.000 und 2.001 ms, jeweils normal und beim Überlauf. Keine Lockerung der Voraussetzungen für frische Antworten. Der [Nachweis mit Repetier-Server 1.4.18](Task0032-rx-recovery.md#nächste-entscheidung) bleibt offen.

## Kurze Reaktion auf Tasten

Der erste Versuch [5cba2447](https://github.com/Nibbels/Repetier-Firmware/commit/5cba2447f1b70753c847ca50d34fce48ff156a60) lagerte die gesamte Flankenbehandlung aus. Im isolierten RF2000-Prüfstand sparte die Abfrage ohne Wechsel 20 Takte. Das Schreiben des Stoppauftrags bei laufender manueller Fahrt verschob sich von 387 auf 416 Takte. Dieser Versuch wurde verworfen. Die zwei damaligen Übersetzungsfehler der Testprogramme betrafen deren fehlende Deklaration der Hilfsfunktion. Der integrierte Stand benötigt diese Hilfsfunktion und ihre Testanpassungen nicht mehr.

[PanelJogKeys](../../Repetier/PanelJogKeys.h) liest die alte Startzeit und berechnet die volle 32-Bit-Differenz nur für das Loslassen eines möglichen kurzen Tipps ohne gespeicherten früheren Tipp. [Ui.cpp](../../Repetier/Ui.cpp) behält die Eingabesperre, die Abtastrate und die Stoppprüfung bei jeder Abtastung. 49.152 Kombinationen und 14 Überlauffälle im [Hosttest](../../tests/task0034-fast-key-ownership.py). Zeitgrenzen für einen Tipp weiter strikt über 10 und unter 250 ms.

**Gelinkte Einzelaufrufe.** Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/a0c33cd0b0954c07bb9ec6d09bfdc02540aed648/tools/task0032/g1_panel_irq.py) benutzt je Board 52 Fälle mit und 52 ohne Veröffentlichung des ADC-Ergebnisses. Darunter sind Kontaktwechsel, Doppeltastendruck, Halten, die elf Phasen der manuellen Fahrt und erneutes Bremsen. Feste Register, Heizung aus, vom Interrupt-Eintritt bis RETI, keine Konkurrenz anderer Interrupts. Der Stoppzeitpunkt ist das Schreiben des Auftrags im SRAM. Die tatsächliche Motorbremsung übernimmt Timer1.

| Board | Ohne Wechsel | Loslassen bei laufender Fahrt, Auftrag | Dasselbe mit ADC-Veröffentlichung | Längster Einzelaufruf im Versuch |
|---|---:|---:|---:|---:|
| RF1000 | 329 | 378 → 362 | 546 → 530 | 635 → 619 |
| RF2000 | 340 | 387 → 371 | 557 → 541 | 648 → 632 |
| RF2000v2 | 340 | 387 → 371 | 557 → 541 | 648 → 632 |
| RF2000-X44 | 345 | 392 → 376 | 562 → 546 | 653 → 637 |

Alle Angaben in CPU-Takten. Gegenüber #289 und der reinen Resend-Korrektur sind 272 Fälle um 16 und 40 Fälle um sechs Takte kürzer, 104 unverändert. Bei den 72 Stoppaufträgen durch Loslassen, Richtungswechsel oder gleichzeitigen Kontakt erfolgt das Schreiben 16 Takte früher. In 24 weiteren Fällen mit bereits gesetzter Bremsanforderung bleibt der Zeitpunkt gleich. Das entspricht 1 µs bei 16 MHz. Die statische phasenbeschränkte Obergrenze des PWM-Interruptkörpers sinkt je Board um sieben Takte auf 1.314, 1.569, 1.569 und 1.418. Die Stackdiagnose des Vektors bleibt bei 40, 41, 41 und 41 Bytes. Keine Aussage über die gesamte Stackreserve.

## Druck und Empfang

| Lauf | Eingabe | Messablauf |
|---|---|---|
| [#31](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49788349410) | #289, Canonical #2912 | [cd54d453](https://github.com/Nibbels/Repetier-Firmware/commit/cd54d453129c8686e5cf9303d45f8b734e937530) |
| [#32](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49796299322) | #296, Canonical #2926 | [76b03c76](https://github.com/Nibbels/Repetier-Firmware/commit/76b03c761d6537840518aeda49fc13fd10565ac6) |
| [#33](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49799578513) | #295 einschließlich #296, Canonical #2928 | [767adbc5](https://github.com/Nibbels/Repetier-Firmware/commit/767adbc5f8de159b86d9ce4e0ce5b70f3e467357) |

Alle 30 Teile gegen ihren GitHub-SHA-256 geprüft. Pro Serie 21 kreditgesteuerte Fahrten und zweimal 20 Versätze mit 20.000 zusätzlichen Kommentarbytes/s im Lastfenster. Jeweils 127 Byte Hostkredit für die G1, 255 nutzbare Byte im Ring, 250.000 Baud, 20 ms Advance. In jeder der drei Serien 61 vollständige Läufe. Für jeden einzelnen Fall stimmen die fünf Signalfolgen exakt überein. Geprüft sind XYZ-Flanken, 24.662 signierte E-Pulse einschließlich der fallenden Flanke je Serie, empfangene RX-Bytes mit Abschluss- und Lesezeitpunkten, Heizflanken und Beginn und Ende des PWM-Interrupts. Je Fahrt sieben E-Rückpulse. Der Heizbeginn liegt in allen drei Serien beim 48er-Kreditfall um einen PWM-Rahmen später als bei den übrigen Fällen. In beiden Kommentarserien beginnt das Heizen immer vor 122 ms.

| Gruppe | Anzahl | Kleinste FIFO2-Reserve in Takten | Mittlere Fahrt in mm/s | Mittlere Variation über 24er-Fenster |
|---|---:|---:|---:|---:|
| RF2000, 128 G1 bei 75 | 6 | 401 | 26,123 | 162,54 |
| RF2000, 96 G1 bei 60 | 6 | 357 | 30,752 | 131,56 |
| RF2000v2, 96 G1 bei 60 | 6 | 399 | 31,827 | 166,41 |
| RF2000, 12 G1 bei 60 | 1 | 918 | 39,169 | 99,70 |
| RF2000, 48 G1 bei 60 | 1 | 623 | 37,149 | 128,82 |
| RF2000, 256 G1 bei 75 | 1 | 416 | 26,052 | 270,08 |
| RF2000, konstanter ADC, 75 | 20 | 199 | – | – |
| RF2000, ADC-Rampe, 60 | 20 | 156 | – | – |

Die Variation ist die Summe der absoluten Geschwindigkeitsänderungen über volle 24-Schritt-Fenster, gemittelt über alle 24 Startlagen und je Gruppe über die Fahrten. Bei den Druckfällen ohne Tastendruck bleibt der Anteil des PWM-Interrupts im X-Fahrfenster bei 7,6813 %. Die 156 Takte des engsten gemessenen Falls entsprechen 9,75 µs. Die Kommentarprüfungen belegen keinen stetigen Durchsatz von 20.000 Byte/s mit echten kurzen G1.

**Wiederholung.** [Prüfprogramme a0c33cd0](https://github.com/Nibbels/Repetier-Firmware/tree/a0c33cd0b0954c07bb9ec6d09bfdc02540aed648/tools/task0032) im Messzweig. Die jeweiligen zehn Teile nach Hashprüfung pro Lauf gemeinsam entpacken. `python3 -B tools/task0032/g1_pwm_compare.py LAUF FIRMWARE.zip ORDNER` und `python3 -B tools/task0032/g1_panel_irq.py FIRMWARE.zip` mit aktiven Assertions. In den Messreihen die geordneten `rows` nach Auslassen ausschließlich von `sha256` der Rohaufzeichnung vergleichen. Die fünf Signalprüfsummen bleiben Bestandteil des Vergleichs. Der Einzelaufrufprüfer ist getrennt von den gekoppelten Lastläufen.

## GitHub und Programmvergleich

- [#296](https://github.com/Nibbels/Repetier-Firmware/pull/296) allein, Kopf [b196adaa](https://github.com/Nibbels/Repetier-Firmware/commit/b196adaa7768a6974280eb4dc42e721f3fcca610), Testmerge `86c1135076a2aba013d630f858463ae7c7afc654`, [#2926](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49788981593) / [#1362](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49788981591) / [#1882](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49788981595) bestanden.
- [#295](https://github.com/Nibbels/Repetier-Firmware/pull/295) samt [#296](https://github.com/Nibbels/Repetier-Firmware/pull/296), Kopf [36d21f81](https://github.com/Nibbels/Repetier-Firmware/commit/36d21f81ab1697fa0471f2b4e2056442eade819c), Testmerge `0810be1a0e886df00ad0fcdee362c19950bb4dd4`, [#2928](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49792490422) / [#1364](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49792490113) / [#1884](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49792490051) bestanden.
- Integrationscommit [5d4b3a18](https://github.com/Nibbels/Repetier-Firmware/commit/5d4b3a188efc128fde2696e277eb536787b5f308) mit demselben vollständigen Baum `6858d25b127750ec44fb1aad1720c207895ebc77`. [#2929](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358596) / [#1365](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358654) / [#1885](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358641) bestanden, bei #2929 und #1365 gilt jeweils der zweite Versuch.

| Lauf | Job | Artefakt | Bytes | SHA-256 |
|---|---:|---:|---:|---|
| [#2926](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49788981593) | 153391346155 | 16996459131 | 85.694.932 | 3bda3b67ed3299328d0d23e8724b634966f6964c587fd70d6a951495cbf9709e |
| [#1362](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49788981591) | 153391345519 | 16998488660 | 31.291.294 | 42370bd058879ab6ecad6966ab536e3363902d9a58c4a4be2cf162b9df2f5cf6 |
| [#2928](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49792490422) | 153403560085 | 16998912467 | 88.625.454 | 653018c0e292ec6133e5d7bb87cbe0c810ea9e34787cce8e500f5437c975001f |
| [#1364](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49792490113) | 153403581340 | 17000855202 | 31.284.459 | 694f6a719e2bb12aa2c316b65ad40090196c002488bb29346ebea9e2aa6956e0 |
| [#2929](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358596) | 153477413185 | 17010664263 | 88.625.265 | 85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d |
| [#1365](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358654) | 153508857344 | 17013385393 | 31.284.482 | 8f9a99b1d83689f4b1278eba11e51cec8ff1de9f974a1fa0c4f1573a07a49443 |

| Board | Flash #289 | Nur Resend | Beide Änderungen | Statisches SRAM |
|---|---:|---:|---:|---:|
| RF1000 | 245.318 | 245.378 | 245.366 | 5.591 |
| RF2000 | 252.202 | 252.262 | 252.250 | 5.723 |
| RF2000v2 | 252.162 | 252.222 | 252.210 | 5.743 |
| RF2000-X44 | 247.120 | 247.192 | 247.180 | 5.591 |

Alle Speicherangaben in Bytes. Die Tastenänderung spart auf jedem Board 12 Byte Flash. Das statische SRAM bleibt unverändert. Beide PR-Vergleiche binden den jeweiligen Canonical-Hash, erklären alle Unterschiede zum nativen Build und bestehen sechs Gegenproben. Alle 264 Z-Fälle einschließlich der Zeiten sind identisch zu #289. Die Diagnose für RX und UDRE bleibt bei 82 und 84 Takten. Die gelinkten Berichte prüfen je Board 18 gemeinsame, acht verschachtelte und acht Fälle mit stabiler Kompensation. Weiterhin gibt es Szenarien mit kurzer Mesh-Reserve ohne vollständigen Zeitnachweis. Ein bestandener Entwicklungslauf ist keine allgemeine Echtzeitgarantie.

**Prüfung nach der Integration.** Beim ersten Versuch von #2929 waren alle Schritte einschließlich Upload erfolgreich. Der Job 153434069036 überschritt das Zeitbudget von 60 Minuten und GitHub wertete den Lauf als abgebrochen. Der erste native Vergleich 153434068365 gegen das vorhandene Archiv bestand. Beide Läufe wurden auf demselben Commit ohne Änderung der Grenzwerte wiederholt. Der erfolgreiche native Lauf verwendet exakt den Hash des erfolgreichen Canonical-Laufs aus der Tabelle.

Die 20 Canonical- und 12 nativen Dateien sind jeweils innerhalb ihrer Buildart bytegleich zwischen Pull Request, erstem Push-Versuch und Wiederholung. Die 505 / 641 / 579 / 622 abweichenden Bytes zwischen den beiden Buildarten sind vollständig erklärt. Kein geänderter Z-Fall gegenüber #289. Die vier gemeinsamen Zeitberichte und alle 416 Bedienfälle stimmen mit dem kombinierten PR überein. Das vollständige Advance-Protokoll hat 726.563.764 Bytes und SHA-256 `f29960696a42f80f2b5711b477f83f35fabd8db286ac3e96acd8883f355be6b0`. Nach Prüfung und Ausblenden der Commitkennung und der vier Disassembly-Prüfsummen ist es bytegleich zum kombinierten PR.

**Aufbewahrung bestätigt.** Für spätere gekoppelte Timer- und Transportvergleiche liegt das [Referenzarchiv von #2929, Versuch 2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358596/artifacts/17010664263) zum geprüften Commit `5d4b3a188efc128fde2696e277eb536787b5f308` in Nextcloud.

- Pfad `Repetier-Firmware-Archive/new-evidence/Task0032/main-2929-5d4b3a18-artifact-17010664263.zip`
- [Übertragung und Rücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49832764972), Job 153544922190, jeweils 88.625.265 Bytes
- SHA-256 von GitHub, Upload und Rücklesen identisch, `85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d`

Am 16. Dezember 2026 hat der Eigentümer die [bestehende Dauerfreigabe](../../AGENTS.md#1-mandatory-startup-and-execution-contract) ausdrücklich für diesen Übertragungsweg bestätigt. Ausgewählte RFx000-Prüfarchive dürfen über die private Brücke `Nibbels/RFx000-Evidence-Access` in `Repetier-Firmware-Archive/new-evidence/Task0032/` gesichert und zur Prüfung zurückgelesen werden. Keine erneute Einzelanfrage durch den Bearbeiter. Die [Aufbewahrungsregeln](../../docs/ci-regression-map.md#retaining-ci-evidence) gelten weiter.
