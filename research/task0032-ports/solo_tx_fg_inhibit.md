# Solo X44 · Bereits abgeschalteter Extrudervergleich beim Kraftstopp

**18 der 19 Paare mit 0x3306c, 0x33070 oder 0x33072 entfallen im breiten Fall.** Nur die Kombination 0xec26 mit 0x33072 bleibt dort offen. Der [Prüfer](solo_tx_fg_inhibit.py) verwendet die unveränderten Bedingungen der [gemeinsamen Rechnung](solo_tx_combined.md) für #2995. Bei fortgesetzter Fahrt waren diese drei Stellen bereits abgedeckt.

## Von der Sperre bis zur TX-Auswahl

Jeder Weg zu den drei Stellen in `servicePrintFeatures()` führt über 0x32fee und 0x32ff0. Unter gesperrten Interrupts erhält 0x1ec84 in r24 den Wert 8. Bei 0x1ec90 setzt der Code über Z+16 das Bit 3 in 0x0a45. Anschließend löscht er bei 0x1ec6e OCIE0A. Im Vordergrund bis zur jeweiligen Unterbrechung prüft das Programm 132 Befehlsadressen einschließlich der drei weiteren Unterprogramme. Die einzigen Speicherziele von STS dort liegen in 0x0a8d bis 0x0a90. Es gibt keine indirekten Schreibbefehle in diesem Abschnitt.

Der [Abgleich der direkten und indirekten Interruptzugriffe](solo_irq_objects.md) erfasst auch beliebig viele zwischenzeitlich ausgeführte Dienste. Nur Timer1 kann 0x0a45 ändern. Bei 0x1ec90 setzt er Sperrgründe per ODER, bei 0x313c0 löscht er mit 0xfb allein Bit 2. Die bestehende Sperre mit Bit 3 übersteht beides. Damit führt 0x2edb8 nach dem Laden bei 0x2edb4 zur frühen Rückkehr über 0x2edba. Der vollständige Timer1-Graph kann 0x2ee72 dann auf keinem Weg erreichen. Der bereits abgeschaltete Vergleich bleibt bis zur Ausführung des unterbrochenen Vordergrunds gesperrt.

## Bis zur ersten Empfangslücke

Anschließend gelten die bisherigen Bedingungen ohne erneute Aktivierung im Vordergrund. [Reguläre neue Timer1](solo_tx_fg_disarm.md) erreichen 0x2ee72 erst nach mindestens 34 Auswahlen. Für die sieben betrachteten Auswahlen genügt daher die vorhandene Rechnung mit COMPA frühestens ab Takt 2.531. Bei 0x3306c bleiben beide Sprungrichtungen offen. Bei 0x33070 und 0x33072 werden zusätzlich die [beiden Fälle der Terminalprüfung](solo_tx_fg_terminal.md) getrennt ausgewertet. Für Wege ohne Veröffentlichung des Terminalwerts bleibt die gesamte Konkurrenz neuer Timer1 bestehen. Mit Veröffentlichung kann ein regulärer neuer Timer1 nur davor eintreten.

| Vordergrund | TX bis | Paare vorher | Paare danach | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 418 | 400 | 3.066.641 |
| Breit | 74 | 379 | 361 | 2.796.465 |
| Fortgesetzte Fahrt | 84 | 313 | 313 | 2.486.086 |
| Fortgesetzte Fahrt | 74 | 282 | 282 | 2.258.761 |

Die vier Negativkontrollen verändern einzeln die Sperrkonstante, die Löschmaske, das ODER und die Adresse des Sperrtests. Alle vier Abweichungen müssen auffallen. Die Rechnung umfasst 10.196 gemeinsame Phasen und endet an der ersten Empfangslücke. Die üblichen Annahmen zu Timerbetrieb, Objektzuordnung, Stack und Registern bleiben bestehen. `releaseProof=False`.

```sh
python3 -B solo_tx_fg_inhibit.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
