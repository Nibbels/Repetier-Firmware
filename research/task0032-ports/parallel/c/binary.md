# V1 · Vom letzten Byte zur frühesten Quittung

Der [Prüfer](binary.py) verwendet in beiden **verlinkten Programmen**
#3000 und #1436 die 217 Binärpakete der [gepufferten Folge](refill.md)
mit N232. Das ASCII-M400 an N229 gehört zur
[separaten Prüfung der Reihenfolge](recovery.md). Es wird keine
binäre Kontinuität über N229 vorausgesetzt. Ergebnisse einschließlich
der eigenen Takte stimmen für beide Bilder exakt überein.

## Eintritt am Byte

Ab `0xf670` liegt das gelesene Byte in r22. Es gelten die
[Register-, Stack- und Objektbedingungen](../../joint/wait_activeparse.md)
der Byteprüfung. Die selbst geprüften V1-Felder enthalten die primäre
Maske, die gelöschte Erweiterung, N, das auf zwei Bytes erweiterte G
oder M und die vorhandenen Argumente. Beim Wechsel zu V1 nach M400
genügt dieselbe erwartete Nummer im gesunden Pfad. Es wird keine
Wiederholungsentscheidung unterstellt.

Für **3.750 Zwischenbytes** stimmt das resultierende Präfix und
es gibt noch keine Annahme. Der Prüfer liest keine unbekannten
Befehlsfelder, nicht gelieferten Daten oder undefinierten Register.
Beim letzten Byte durchlaufen beide Schreibplätze, Belegungen null
und eins sowie die sechs zulassenden Phasen 0 bis 5 die
**5.208 Abschlussfälle** je Bild. Das berücksichtigt eine mögliche
schon belegte FIFO. Es garantiert keine rechtzeitige Rückkehr zum
Parser, keinen unveränderten IRQ-Zeitpunkt und keine Bedienung eines
vollen Puffers. Die Zeitprüfung für Teilpakete muss erhalten bleiben.

| Fall | Zahl Abschlüsse | Bis FIFO-Belegung bei `0x102a0` | Bis ACK vorgemerkt bei `0x36e68` |
|---|---:|---:|---:|
| G1 mit E, 19 Byte | 4.608 | 1.065–1.071 | 1.127–1.133 |
| G1 ohne E, 15 Byte | 408 | 1.002–1.007 | 1.064–1.069 |
| M105 und M114, je 7 Byte | 144 | 912–913 | 974–975 |
| M104 und M140, je 11 Byte | 48 | 975–976 | 1.037–1.038 |

Gezählt werden die eigenen Takte des Parsers ab dem letzten Byte
bei `0xf670` einschließlich des jeweiligen STS. Der Programmzähler
zeigt schon auf den Folgebefehl. Die erste Spalte der Zeitmessung
erfasst den Schreibzugriff auf die Zahl der wartenden Befehle.
In der zweiten ist die Antwortabsicht gespeichert. **Der TX-Kopf
ist damit noch nicht geschrieben.** Die Nummer nach dem letzten
Byte, alle benötigten Befehlsfelder und die genaue Zahl der Einträge
werden ebenfalls geprüft.

## Ergebnis für A und D

[Zusatzprüfer](binary_floor.py) mit N58 und N59. Die Empfangs-ISR
läuft bei intakter Aufnahme in 82 Takten einschließlich Eintritt.
Der Prüfer führt sie in jedem der 256 Ringanfänge bei Belegung 0
und 254 aus. UDR-Lesung bei +33, Kopf bei +55, Rückkehr bei +82.
Jeweils mit 255 belegten Plätzen wird stattdessen der Verlust erkannt.
Rückkehr vor Verarbeitung im Vordergrund vorausgesetzt.

Alle Zeiten in CPU-Takten bei 16 MHz ab Anfang des ersten Startbits
von N58. V1 bei 640 Takten je Zeichen. Zur Untergrenze gehört nur der
letzte erfolgreiche RX-Dienst, dann der bis zum jeweiligen Speichern
unvermeidliche Parserweg. Weitere RX, Aufruf- und Rückkehrkosten, Zeit
im Empfangsring und Versandvorbereitung erhalten keine Gutschrift.

| Paket | Letztes Ende ohne Pause | FIFO frühestens | ACK vorgemerkt frühestens | LF auf Draht fertig frühestens |
|---|---:|---:|---:|---:|
| N58 M105 | 4.480 | 5.474 | 5.536 | 10.016 |
| N59 G1 | 16.640 | 17.791 | 17.853 | 22.333 |

Für N59 sind die Werte dieses Pakets vier Takte höher als das Minimum
über alle 19-Byte-G1. Bei N58 kann vor +5.536 **keine von dieser
Zeile ausgelöste** TX-Auswahl stattfinden. Frühere Ausgaben wie wait
sind eine eigene Frage. Bis LF58 und LF59 werden jeweils weitere
sieben Zeichen gerechnet. Im Fünfermodell kann N63 erst bei
max(Ende N62, LF58 + 640) beginnen, N64 erst bei max(Ende N63,
LF59 + 640). Auch ohne pauschale Reaktionszeit für USB ist die
Annahme des N59 vor +17.791 ausgeschlossen.

Bei [durchgehendem N58–63](windows_ack.md) müsste LF59 für die dort
untersuchte Lage bis +64.639 enden. Ab 79 weiteren Antwortbytes
zwischen LF58 und ACK59 ist das unmöglich. Bereits 10.016 + (79 + 7)
× 640 = 65.056. Bei 78 sind es 64.416, die reine Rechnung genügt
dann nicht. Jede zusätzliche Sendepause auf dem Rückweg kostet Zeit.

## Nachprüfung

Ab `research/task0032-ports`, CPython 3.12 mit aktiven Assertions,
NetworkX 3.4.2. Die Module `parallel.c.binary` und
`parallel.c.binary_floor` erhalten die unveränderten ZIPs #3000
und #1436 in dieser Reihenfolge. Letzteres nimmt optional Zahlen-Dateien
von [refill](refill.md) danach entgegen. SHA-256 der geordneten
Übergangstabelle je Programm als kompaktes JSON ohne LF
`9891b3b2d9e3ea79c0e1f2a141d10b2c4ca0ea7666db877886f0821d240f02c3`.
Keine Freigabe und keine Aussage über Kosten anderer Paketarten.
