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

## 25b4c05f

Alle drei Push-Läufe auf
[25b4c05f](https://github.com/Nibbels/Repetier-Firmware/commit/25b4c05f56cc565847e700b24ff268916e51787f)
sind erfolgreich. Im Originalprotokoll des Linked-Laufs sind jetzt alle
vier Boards einschließlich RF2000 mit 48 Fällen je Board abgeschlossen.
Auf X44 stimmen die sechs oben beschriebenen Annahmewerte exakt überein.

| Lauf | Artefakt | SHA-256 |
|---|---:|---|
| [Arduino #3005](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132626) | 18415680993 | `c0ececdb8568327de6972c4ee974e52b0837607b796666a97606d966b8f9aaa4` |
| [Native #1441](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132608) | 18414443569 | `521aa5b8dd6c84c80913ad745515a6343512774cb1fcbb315e06403b652d724e` |
| [Simulation #1961 Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132663) | 18412831934 | `8c53be5dd86d6fbbf17acb1f709b32f4e4befa3f673841df582ca54405ab71f7` |
| [Simulation #1961 Uhr](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132663) | 18412744471 | `39e379e877ab1ed5b0b51737ed001a894bad4e6d0c705ae7777d005bffb1057a` |

Für X44 sind pro Bauweg die oben genannten Programme und geprüften
Unterberichte zu #3002 und #1438 unverändert. Damit gelten die an
diese Eingaben gebundenen Rechengrenzen auch hier, jeweils unter
denselben Bedingungen. Die Gegenprobe ist der frühere Abbruch auf
RF2000 in #3004 bei identischem X44-Programm. Die grüne CI belegt
keine bestimmte Druckvorgeschichte.

Der [neue Stand f37aed6b](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a)
ändert unter anderem BedMesh.cpp, Motion.cpp und PrintLayers.h.
Der Vergleich deckt dieses Bild nicht ab.

```sh
python3 -B -m parallel.d.revisions 3005 3002.zip 1438.zip 3005.zip 1441.zip 1961_1.zip 1961.zip
```

SHA-256 der sortierten JSON-Zeile mit LF
`7ed93b105d6d42cb15592cd09f8620a8a3bf0f24f357a84e5bdcf244e712defe`.
