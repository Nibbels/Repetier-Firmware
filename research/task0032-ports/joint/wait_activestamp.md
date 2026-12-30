# X44 · Alter eines Teilpakets auch bei einer wait-Ausgabe

**Für alle 259 V2-Pakete bleibt das Alter bei einer Leerprobe mit
unvollständigem Paket unter den folgenden Bedingungen bei höchstens
52 ms.** Eine Wiederholung wegen der 201-ms-Frist scheidet so auch
dann aus, wenn der erste Aufruf noch `wait` sendet und der Sendering
anfangs voll ist. Eine eigene Frist für die erste positive Kopfprobe
ist dann entbehrlich.

## Geltung

Arduino #2995, alle [Voraussetzungen der Teilpaketprüfung](wait_activepartial.md).
Insbesondere intakter Parser, richtige Reihenfolge, erfolgreiche
Veröffentlichung im RX-Ring und höchstens 1.279 Takte bis zum Lesen
jedes Bytes. Die 52 ms gelten bei genau 640 Takten Byteabstand im
Paket. Die weiter unten angegebene Grenze für die gesamte Paketdauer
erlaubt auch Pausen. Zwischen den Paketen ist keine feste Pause nötig.

Für den Sender gelten die [Bedingungen der blockierenden Ausgabe](wait_activeblock.md).
Der Vordergrund läuft allein und mit gesetztem I während der Schleife,
UDRIE0 ist bei Rückstand nach Veröffentlichung gesetzt. Die
gemeinsamen Obergrenzen für Timer1, A, B, Überlauf und RX gelten für
jedes Präfix ab der Zeitprobe bei `0x8b58` ohne bereits laufenden
Interrupt, ebenso erneut ab dem Beginn der untersuchten 100 Runden
jeder Wartezeit. Die kurze Sperre der Zeitprobe bleibt eingerechnet.
Keine andere Ausgabe, kein früherer Fehler und kein Reset.

## Bis zur ersten positiven Kopfprobe

Der [Prüfer](wait_activestamp.py) verbindet die beiden Wege durch
`readFrame` mit der Ausgabe bei `0xf6ee`. Deren CALL ist in den
131 Takten bereits enthalten. Der verknüpfte Code bei `0x815e`
liest über `0x6dc0` die vier Zeichen ab Flash `0x1820` und das
Nullbyte. Dazu kommen CR und LF bei `0x7a38`. Genau sechs Aufrufe
des einzelnen Schreibers bei `0x2a05a` sind nötig.

* Ein voller Ring kann nach 64 vollständigen Runden zu je elf
  Takten nicht mehr auf die erste UDR-Freigabe warten. Ohne TX
  würden die nächsten 100 Runden 700 vorrangige Auswahlen verlangen.
  Der erste Fixpunkt erlaubt selbst mit den höheren Preisen nur 413.
  Ein TX bei vollem Ring entnimmt ein Byte. Auch bei einer Entnahme
  unmittelbar nach einer alten Tail-Probe genügen 165 volle Rücksprünge.
* Für den übrigen Weg bis RET genügen fünf Takte je Programmwort
  des ganzen Schreibers. Das enthält auch die letzte erfolgreiche
  Probe und die Veröffentlichung. Mit 58 Wörtern sind das je Byte
  höchstens 290 + 165 × 11 Takte. Für die Rahmenfunktionen kommen
  400 Takte hinzu, einschließlich fünf vollständiger Durchläufe
  des Flash-Lesers. Damit bleiben 131 + 400 + 6 × 2.105 = 13.161
  eigene Takte.
* Höchstens 63 alte und sechs neue Bytes können TX zum Schreiben
  bringen. Jeder leere TX löscht UDRIE0 bei `0x29f18`. Zusätzlich
  zum Anfangszustand kann nur die Veröffentlichung eines der sechs
  Bytes bei `0x2a0c8` erneut freigeben. Damit reichen 76 TX-Dienste
  mit jeweils bis zu 84 Takten. Ohne Ausgabe reichen 64.

| Erste positive Probe | Eigene Takte | TX bis | Mit A/B/Überlauf 231/740/85 | Mit 262/850/87 |
|---|---:|---:|---:|---:|
| Erste Abfrage | 18 | 64 | 125.907 | 302.690 |
| Zweite Abfrage ohne Ausgabe | 109 | 64 | 134.263 | 302.863 |
| Zweite Abfrage nach wait | 13.161 | 76 | 335.252 | 774.080 |

Die beiden letzten Spalten sind die ersten Fixpunkte einschließlich
TX und aller übrigen Dienste, gezählt ab Beginn der Zeitprobe. Das
erste Byte ist bei der positiven Probe bereits veröffentlicht. Ist
es schon vor der Zeitprobe eingetroffen, bleibt dieselbe Grenze gültig.

## Wie viel Pause innerhalb eines Pakets ist zulässig?

Bei 22 Byte kommen bis zur letzten Veröffentlichung höchstens
21 × 640 + 1.279 + 82 = 14.801 Takte hinzu. Damit ergeben sich
einschließlich der Timer0-Restwerte und eines alten Flags **24 ms**
bei den ersten und **52 ms** bei den höheren Preisen. Das Alter
kann nur bei leerer Abfrage mit offenem Teilpaket zum Fehler führen.
Diese Abfrage muss spätestens vor der letzten Veröffentlichung liegen.
Eine spätere Entnahme kann den Zeitstempel nur erneuern.

Für die Frist bis einschließlich 200 ms genügen 3.178.495 Takte.
Statt der 21 festen Abstände darf die Zeit vom ersten bis zum letzten
Byteende des Pakets daher bis zu 2.841.882 bzw. **2.403.054 Takte**
betragen. Die einzelne Untergrenze von 640 und die übrigen Bedingungen
gelten weiter. Ein Takt mehr lässt den oberen Rechenwert auf 201 ms
steigen. Das belegt keine tatsächlich ausgelöste Wiederholung.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie für die Teilpakete.

```sh
python3 -B -m unittest joint.wait_activestamp_test
python3 -B joint/wait_activestamp.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile mit Kennung und LF
`d3c331f64de8a7f5479c7a1581ea977023e8c3c2bdb8a3567ddc35633d7caf21`.
Die [Gegenrechnung](wait_activestamp_test.py) zählt die Fälligkeiten
chronologisch. Sie prüft die Zeitgrenze, die Schleifenkosten und acht
geänderte Eingaben. Die Dienstgrenzen im vollständigen Druckablauf
und andere Gründe für eine Wiederholung bleiben offen.
