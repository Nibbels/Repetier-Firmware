# Task0032 · RX-Dienst bei fälliger Temperaturregelung

**[PR #282 und Messungen](Task0032-rx-gap-proof.md) auf Grundlage von [#281](Task0032-rx-calibration.md).** Das Ziel ist ein vollständiger Empfang bei 60 mm/s Vorgabe ohne Advance in allen vier bisherigen Startphasen. Die Firmware darf dabei keinen vorher bestandenen Lauf verlieren. Es gibt keinen zusätzlichen Parser vor oder während der Regelung, keine Wartezeit auf TX, keinen größeren Puffer und keine Änderung der Schutzfristen.

## Wo die Zeit bleibt

Der [passive Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/e118d5bb3173ecdec54a7dc52210aa835fc2fec8/tools/task0032/g1_thermal_loss.py) prüft den Originalmitschnitt aus Canonical #2893 erneut. Für die Wiederholung erhält er über `--archive` die unveränderte ZIP und über `--work` das geprüfte Verzeichnis von `g1_combined_matrix.py`. Er rekonstruiert denselben Verlust und belastet den Vordergrund nur mit tatsächlich ausgeführten Takten. Unterbrechungen bleiben beim äußeren Vektor.

Am RF2000 ohne Startversatz läuft der Temperaturdienst von Takt 6.415.668 bis 6.510.416. Von 22.123 eigenen Takten entfallen 10.346 auf die Probenahme einschließlich Umrechnung. Darin enthalten sind 3.903 für die Kennlinie und 3.546 für die Korrektur. Das Fenster vom ersten ungelesenen Byte bis zum gesetzten Verlustbit umfasst 101.780 Takte. Timer1 belegt davon 71.540 einschließlich verschachtelter Interrupts.

## Lokale Versuche

Je sechs binäre G1, danach 10.000 Kommentarbytes mit 20.000 B/s. Das ist ein Empfangstest unter Schrittlast. Für kurze G1 mit Planung, Quittung und Ausführung gelten eigene Messungen. Der Zeitvergleich stammt aus den gelinkten lokalen AVR-Programmen bei 16 MHz. Die Flashdifferenzen gelten jeweils gegenüber dem RF2000 aus #281.

| Änderung | Flash | 60 ohne Advance, feste ADC-Eingänge |
|---|---:|---:|
| [Stützstellen und Offsets als float im Flash](https://github.com/Nibbels/Repetier-Firmware/commit/810ca66f4c9db89b480d2dd066bc2c95c5f721e5) | +26 B | 0/4 |
| [Zusätzlich Filtergewichte für 96 bis 104 ms](https://github.com/Nibbels/Repetier-Firmware/commit/c54a8c839918316eef4aecafbc45fba982908e6f) | +132 B | 0/4 |
| [Beides mit kürzerem Leser](https://github.com/Nibbels/Repetier-Firmware/commit/a04f00ccfeca819c66d1c729164e734308a368d0) | +154 B | 0/4 |
| [Stützstellen und Leser ohne Filtertabelle](https://github.com/Nibbels/Repetier-Firmware/commit/a872338d515d69752177354f3493c22e910eae68) | +48 B | 0/4 |
| [Zusätzlich stationäre Ableitung](https://github.com/Nibbels/Repetier-Firmware/commit/a1e592e731444e92471f03e789d60582bb7eda89) | +122 B | 4/4 |

**Leser.** Nach einem ASCII-Semikolon lässt der gemeinsame Framer den Zustand bei jedem Zeichen außer NUL, CR und LF unverändert. Der Leser spart dann den Aufruf. Pro Byte bleiben der Test auf dauerhaften RX-Verlust, die Sperre während einer Wiederholung, die Fortschreibung des geprüften Präfixes und der Abzug vom 127-Byte-Limit erhalten. Nur ein schreibender Vordergrunddienst kann den blockierenden Senderfehler setzen. Vor Eintritt und nach der einzigen möglichen Anforderung einer Wiederholung im Leseloop wird der vollständige Fehlerzustand geprüft. Die letzte Zulassungsprüfung bleibt bestehen.

**Filter.** Nur identische Temperatur und eine bisherige Ableitung von null bilden zusammen einen Fixpunkt. Jede vorhandene Steigung klingt auch bei ausgeschaltetem Heizer weiter ab. Für aktive Heizer bleibt die vergangene Zeit für den Integralanteil erhalten. Fehlende Vorgeschichte, null Millisekunden und mehr als eine Sekunde Abstand setzen die Ableitung weiterhin zurück. Probenahme, Zeitstempel, Gültigkeit, Überwachung und Freigabe erfolgen in jedem Durchlauf.

**Grenze.** Bei konstantem 10-Bit-ADC-Wert 512 erreicht der Rückstand in der Reihenfolge 0, 640, 4.096 und 16.000 Takte 123, 120, 122 und 121 Bytes. Als Gegenprobe fällt der Eingang erstmals nach 50 ms und anschließend alle 100 ms um eine Einheit. Bei 60 ohne Advance laufen dann beide Programme in allen vier Startphasen über. Eine allgemein tragfähige Empfangsrate folgt aus der Verbesserung bei konstantem Eingang nicht.
