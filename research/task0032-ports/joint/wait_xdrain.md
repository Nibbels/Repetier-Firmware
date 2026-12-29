# X44 · Nach 20 X-Schritten ist der Sendeinterrupt aus

**Stehen nach der letzten Veröffentlichung höchstens 18 Bytes im
Software-Ring, genügen 20 vollständige X-Schritte bis zur leeren
Bewegungsqueue.** Unter den unten genannten Bedingungen ist UDRIE0 dann
gelöscht. Das schließt auch einen verschachtelten TX ohne Daten aus.
Bis zu zwei Zeichen können sich noch in der UART befinden.

Die Zählung beginnt nach der Freigabe des Senders. Bei der letzten
Einzelbyte-Veröffentlichung wie dem LF von `busy: processing` kann sie
bereits direkt nach dem Speichern des neuen Kopfes beginnen. Dasselbe
gilt für einen letzten Block mit höchstens elf neuen Bytes. Die
Ringgrenze von 18 umfasst in allen Fällen auch ältere Antworten.

## Eine Auswahl innerhalb der X-Buchung

Der [Prüfer](wait_xdrain.py) übernimmt den vollständigen
[Timer1-Graphen](wait_job_e.md). In allen drei Kontexten gibt es 14
aufeinanderfolgende offene Befehlsgrenzen vom SBI bei `0x2d65e` bis
einschließlich der Auswahl vor der CLI bei `0x2d688`. Die 22 eigenen
Takte dazwischen verändern nur den X-Ausgang, Register und den
X-Zähler. Ein gezählter Schritt umfasst das ganze Fenster. Eine
steigende Flanke allein genügt am rechten Rand nicht.

Angenommen, UDRIE0 ist gesetzt, UDR ist schon am Anfang frei und TX
kommt nie zum Zug. An jeder Stelle muss dann ein anderer Dienst gewinnen.
Der laufende Timer1 kann sich selbst nicht unterbrechen. Andere Dienste
kehren ohne eigene Verschachtelung zurück. Der wiederaufgenommene
Befehl nach RETI führt genau zur nächsten Auswahl.

Betrachte das erste der folgenden Ereignisse oder die 14. Auswahl,
je nachdem, was zuerst kommt. Zeiten gelten ab der ersten Auswahl.

| Ereignis | Vorher höchstens | Kosten je Dienst | Ereignis frühestens |
|---|---:|---:|---:|
| Drittes COMPA | 2 | 262 | 4.940 |
| Drittes COMPB | 2 | 850 | 4.096 |
| Dritter Überlauf | 2 | 87 | 16.384 |
| Achter RX | 7 | 82 | 3.168 |

Mit allen 13 Diensten vergehen höchstens
22 + 2 × 262 + 2 × 850 + 2 × 87 + 7 × 82 = **2.994 Takte**.
Damit kommt keines der vier Ereignisse früh genug. Eine 14. fremde
Auswahl ist ausgeschlossen.

* Bei festem E-Intervall 36 bis 40 gilt der
  [autonome Abstand](../advance/spacing.md) von mindestens 2.470
  Takten zwischen zwei Auswahlen. Die erste darf schon anstehen.
  Innerhalb der Buchung gibt es keine neue Freigabe des E-Timers.
  Zwischen X-Schritten darf sich der Zustand ändern.
* Für COMPB und Überlauf zählen jeweils ein altes und ein sofort neu
  fälliges Flag. Timer0 läuft mit Teiler 64. Vorausgesetzt ist das
  [warme Raster](wait_counts.md) mit Fortschaltung von OCR0B um 64
  vor dem nächsten Vergleich. Für ein drittes Flag müssen zwei neue
  Fälligkeiten mindestens eine Periode auseinanderliegen.
* Vor der ersten Auswahl läuft kein fremder Dienst mehr. Bei zwei
  fertigen Empfangsbytes wäre ein drittes sofort möglich und das
  achte nach fünf weiteren Zeichen. Bei drei fertigen Bytes ist
  auch das Schieberegister belegt. Das vierte braucht mindestens
  608 Takte, das achte mindestens 608 + 4 × 640 = 3.168.
* Die Preise für A und Überlauf enthalten die Reserve der
  Vektorprüfung. Für B gilt die [warme PWM-Rechnung](pwmprice.md)
  mit freigegebenen Tasten im passenden Zustand, X24 aus, gültigem
  ADC-Kanal, laufender Heizfrist und ohne Direktfahrt. Erneutes
  Lesen und Synchronisierung der Timer3-Proben sind zulässig.
  Die günstigere pauschale Grenze von 691 wird nicht benötigt.

### Ein kurzer alter E-Rest ist ebenfalls möglich

Ist vor dem ersten A noch ein positiver Rest unter 36 übrig,
verbraucht A diesen vollständig. Bis zum Laden von TCNT0 vergehen
mindestens 101 Takte. Das kleinste neue Ziel liegt zwei Zählerstände
weiter. Das Flag erscheint einen Tick nach Gleichheit. Damit gelten
101 + 2 × 64 + 1 = 230 Takte bis zum nächsten A und wieder mindestens
2.470 bis zum dritten. Ohne erneutes Aktivieren kann kein zweiter
kurzer Rest entstehen.

