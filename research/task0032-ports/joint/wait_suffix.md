# X44 · Welche Bytes beim Start von N21-Byte fünf warten

**Im durchlaufenden Versuch mit negativer Z-Folgestufe wartet
beim Start von Byte fünf nur Byte vier.** Der Empfänger hat noch
einen freien FIFO-Platz. Im [Original](wait_prior.md) sind beide
FIFO-Plätze belegt. Bei 22 der 80 vorbereiteten Originalfälle
liegt zusätzlich Byte vier im Schieberegister und geht am Start
von Byte fünf verloren.

Der [Prüfer](wait_suffix.py) beobachtet den erkannten Start direkt
im bestehenden Empfängermodell. Er protokolliert den Zustand
unmittelbar vor und nach dem Aufruf der ursprünglichen
Ereignisfunktion. Die Zahlen in der Tabelle sind Positionen in
N21. Die fünf vorangehenden N20-Bytes sind bereits gelesen.

| Fälle je Bild | FIFO vor dem Start | Fertiges Byte im Schieberegister | Wirkung des Starts |
|---|---|---|---|
| 22 Originale | 2 und 3 | 4 | Byte 4 verworfen, Überlauf gemeldet |
| 58 Originale | 3 und 4 | keines | Kein Verlust |
| 2.520 mit geänderter Z-Stufe | 4 | keines | Kein Verlust |

Bei einem gleichzeitigen Abschluss der UDR-Lesung und dem
erkannten Start zählt die eingestellte Reihenfolge. Gewinnt im
Original die Lesung von Byte zwei, rückt Byte vier schon vor dem
Ereignis in den FIFO. Gewinnt der Start, ist die Lesung noch
offen und der Empfänger verwirft Byte vier. Der Prüfer kontrolliert
auch die offene Lesung in diesem Gleichstand.

## Wie die frühere Stoppstelle überquert wird

Die Vorbereitung und beide lokalen Annahmen zum gleichzeitigen
COMPB-Flag bleiben wie in der [durchlaufenden Prüfung](wait_handoff.md).
Ab −3.090 gibt es keine neue Vorbereitung von Registern, Stack,
Ringpuffern oder Zeitbasen. Bis zur ersten Empfangslücke nach
Byte drei läuft die bisherige Prüfung vollständig. Der gemeinsame
SHA-256-Wert der bisherigen Spuren und Zustände ist weiter
`cfa62addfdccafb5ad865cbfd47da4dd0d82f433f75fbf4daa9c2b041a12ad7b`.

Die Stoppstelle liegt in der Behandlung der Befehlsgrenze direkt
nach RETI des RX-Dienstes. Die fünf Takte für RETI, der
wiederhergestellte Kontext und die Geräteereignisse sind dort
bereits verbucht. Die Auswahlregel sperrt an dieser Stelle eine
neue Interruptannahme. Beim Fortsetzen ergänzt der Prüfer genau
den noch ausstehenden Eintrag des nächsten Befehls in der Spur.
Der Befehl wird einmal ausgeführt. Alle weiteren Grenzen durchlaufen
die ursprüngliche Auswahl und Kostenprüfung. Der Versuch endet, sobald der Empfänger nach RETI des folgenden
RX wieder leer ist.

## Wann Byte vier gelesen wird

Die Eingabezeiten sind in beiden Versuchsteilen unverändert.
Byte vier ist bei +2.074 + x vollständig, der Empfänger erkennt
den Start von Byte fünf 32 Takte später bei +2.106 + x.
Für x = 1 bis 10 liegen die Startzeitpunkte bei +2.107 bis +2.116.
Im geänderten Versuch ist Byte drei schon an der ersten
Empfangslücke vor dem Abschluss von Byte vier gelesen.

| PL1 und Lage | Ausgeführte CLI `0xe438` | Lesen von Byte vier | RX-RETI |
|---|---:|---:|---:|
| Negativ, x = 1–3 | +1.957 | +2.356 oder +2.358 | +2.405 oder +2.407 |
| Negativ, x = 4–10 | +1.883 | +2.282 oder +2.284 | +2.331 oder +2.333 |
| Richtungswechsel, x = 1–10 | +1.969 | +2.368 oder +2.370 | +2.417 oder +2.419 |

Ab der CLI vergehen 366 oder 368 Takte bis zur RX-Auswahl,
je nach Freigabe nach OUT. Die abgeschlossene Lesung folgt
33 Takte später. Obwohl Byte vier erst **nach** dem Start von
Byte fünf gelesen wird, liegt es zu diesem Zeitpunkt bereits
im FIFO. Die Prüfung kontrolliert die Heizfreigabe, die vier
übernommenen N21-Bytes und die Reihenfolge im Ring. Sie endet
vor dem Abschluss von Byte fünf. Für spätere Bytes oder die
Erreichbarkeit des Ausgangszustands im Druck folgt daraus keine
Aussage.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_suffix_test
python3 -B joint/wait_suffix.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Der Vierbildlauf übernimmt die 80 Originalfälle und alle 2.520
Varianten der durchlaufenden Prüfung pro Bild. Die [Tests](wait_suffix_test.py)
vergleichen Dienstzeiten, Ereignisreihenfolgen und FIFO-Belegungen.
Die Fallzahlen sind gezielte Modellprüfungen und erlauben keine
Aussage zur Häufigkeit auf dem Drucker.

Die vier Berichte und 3.190 abgerufenen Befehlsadressen stimmen
überein. Die sortierte JSON-Zeile mit LF hat SHA-256
`c5eaf331bcb9edcbf064294ff42cbe5b49f14855e76522618a965102a68f3bd0`.

`conditional=True`, `prepared=True`, `continuousModifiedRun=True`,
`fifthStartObserved=True`, `fifthComplete=False`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
