# RF2000-X44 · Antworten für den virtuellen Anschluss

Der [Prüfer](solo_host_identity.py) startet das Programm aus Arduino
#2995 im AVR-Modell. Er verwendet dieselben [Eingaben](solo_contour.md)
und dieselbe synthetische EEPROM-Bank wie der Schichtvergleich. Die
sechs unnummerierten Anfragen gehen einzeln an das Programm. Jeder
Antwort geht in diesem Ablauf `ok 0` mit CRLF voraus.

| Anfrage | Ausgabe nach der Quittung |
|---|---|
| M115 | [Kennung](solo_host_job.py) mit Datum 27.12.2026, RF2000, einem Extruder und REPETIER_PROTOCOL 3 |
| M360 | 44 Zeilen mit `Config:`, insgesamt 1.017 Byte |
| M539 | Keine weitere Ausgabe |
| M355 | `M355: light 1` nach dem Umschalten im Modell |
| M105 | Bei diesem frühen Aufruf keine weitere Ausgabe |
| M114 | `X:0.00 Y:0.00 Z:0.00 E:0.00` |

`M360` ist als Bytefolge ohne Quittung importierbar. Der SHA-256
einschließlich der abschließenden Zeilenenden lautet
`da9baed6cc0162d5c12220a1ee21a67a215980cb0e2dd6c49193e9fa7b7ddef8`.
`InputBuffer:127` bezeichnet den [Sendekredit](../../../Repetier/UsbSerial.h).
`PrintlineCache:40` ist die Zahl der Bewegungsplätze. Die Angabe
`MaxBedTemp:0` gehört zur verwendeten Bank. Die erste
[Temperaturausgabe](../../../Repetier/Commands.cpp) ist erst nach
mehr als 1.000 ms möglich.

Der Vergleich umfasst die 1.389 gesendeten Bytes einschließlich
Starttext und Quittungen. Das Ergebnis gilt für den getesteten
Startzustand. Die Auswahl des Drahtformats durch den Server und
die konkreten USB-Einstellungen des Druckers bleiben separate Fragen.

Ausführung ab `research/task0032-ports` mit aktiven Assertions.

```sh
python3 -B -m joint.solo_host_identity \
  "$src2992" "$zip2992" "$boot" "$objdump" "$prepared2995" "$zip2995"
```