Für diesen Fall nutzt der Prüfer zusätzlich den intakten ADC-Zähler.
Von zwei aufeinanderfolgenden B kann höchstens einer eine Messreihe
veröffentlichen. Dabei setzt er den Zähler zurück. Bis zur nächsten
Veröffentlichung sind 32 erfolgreiche Proben nötig. Zwei voneinander
getrennte Rechnungen im PWM-Graphen sperren entweder die Veröffentlichung
bei `0xe0c8` oder die Rücksetzung bei `0xe102`. Ohne diese Wege kostet ein
vollständiges B selbst mit Heizrahmenbeginn höchstens **467 Takte**.
Damit sinkt die Summe auf 2.611, unter die neue Grenze 2.700.
Mit zwei vollen Preisen von 850 reicht diese Abschätzung nicht.

## Warum ein Byte nur ein Fenster aufhalten kann

Vom ersten zum nächsten X-Fenster vergehen mindestens 666 eigene
Takte. Pro Timer1 ist nur eine solche Flanke möglich. Selbst ab der
letzten Auswahl bleiben bis zur nächsten ersten mindestens
666 − 22 = **644 Takte** ohne eingeschobene Dienste.

1. Ist UDR am Anfang belegt, ordnen wir dem Fenster das dort wartende
   Byte zu. Es geht spätestens nach 640 Takten ins Schieberegister.
   Dasselbe Byte kann das nächste Fenster nicht mehr aufhalten.
2. Ist UDR frei, muss TX im Fenster gewinnen. Wenn UDRIE0 danach noch
   aktiv ist, hat TX ein Softwarebyte entnommen. Schon der kürzeste
   schreibende [TX](wait_tx.md) kostet 74 Takte, davon 42 bis zur
   Übergabe. Selbst bei Auswahl unmittelbar vor der CLI vergehen
   bis zur nächsten ersten Auswahl mindestens 644 + 74 = 718 Takte
   ab Auswahl und **676 ab Schreiben**. Eine zweite Zuordnung durch
   ein dann noch volles UDR ist unmöglich.

Ein TX zwischen Fenstern verbraucht ebenfalls eines der Softwarebytes.
Ohne Nachfüllen können daher höchstens 18 Schreibdienste und ein
anfänglich volles UDR insgesamt 19 Fenster erklären. Spätestens im
20. muss ein TX den leeren Ring feststellen und UDRIE0 löschen.
Jede kleinere Belegung verkürzt diese Grenze entsprechend.

## Ab wann zählt die letzte Veröffentlichung?

Beim Speichern von `tx_.head` kann die Freigabe noch ausstehen. War
UDRIE0 bereits gesetzt, bleibt die Bedienung aktiv oder die UART
entleert den Ring und der Vordergrund lässt ihn abgeschaltet.
War UDRIE0 aus, muss der alte Ring leer gewesen sein. Das folgt
aus dem einzigen Vordergrundproduzenten, der die vorige Freigabe
bereits abgeschlossen hat, und dem alleinigen Abschalten bei leerem
Ring im TX. Dann warten genau die neu veröffentlichten Bytes.

| Letztes Speichern | Befehle danach bis zur Freigabe | Neue Bytes bei zuvor ausgeschaltetem TX | Dann genügen |
|---|---:|---:|---:|
| Einzelbyte `0x2a09e` | 13 bis `0x2a0c8` | 1 | 16 |
| Block `0x2a02a` | 7 bis `0x2a040` | bis 11 | 20 |
| Block `0x2a02a` | 7 bis `0x2a040` | bis 18 | 27 |

Die Einzelbytevariante erhöht noch den 16-Bit-Veröffentlichungszähler.
Nach jedem Timer1 kehrt die CPU zum Vordergrund zurück und führt
mindestens einen seiner Befehle aus. Höchstens 13 bzw. sieben
X-Fenster können deshalb vor der Freigabe verstreichen. Der Prüfer
führt beide Wege einschließlich der Fälle mit bereits entleertem
Ring in allen 64 × 64 Kopf- und Endlagen und für beide Maskenzustände
aus. Die Tabelle gilt nur für die abgeschaltete Ausgangslage. Bei
unbekanntem Ausgangszustand zählt das Maximum mit der 20er-Grenze.

## Geltungsbereich und Nachprüfung

Vorausgesetzt sind intakte Register, Stack und Objekte, die
[geprüften Schreiber](../solo_pair_audit_foreground.md), die wache CPU,
nur die Vektoren 17, 21, 22, 23, 25 und 26 sowie die aktive UART mit
250.000 Baud und 8N1. Keine Störung, erneute Ausgabe oder fremde
Freigabe bis zur betrachteten Stelle. Die Voraussetzungen für das
laufende PWM-Raster gelten in allen vier Bildern. Der Nachweis zählt
weder die tatsächlichen X-Schritte nach der letzten Ausgabe noch die
wirkliche Ringbelegung. Ob beides für die konkrete Druckfolge zutrifft,
ist gesondert zu prüfen.

Mit [den gebundenen Eingaben](../solo_auto.md#wiederholen), NetworkX
3.4.2 und aktiven Assertions erhält `joint/wait_xdrain.py` der Reihe
nach Quellverzeichnis, Beobachterverzeichnis und die vier Archive
#2995, #1431, #3000, #1436. Die Graphen aus #2995 und die ausgeführten
Veröffentlichungswege stimmen an insgesamt 8.702 Adressen überein.
Die Vektorpreise für RX, Überlauf und TX werden aus jedem Bild
nachgerechnet. [Sechs Tests](wait_xdrain_test.py) prüfen unter anderem
Gleichstand, einen zusätzlichen Ringplatz und alle Startbelegungen.
SHA-256 der sortierten JSON-Zeile mit LF
`7a701aef6fbbddb672fbe925e01fe30a72fa49e313a580aa62d9fd4645902406`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
