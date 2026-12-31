# RF2000-X44 · Drei Serverfolgen bis zum Ende der Kontur

Die [Serverbeobachtung](solo_host_pty.md) und die Ausführung des
AVR-Programms sind zwei getrennte Versuche. Der [Sender](solo_host_avr.py)
spielt ab N15 die [rekonstruierten Befehlsfolgen aus Serverlauf 2](solo_host_frames.py)
ein. Die 209 G1 jeder Variante sind an den SHA-256 der dort beobachteten
Rahmen gebunden. Dazu kommen vier M105 an den beobachteten Stellen,
M114 vor und nach dem Druck, M400 und M104 S0. Die Initialisierung
für die Druckfahrt entspricht dem [Vorlauf der Kontur](solo_contour.md)
mit Homing, M104 S210, M105 und ASCII-Zeilensetzung auf N14. Der
[Server-Verbindungsaufbau](solo_host_start.md) ist ein eigener Test.

## Zeitmodell

Die RX-Leitung läuft mit 640 CPU-Takten je Byte. Das erste Startbit
liegt 10.000 Takte nach dem gemeinsamen Einstieg bei Takt 120.474.342.
Der Sender reagiert einen Byteabstand nach dem letzten Bit der
nummerierten Quittung. Das sind 40 µs im Modell. Die künstliche
Quittungsverzögerung der PTY-Messung entfällt. Das bedeutet schnellen
Nachschub ohne USB-Latenzen. Der Sender begrenzt die offenen Befehle
auf die am virtuellen Anschluss beobachtete Anzahl und 127 Byte.

Bei der dritten Fahrt kippt das niederwertigste Bit des letzten
Prüfbytes von N48. Das AVR-Programm meldet den Prüfsummenfehler,
fordert N48 erneut an und sendet ein unnummeriertes `ok`. Der
Sender wartet ab dessen Ende modellierte 17 ms und sendet 64
Nullbytes sowie die fünf ursprünglichen Rahmen. Das ist eine
gewählte Pause. Der PTY-Versuch maß vom Anforderungsbeginn bis zum
Ende der ersten Wiederholungszeile und hat andere Zeitgrenzen.
Erst die nummerierten Antworten geben weitere Aufträge frei.

## Ergebnis am Programm aus #2995

| Folge | Höchstens offen | RX-Bytes ab N15 | Größtes Lesealter in Takten | XY im Mittel |
|---|---:|---:|---:|---:|
| Ping-Pong | 1 / 19 Byte | 3.969 | 755 | 16,8279 mm/s |
| Gepuffert | 5 / 95 Byte | 3.969 | 930 | 16,8287 mm/s |
| Mit Wiederholung | 5 / 95 Byte | 4.128 | 767 | 16,8295 mm/s |

Jede Fahrt erreichte 40 Bewegungszeilen und leerte die Queue
erst am Ende. Die drei Mittelwerte gelten für 89,28 mm XY einschließlich
der Zeit für 15 Schichtwechsel, ohne Anfahrt. Die häufigen Richtungswechsel
und die Z-Fahrten beanspruchen einen erheblichen Zeitanteil.
Allein auf die Z-Wechsel entfallen rund 1,14 der 5,31 Sekunden.
Die Wahl des Sendefensters hatte bei diesem Nachschub kaum Einfluss.
Aus einer vollen Queue folgt keine allgemeine Aussage über Halte
innerhalb der geplanten Bahn.

Der [Prüfer](solo_host_check.py) gleicht alle Byteenden mit den
Lesungen aus UDR0 ab. Die nummerierten Quittungen N15 bis N231
erschienen je einmal in der richtigen Reihenfolge. Die erste der
vier Temperaturabfragen blieb jeweils bei der Quittung. Die übrigen
drei lieferten auch Temperaturdaten. Je drei Meldungen
`busy: processing` und kein `wait` erschienen ab N15.
Alle 64 Ecken je Fahrt stimmen einschließlich der Z-Korrektur
mit der Sollbahn überein. An den Ecken lagen die E-Pulse um ein
bis zwei Schritte vor der gebuchten Menge. Nach M400 bleiben
840 Grundschritte und zwei ECMP-Schritte ohne offenen Rest.
M114 meldet X33,17 Y1,27 Z2,00 E3,00. Der Test umfasst weder
die mechanische Ausführung noch die konkrete Serverinstallation.

## Wiederholung

Ab `research/task0032-ports` mit [denselben Eingaben](solo_contour.md)
und einem leeren Ausgabeverzeichnis außerhalb des Repositorys.
Der Modelllauf kann den unveränderten Vorlauf bis zur Verzweigung
gemeinsam nutzen. Die folgenden Einzelaufrufe starten jeweils neu.

```sh
for mode in ping buffer resend
do
  python3 -B -m joint.solo_host_avr "$mode" "$out/$mode" \
    "$src2992" "$zip2992" "$boot" "$objdump" "$prepared2995" "$zip2995"
done
python3 -B -m joint.solo_host_check "$out"
```
