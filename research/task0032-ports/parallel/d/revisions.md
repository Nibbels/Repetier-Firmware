# Vergleich der überarbeiteten Prüfer auf X44

[Gebundener Prüfer](revisions.py) mit den Eingaben der
[Vorprüfung](recheck.md) auf 1f6acee1. Für jeden Bauweg vergleicht
er ELF, HEX, Recovery-Text, Symbole und Befehle. Beim Arduino-Paar
zusätzlich die 200 Sketch-Dateien und die relevanten Unterberichte
zu Interrupts, Vordergrund, Heizung, E-Dienst und P0. Alle
Originalarchive wurden auf Länge, SHA-256 und CRC geprüft.

## 40a98a21

[40a98a21](https://github.com/Nibbels/Repetier-Firmware/commit/40a98a217828e93f432119ed5cdaab15132be397)
ergibt auf beiden Bauwegen für X44 dieselben Programme und auf Arduino
dieselben geprüften Unterberichte. Alle sechs Messwerte der
Störungsannahme aus dem Originalprotokoll sind belegt. Bei
eingeschalteter Heizung bestätigen sich alle vier Werte der
[lokalen Vorprüfung](powered_cut.md#gegenprüfung-mit-dem-geänderten-beobachter).
Annahme ab letztem Byteende bei 106 bzw. 107 ms Drahtbeginn in
CPU-Takten. Für M112 sind es 5.738 und 5.863. Für den UART-Rahmenfehler
sind es 14.865 und 15.245.

| Push-Lauf | Artefakt | SHA-256 |
|---|---:|---|
| [Arduino #3004](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575346) | 18413385235 | `05594bf661c809a6363dec737b05e9ec413be64c78ff79203fee709ff2920cee` |
| [Native #1440](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575423) | 18411779851 | `667df5032581229778ecfe813cbf85c7c1dfb5241646e8c7fc4bfee4844c6baf` |
| [Simulation #1960 Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575427) | 18410964230 | `c08f28c53120bf156979d6e0f10ef213685e1c967df9433fba4cbeb01652373a` |
| [Simulation #1960 Uhr](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575427) | 18410837867 | `7e83893ae22d9790d9f516d968294062e2b23f9c8108c56329d69a2f43f6cd08` |

**Der verknüpfte Schuldentest für X44 ist durchgelaufen.**
In `task0032/linked-advance-debt.log` melden RF1000, RF2000-X44
und RF2000v2 ihre abgeschlossenen Fälle. RF2000 fehlt als einziges
Board. [Arduino #3004 insgesamt fehlgeschlagen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575346/job/164629419486).
Der Stack führt über den [Planerfall ohne zusätzliche E-Vorgabe](https://github.com/Nibbels/Repetier-Firmware/blob/40a98a217828e93f432119ed5cdaab15132be397/tools/task0032/nested_e_linked.py#L1425-L1432)
zu AdsStatusOverlap. Fenster 2.079.851 bis 2.081.291,
Wandlungsende 2.080.000, 149 Takte innerhalb des ersten
160-Takte-Bits. Diese Zuordnung ergibt sich aus dem Ausschluss
der anderen drei abgeschlossenen Board-Aufträge. Native und
Simulation bestanden. Diagnose bleibt von der Gesamt-CI getrennt.

Aus dem Forschungsordner mit Python 3.12 und aktiven Assertions.

```sh
python3 -B -m parallel.d.revisions 3004 3002.zip 1438.zip 3004.zip 1440.zip 1960.zip 1960_1.zip
```

SHA-256 der sortierten Ausgabe mit LF
`da8e24adf64c7f196ba308a4aa1738782128664801a9e59b87125fec290a829d`.
