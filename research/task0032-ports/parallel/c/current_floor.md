# Früheste V1-Quittung auf f37aed6b

Für A und D ergibt der [Prüfer](current_floor.py) auf X44 in Arduino
#3006 und Native #1442 dieselben Untergrenzen. Zeit in CPU-Takten
ab dem ersten Startbit von N58, 640 Takte je Zeichen. Der Host
beginnt N59 frühestens am Ende von N58.

| Paket | Letztes Byte fertig | Befehls-FIFO | ACK vorgemerkt | TX-Kopf veröffentlicht | Erstes ACK-Byte in UDR0 | LF fertig |
|---|---:|---:|---:|---:|---:|---:|
| N58 M105 | 4.480 | 5.493 | 5.555 | 6.380 | 6.422 | 10.902 |
| N59 G1 | 16.640 | 17.810 | 17.872 | 18.709 | 18.751 | 23.231 |

Die Werte schließen frühere Ereignisse im geprüften Pfad aus. Der
tatsächliche Empfang kann deutlich später bedient werden. Die Annahme
in die Befehls-FIFO belegt weder Ausführung noch sichere Umplanung.

## Wie die Untergrenzen entstehen

1. Gesunder RX wie in der [Byteprüfung](binary.md). Der letzte
   Empfang benötigt 82 Takte bis einschließlich RETI. Der Vordergrund
   muss danach den Ringkopf bei `0x2cec0` lesen, damit genau dieses
   Byte am aktuellen Leseindex sichtbar ist. Bis `0x2cee8` braucht
   er 19 Takte bei leerem Markerpräfix, sonst 21. Alle 256 Ringlagen
   mit Präfixzähler 0 und 255 geprüft.
2. [V1-Parser](binary.py) mit neu gebundenen Beobachtungsstellen,
   24 Zwischenbytes und je 24 Abschlüsse pro Paket wie im alten
   Prüfer. Ab `0x2cee8` bis zum Epilog bei `0x2cd8a` mindestens
   1.070 bzw. 1.227 Takte. Das sind jeweils 96 Takte ab ACK-Absicht.
3. Normaler Aufruf von `readFrame` bei `0x2dcf4`, keine Störung,
   kein Abbruch, Platz für sieben Zeichen beim ersten Sendeversuch.
   Der Prüfer führt den Epilog und den folgenden Aufruf bis
   einschließlich TX-Kopf bei `0x33a54` aus. Das dauert 729 bzw.
   741 weitere Takte. Er prüft die exakten Antwortbytes an allen
   64 Kopfpositionen bei leerem Ring und sieben freien Plätzen.
   Die einzige Abfrage des Leseindex vor Veröffentlichung dient
   dem Platzvergleich. Bei gefülltem Ring mit weniger als sieben
   freien Plätzen ist der spätere Versuch hier nicht geprüft.
4. Der UDRE-Dienst kann das erste Zeichen der neuen Antwort erst
   nach Veröffentlichung entnehmen. Selbst bei sofortigem Eintritt
   braucht er an allen 64 Positionen 42 Takte bis zum Schreiben von
   UDR0 bei `0x33966`. Dann benötigen die sieben Zeichen mindestens
   4.480 Takte. Ältere Ausgaben, andere IRQ und Wartezeiten können
   die Antwort verzögern. Die Rechnung setzt kein USB-Timing voraus.

## Folgerung für das Fünferfenster

Bei m weiteren Antwortbytes zwischen LF58 und dem Anfang von ACK59
gilt im geprüften Pfad LF59 ≥ max(23.231, 10.902 + (m + 7) × 640).
Für den zweiten Term genügt der geprüfte Pfad von N58. Eine wegen
Platzmangels verschobene ACK59 kann diese Drahtzeit nicht verkürzen.
Bei durchgehendem N58 bis N63 verlangt die [untersuchte Lage](windows_ack.md)
LF59 zwischen 64.627 und 64.639. Bereits **77 weitere Bytes** ergeben
mindestens 64.662. Bei 76 ergibt sich 64.022, was allein keinen
Ausschluss erlaubt. Mit 84 weiteren Bytes liegt die Grenze bei 69.142.
Im [Hostmodell](../../joint/solo_host_check.py) beginnt N64 bei
max(Ende N63, LF59 + 640), also bei 77 bzw. 84 weiteren Bytes frühestens
bei 65.302 bzw. 69.782. Es ist offen, welche Antworten tatsächlich
zwischen beiden ACK stehen und ob der erste Sendeversuch für N58 gelingt.

Ab `research/task0032-ports` mit CPython 3.12, aktiven Assertions
und NetworkX 3.4.2 ausführen. Die ZIP-Prüfsummen sind im Prüfer gebunden.

```sh
python3 -B -m parallel.c.current_floor /pfad/18417850806.zip /pfad/18417686577.zip
```
