# Vergleich mit dem korrigierten Z-Prüfer auf 137bd167

**Die beiden X44-Programme sind gegenüber 1f6acee1 jeweils
bytegleich. Arduino #3003 ist später abgebrochen.** Die Diagnosewerte
gelten auf beiden Ständen unter denselben Voraussetzungen.
Die gemeinsame Abnahme bleibt offen.

## Eingänge und Gegenprüfung

Stand [137bd167](https://github.com/Nibbels/Repetier-Firmware/commit/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3).
Größen, GitHub-Prüfsummen und CRC geprüft. Die vier ZIPs kommen
aus den folgenden Push-Läufen.

| Lauf | Artefakt | SHA-256 |
|---|---:|---|
| [Arduino #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604) | 18411340317 | `3dac854bfd8642159b767793d1b2a0063f144e2d002dfe22d7842721815db69a` |
| [Native #1439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083509) | 18411415141 | `28df25934b4a5a5eb49fd27f35fb826e6ca476f13048c106884ff6849bc6439a` |
| [Simulation #1959 Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083546) | 18409880598 | `931c588af4fd193449f8e204f3aaab3dc307adca48ce47de2ff975984874844d` |
| [Simulation #1959 Uhr](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083546) | 18408868127 | `ae9fbc0717ec257f38e1b7ee5df2d001007799ffa4e2b5ca9294a6805f165ca6` |

[Archivvergleich](recheck.py) für Arduino #3002 mit #3003 und
Native #1438 mit #1439. Jeweils identische ELF, HEX, Symbole und
Recovery-Textdatei sowie gleiches Disassembly nach Prüfung und
Entfernen des temporären Pfads im Kopf. Beim Arduino-Paar zusätzlich
200 gleiche Sketch-Dateien sowie identische X44-Berichte zu IRQ,
E-Dienst, Vordergrundsperren, Heizantwort, Fortschrittsfreigabe
und P0-Prüfpunkten. Zwischen den Bauarten gilt der gesonderte
[Vergleich mit Sprungtabellen](wrap_current.md). Native und beide
Simulationsaufträge bestanden. Der spätere Stand
[03218968](https://github.com/Nibbels/Repetier-Firmware/commit/03218968a49b80b015a0f058fdc5517c0b5b5d8a)
ändert nur den Abschlussplan.

## Abbruch im TWI-Modell

[Job 164615294004](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604/job/164615294004)
bricht im verknüpften Planerfall mit Extrusion ab. Der Stapel führt
von `advance-debt-linked.py` Zeile 684 über
[`replay_joint_planner_extrusion`](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/nested_e_linked.py#L1449-L1463)
zu [`SingleShotAds.byte`](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/twi_peripheral.py#L46-L79).
Das Protokoll am Abbruch nennt das Board nicht. Sensor ADS1100 am
TWI, getrennt vom internen Temperatur-ADC und von USART DOR.

Zeitnull ist der angenommene erste Wandlungsstart im Sensormodell,
Einheit CPU-Takt. Das dritte Byte läuft von 2.079.881 bis 2.081.321.
Das Ergebnis wird bei 2.080.000 verfügbar, **119 Takte nach Beginn
innerhalb der ersten 160 Takte**. Für dieses Bit fehlt im strikten
Modell die Reihenfolge. Der [isolierte Test](ads_edge.py) reproduziert
die exakte Ausnahme `AdsStatusOverlap` und beide möglichen Werte
0x9c bzw. 0x1c. In beiden Fällen ist der Sensor bei Byteende fertig.
Bei Fertigstellung nach 161 Takten liefert das Modell eindeutig
0x9c, einen Takt vor Bytebeginn 0x1c.

Für A ist dies ein offener Modellfall. Die
[beiden vollständigen Läufe im bisherigen Dauertest](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/nested_e_linked.py#L1384-L1413)
sind das Vorbild. Am jeweils gleichen Anfangszustand beide
Statusbitreihenfolgen mit kontrollierter Zeitlage prüfen,
einschließlich der TX-Reihenfolgen und des Nachweises, aus welchem
Rahmen die DMS-Veröffentlichung stammt. Der isolierte Test
bestätigt weder das betroffene Board noch den weiteren Verlauf.

## Nachvollziehen

Aus dem Forschungsordner, Python 3.12 mit aktiven Assertions.
SOURCE ist der Checkout von 137bd167. Die Reihenfolge der beiden
Simulationsarchive entspricht der Tabelle.

```sh
python3 -B -m parallel.d.recheck 3002.zip 1438.zip 3003.zip 1439.zip 1959.zip 1959_1.zip
python3 -B -m parallel.d.ads_edge "$SOURCE"
```

SHA-256 der ersten Ergebniszeile mit LF
`aa07fbce384e155dd33c8b7b47decc0b63ecb83e1de0efd702c712c497d81544`.
