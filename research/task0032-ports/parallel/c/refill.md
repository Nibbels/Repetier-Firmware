# Nachschub mit noch laufendem N57

## Ablauf und Wiederholung

[Modell](refill.py) ab Reset mit beiden Heizkanälen, ein Hotend,
konstante ADC-Eingänge, RF2000-X44. Es nutzt die [gebundenen Eingaben und
Peripherie](../../joint/solo_native_contours.md) der bisherigen sechs
Konturen. Keine nachgebaute Firmware, kein Gerät. [Transportprüfung](transport.py)
und [Gegenproben](transport_test.py) mit aktiven Assertions. Für die
Prüfung ist NetworkX 3.4.2 erforderlich. Die Rohspuren bleiben außerhalb
von Git. Aufruf jeweils ab `research/task0032-ports` als Python-Modul.

1. `parallel.c.refill` unter Linux mit PyPy 3.11 v7.3.20. Erstes Argument
   `arduino` oder `native`. Danach in dieser Reihenfolge der Quellbaum
   357988099d0d52480b8ea785bb44b8549069eb46, ZIP #2992, Bootloader-HEX,
   avr-objdump mit avr-nm und avr-objcopy daneben, ZIP #3000, ZIP #1436,
   ein neuer Ausgabeordner. Die beiden ersten Eingaben dienen dem
   vorbereiteten EEPROM. Programm c48c392c aus den Originalarchiven.
   Ohne weitere Argumente sind die beiden N58-Starttakte 146001721 und
   144000000 vorgegeben. Eigene Takte danach ersetzen die Vorgabe.
2. `parallel.c.transport` unter CPython 3.12 erhält die entstandenen
   Zahlen-Dateien als Argumente, beide Bauwege zusammen. Es verlangt bei
   gleichem Start identische SHA-256. Der optionale Schalter `--events`
   erhält einen separaten Zielordner. Die einzelnen Beobachtungen dort
   sind zur Weiterrechnung mit B und D bestimmt.
3. `parallel.c.windows_ack` erhält den Quellbaum c48c392c und dann die
   Zahlen-Dateien. Der zusätzliche Prüfer rekonstruiert Drahtpausen und
   Folgebytes an den ersten beiden neuen Quittungen.

## Einzige Änderung am Ablauf

Bis einschließlich N57 gilt die [gepufferte V1-Folge](../../joint/solo_heated.md)
mit fünf offenen Befehlen. In diesem Modell erlaubt ein vollständiges
nummeriertes ok nach 640 Takten genau einen neuen Befehl. Ein wait,
ein Temperaturbericht oder busy erteilt keinen Kredit. Die nächste Zeile
beginnt frühestens nach dem letzten Bit der vorherigen. N58 M105 wäre
ab 124.379.000 möglich. Der Sender verschiebt das Startbit von N58 und
den bereits eingeplanten Block N59 bis N62. Alle späteren Befehle
folgen der ursprünglichen Regel mit den **neuen** tatsächlichen
Antwortzeiten. Der [PTY-Lauf](../../joint/solo_host_pty.md) belegt
das Format und die Befehlsfolge. Die Sendepause, die genaue Lage der
Temperaturanfragen und die Reaktionszeit sind Modellvorgaben.

Der Vorlauf ist je Bild bis zur ersten Befehlsgrenze ab 140.900.000
gemeinsam. Alle 43 nummerierten Antworten N15–57 sind verbucht.
Die Eingangsliste enthält exakt die fünf noch nicht begonnenen Pakete.
Jeder Zweig läuft im eigenen Prozess weiter. Es wird kein Zustand der
CPU, Peripherie oder Druckersteuerung aus einer anderen Fahrt übernommen.
Einzige geänderte Eingabe ist die Sendepause. Beim ersten Startbit S
wird noch kein Byte der CPU zugänglich. Das erste Ende ist S + 640.
Im ungestörten Block folgt der Abschluss von N58 bei S + 4.480 und
der von N59 bei S + 16.640. Ab da müssen Parser, ACK, Befehlsaufruf
und die [Planungsprüfungen](planner.md) getrennt betrachtet werden.

## Ereignisdatei

Alle Zeitpunkte sind absolute CPU-Takte ab Reset bei 16 MHz.
Die Beobachtung einer Schreibinstruktion liegt an deren Ende.
Nachstehend die Felder je Zeile der optionalen JSON-Ausgabe.

| Name | Felder in Reihenfolge |
|---|---|
| rx | Nummer, Byteindex ab 1, Wert, Startbit, Ende, Auswahl RX, UDR-Lesung, RX-Kopf, RX-Endindex beim Verbrauch |
| tx | Wert, TX-Kopf, Bewegungsbelegung und Zahl der Aufrufe bei Veröffentlichung, UDR-Schreiben, TX-Endindex nach Schreiben, Drahtende |
| commands | Nummer, Startbit, letztes Ende, Eintritt Befehls-FIFO, Veröffentlichung ok, UDR-Schreiben LF, Ende LF, Aufruf, Entnahme aus FIFO |
| lines | Text ohne CRLF, Veröffentlichung Anfang und LF, UDR-Schreiben LF, Ende LF |
| grants | Beginn Heiz-CLI, Bewegungsbelegung, Pufferstände, TIMSK0 |
| layers | Zahl positiver und negativer E-Flanken bis zum jeweiligen Ausgleich |
| sections | Dauer der 64 Seiten und 15 Z-Wechsel in zeitlicher Folge |

RX- und TX-Kopf sowie Endindex bezeichnen jeweils den Zeitpunkt des
Speicherns. Bei einer Abfrage genau zwischen UDR-Schreiben und Freigabe
des TX-Platzes kann dasselbe Byte in beiden Belegungen erscheinen.
Der RX-Ring hat 255 benutzbare Plätze, der TX-Ring 63. Die Prüfung
verknüpft jeden Eintrag mit dem passenden Interrupt und jede Annahme mit
dem letzten entnommenen Byte. Sie kontrolliert alle Quittungen auf dem
Draht, auch wenn der Befehl bereits vor dem Ende seines LF aufgerufen
wird. Das bedeutet noch keine abgeschlossene Bewegung.
