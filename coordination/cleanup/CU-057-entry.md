# CU057 · Eintritt in die Heizüberwachung

## Übergabe an Task0032

Nur der Eintritt in Full ändert sich. Die zuständigen Stellen sind [TemperatureController](../../Repetier/Extruder.h) und [manageTemperatures](../../Repetier/TemperatureControl.cpp). Beide nutzen die bisherige Hold-Eintrittsgrenze von 20 − 1 °C. Keine weitere Zustandsvariable, kein zusätzlicher Timer. Der Vergleich mit der Konstanten ersetzt beim Hold-Eintritt die Addition am Messwert. Die zeitlich vorgelagerte Auswertung eines fälligen Fensters bleibt erhalten.

Für ein unverändertes aktives Ziel mit frischer plausibler Messung bezeichnet e den Sollwert minus Istwert. Die Tabelle gilt am Phaseneintritt nach den bisherigen Fehlerprüfungen.

| Ausgang | Bedingung | Ergebnis |
|---|---|---|
| None oder Full | Betrag von e höchstens 19 °C, jede Duty | Hold beginnt. |
| None | e über 19 °C und positive ganzzahlige Duty | Full beginnt, auch bei 19,5 und exakt 20 °C. |
| None | e über 19 °C ohne Duty oder e unter −19 °C | Keine neue Phase. |
| Full | Betrag von e über 19 °C | Laufendes Fenster bleibt auch bei vorübergehend null Duty erhalten. |
| Hold | Jede Duty | Kein Rücksprung zu Full. Erst Betrag von e über 20 °C verletzt den Hold-Test. |

Echte Zieländerungen setzen das Fenster zurück. Identische Ziele, der strikte Zeitpunkt über 12 s, mindestens 1 °C Anstieg in Full, der kürzere Hold-Folgeabstand und die gemeinsame Fehlerbestätigung bleiben erhalten. Die Hysterese ist keine Ready-Toleranz. Unverändert gelten die [Hostmeldungen und die Sperre bis zum bewussten Neustart](../tasks/Task0032-cu057-heatwait.md).

## Reproduktion und Kontrollen

