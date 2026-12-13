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

## Abnahmegrenze

Exakter PR-Testmerge, Pflichtprüfungen und Ressourcenvergleich stehen aus. Nur 0032 integriert und prüft den tatsächlichen Main-Stand. Heizplateaus in Hold und Kühlkonvergenz sind eigene Entscheidungen. Keine neue Abbruchfrist, R05-Diagnose, CU062-Migration, Hardware- oder Releasefreigabe.