- Auf Basis `70147930d58a8db175839b09038d518ff7e92d3f` bestand der vorherige Test mit 175/181/175 Fällen. Er erwartete im M109-Fall bei konstant +19,5 °C ausdrücklich weder Full noch Hold bis zum operativen Abbruch nach 300,1 s. [Regression 15cce4aa](https://github.com/Nibbels/Repetier-Firmware/commit/15cce4aa6ea5ba15f58c2df6319d3da3c99d4e8d) scheitert vor jeder Produktionsänderung beim ersten geprüften Reglerdurchlauf mit Duty 255, Full 0, Hold 0.
- [Korrektur 017b3f8c](https://github.com/Nibbels/Repetier-Firmware/commit/017b3f8cc415e31879a67a4505fbf0d6bfb78f42) ergibt Full 1, Hold 0. Bei festem 100-ms-Dienst startet Full nach 100 ms. Die erste Verletzung liegt 12,1 s später, die elfte bei 13,1 s ab Phasenstart. Bei 13,2 s ab M109-Eintritt übernimmt NoRise, alle Ziele und Ausgänge sind null. Kein zusätzlicher operativer HeatWait-Stop und kein Ready. Das ist ein Host-Replay mit echter ADC-Umrechnung, PID, Freigabe und Fehlerbestätigung bei synthetischen Eingangsdaten. Die Zeiten sind keine Hardware- oder Worst-Case-Garantie.
- [Kanaltests b0d697ab](https://github.com/Nibbels/Repetier-Firmware/commit/b0d697ab516d8b0a4ddb1f7a30722cc502cbc75b) in [temperature-control-replay](../../tests/temperature-control-replay.py) und [CU057-Witness](../../tests/cu057-heater-wait-witness.inc). Jeder Heizkanal durchläuft die Grenzen einschließlich benachbarter Float-Sollwerte, Duty 0/1/255, späteren Leistungsbeginn, vorübergehend null Duty in Full, langsamen Eintritt in Hold mit weniger als 1 °C Anstieg, Rückkehr in die Hysterese und bestätigten Hold-Fehler. Ein echter Wechsel von +19,5 auf +20 °C mit danach identischen Anforderungen und zu langsamem Anstieg prüft das neue Fenster bis zum bestätigten NoRise. Jeweils normal und mit 32-Bit-Zeitüberlauf.
- Lokal 183/193/183 Fälle auf RF1000 Single, RF2000 Dual und RF2000 Single, beide M116-Gegenproben, Mischprofile und Cooler-Kontrollen bestanden. SHA-256 des Thermal-Logs `10b21f802a64e144a5e7f526ed0244ff683af5e8638b1d2495c2c4f24a71bbeb`. In der ersten Testfassung lieferte P=0,1 bei 20 °C zwei Counts. Der Ein-Count-Test verwendet P=0,075 und prüft weiterhin exakt eins. Keine Änderung der Firmwaregewinne.
- [Aqua/Vulcano vom 12.12.](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/README.md) erneut ausgewertet. Das Offline-Modell der korrigierten Grenze meldet 0/60 verletzte Prädikate über die drei Messblöcke, zwei Heizkanäle und zehn Abtastlagen. Nur zwei Drucker, Bauteillüfter aus, keine gesicherte Aussage über Lastsprünge, schwächere Heizpatronen oder das große v2-Bett.

### Nachprüfung auf der gemeinsamen Geometry-Basis

[6882dc00](https://github.com/Nibbels/Repetier-Firmware/commit/6882dc00229201ac8d43290358304e88e641c3cd) übernimmt Main fb391c03 einschließlich Geometry bbf6d699. Gegenüber dem ersten CU057-Kandidaten sind die beiden Reglerdateien bytegleich. Die zusätzlichen Tests lösen zwei Fragen auf, die sich am reinen Phasennamen nicht ablesen lassen.

- [Später Übergang aus Full](https://github.com/Nibbels/Repetier-Firmware/commit/e9c2aff74c5aa5e35b9d5a11af77f53e8a58a620). Start mit +19,5 °C, drei Rohwertschritte auf einmal, insgesamt weniger als 1 °C Anstieg. Bei 13,0 s ab Full ist die zehnte Verletzung noch unbestätigt. Hold beginnt und besteht auch den ersten Folgetest. Bei 13,1 s hat die elfte Verletzung des alten Fensters bereits Vorrang. Bestätigtes NoRise vor dem Phasenwechsel, auch über den Zeitüberlauf. Diese Reihenfolge gilt für den isolierten Fehler und den 100-ms-Testdienst. Die gemeinsame Fehlerzählung kann im Mehrfehlerfall anders verlaufen.
- [Anforderung und Ausgang](https://github.com/Nibbels/Repetier-Firmware/commit/6430fe2f28b76399ded154da86290c7a251e1064). Für 0/1/2/255 Counts sind pro vollständigem Heizrahmen im echten PWM-Code des Hosttests 0/0/1/128 von 128 Zeitschritten am simulierten Pin aktiv. Die Maske 0xFE verwirft das niederwertigste Bit. Full verwendet wie zuvor die positive ganzzahlige Anforderung und beginnt daher bereits bei eins. Keine Aussage über gemessene elektrische Leistung.

Lokal 187/199/187 Hostfälle einschließlich aller Kanäle, Mischprofile, gemeinsamer Kühler und M116-Gegenproben. Thermal-Log SHA-256 `40dc94ebf79738726266a9ec4134366309d516fc1d43d9809c8aa821f3ce98a8`. 14 an der gemeinsamen Testfassung zusätzlich geprüfte Negativkontrollen auf RF1000 erkennen unter anderem eine vorgezogene Hold-Umschaltung, die verlorene elfte Verletzung, das alte Eintrittsloch, verschobene Grenzwerte, die falsche Behandlung von Duty null/eins, den Verlust von Hold, verwechselte Zielwechsel sowie den unsicheren absoluten Zeitvergleich. Diese lokalen Kontrollen ändern keine Produktdatei.

Die getrennten Replays für Thermal- und HeatWait-Abbruch prüfen 36 Ausgangslagen mit 3 600 versuchten Folgetransitionen, 60 Anzeige-/Abbruchfälle mit TX-Rückstau und die anhaltende UART-Sperre. Für den Terminalfall bleiben `RequestStop:` und `// action:cancel` in dieser Reihenfolge vor der Diagnose, weitere Heiz- und Bewegungsbefehle bleiben gesperrt. Die TX-Annahme garantiert keinen Hostempfang. Die gesonderte CU062-Prüfung der Übergänge aus einem bereits begonnenen normalen Stop bleibt offen.

## Qualifizierter erster Testmerge

[PR 271](https://github.com/Nibbels/Repetier-Firmware/pull/271), Ereignis pull_request, Head `3b4605dab1098681846633909d997a92de3f49cb`, Basis `7da6d6ae07f4016262d8ae6557c503d7f2832fc2`, getesteter Merge `fa9ec81a2bbb6f84d61bb492f75019db7642909d`. Alle drei Läufe erfolgreich. Gegenüber dem geprüften Main 4e545546 (#2852/#1288/#1808) lagen vor CU057 ausschließlich vier Koordinationsdokumente im Diff. Der erste Testmerge enthält die 183/193/183 Hostfälle. Sein Thermal-Log ist bytegleich mit dem lokalen Lauf.

| Lauf | Artefakt | SHA-256 der geprüften ZIP |
|---|---:|---|
| [Firmware 2855](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49053865073) | 16651782671 | `fecd7e6561db7febf72de3199eb088699c1850cb08420bb6786ce07660595be5` |
| [Native 1291](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49053865048) | 16651684680 | `ed2e8f7ae48bc27b1a577841814886e6886f2fe9479dce46226f3190359a07e5` |
| [Simulation 1811, Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49053865078) | 16650986173 | `0fa5203ea4de13a851247dc4943d5d24de2ddb44c83af355eebdf93ffc1c9a83` |
| [Simulation 1811, Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49053865078) | 16650144177 | `7498b5c2debc6ad53a13cd88bbc857f4d806bffd70a9bb623ef48b5e9426722c` |

| Board | Flash B (Differenz) | Nach beiden Reserven frei B | Globales SRAM B | Bedingt freies SRAM B | manageTemperatures B |
|---|---:|---:|---:|---:|---:|
| RF1000 | 245388 (−12) | 8308 | 5457 | 886 | 4244 |
| RF2000 | 252900 (−12) | 796 | 5600 | 766 | 4264 |
| RF2000v2 | 252860 (−12) | 836 | 5620 | 746 | 4264 |
| RF2000-X44 | 247880 (−12) | 5816 | 5466 | 869 | 4174 |

Nach Download SHA-256 und CRC, beide Ereignisbindungen, 198 Quelldateien je Board, A73-Fingerabdrücke einschließlich Wrapper, je elf IRQ-Quellhashes sowie 40 ELF-, Map- und Bildhashes beider Bauten geprüft. Native und CMake stimmen in den Bilddaten überein. Wiederholter Vergleich der endgültigen ZIPs löst alle Differenzen auf allen Boards auf, sechs Gegenproben, Bericht SHA-256 `440c98a5d5ab02d34a8e16c9c3c074efeea14180cbe0d939b841a45f4463cc4a`. Recovery bei 0x20000, je 256 B untere und obere Mindestreserve und 36 Bootfälle pro Board. Drei gelinkte RF1000-HeatWait-Abbrüche bestanden. Die Zusatzläufe stimmen mit den 12/2 Quellhashes des Testmerges überein.

Das gelinkte manageTemperatures enthält je eine Aufrufstelle von `__addsf3` weniger. Das ist kein Laufzeitmesswert. Unverändert zum Vorgänger sind SRAM, bedingte Stackwerte, beide kumulativen Kurven für k=0…63 und die geprüften UART-, Timer- und E-Grenzen. In Tabellenreihenfolge betragen die geschlossenen lokalen Maskenobergrenzen 919/1192/1192/993 Takte, die bedingten Lease-Reaktionsgrenzen 22932/23789/23789/23176 Takte und die RX/TX-Rümpfe 77/80 Takte. Keine offenen Maskenkontexte oder geänderten I-Rückgaben. Die RF1000-Fortschrittsdiagnose bleibt unbestätigt, die allgemeine Timer1-Eigenzeit enthält weiterhin 99 offene Komponenten je Board. Kein Nachweis einer maximalen Gesamtlatenz. Die auf Git und den Replays beruhende Vorher-/Nachherprüfung benötigt keine weitere Kopie der Zwischenartefakte.

## Abnahmegrenze

Die obige Abnahme gilt ausschließlich für fa9ec81a. Der Folgestand mit Geometry und zusätzlichen Testfällen wird in [PR 271](https://github.com/Nibbels/Repetier-Firmware/pull/271) separat ausgewiesen. Ausschließlich 0032 integriert und prüft den tatsächlichen Main-Stand. [Plateaus und Kühlkonvergenz](https://github.com/Nibbels/Repetier-Firmware/pull/273) bleiben getrennt. Keine neue Abbruchfrist, R05-Diagnose, CU062-Migration, Hardware- oder Releasefreigabe.
