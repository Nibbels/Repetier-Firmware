# X44 · Welche Stellen des N17-Ablaufs in der offenen Tabelle stehen

**Bei der zweiten Heizfreigabe bleibt im geprüften Ablauf auch mit
der zusätzlichen Statusmeldung kein Sendeinterrupt übrig.** Bei der
ersten Freigabe und beiden Sensorzugriffen ist er im Modell mit der
Meldung noch aktiviert. Am zweiten Sensor wartet noch genau ein Byte.

## Vom G1 bis zur letzten Rückkehr aus der Heizfreigabe

Der [Prüfer](wait_dispatch.py) bindet den vollständigen
[Fortschrittsbericht](progress.md) über Prüfsumme, Programme und
Geltungsbereich. Er vereinigt die Vordergrundadressen aller zwölf
Modelle einschließlich beider Z-Varianten und vergleicht **alle 65**
mit den ausgeführten Befehlen. Er setzt die zwölf
[N17-Ausführungen](wait_preheat.md) mit anfangs leerer Bewegungsqueue
bis zur ersten Öffnung nach der letzten Heizfreigabe fort.
Hier läuft der echte TX-Vektor mit drei Anfangsphasen im Modell.
Andere Interrupts sind bei diesen Beobachtungen ausgesetzt.

| Stelle | Eigene Takte ab Einreihen bei 2.000 ms | Softwarebytes mit Meldung |
|---|---:|---:|
| Letztes Byte der Statusmeldung | 1.679 | höchstens 18 |
| Erste Heiz-CLI, nur Hotend | 8.122 | 3 |
| Erste Heiz-CLI, beide Anforderungen | 8.629 | 2 |
| Zweite Heiz-CLI, beide Anforderungen | 15.270 | 0 |

Zeitnull ist das Ende des Schreibens des Queue-Zählers bei
`0x17076`. Der Prüfer übernimmt dabei alle 65 Bytes des neuen
Bewegungsplatzes und vergleicht sie am Ende erneut. Der TX-Kopf
ändert sich zuerst bei `0x2a02a` für die ganze Antwort und bei
2.000 ms danach 18-mal bei `0x2a09e`. Es gilt also die
[Einzelbytegrenze](wait_xdrain.md) für das letzte LF. Bei
1.999 ms fehlt diese Ausgabe. An allen besuchten Tabellenstellen
ist UDRIE0 dann aus.

Bei 2.000 ms sind beide Planerstellen `0x22b14/16` noch vor der
Veröffentlichung des Platzes und ohne TX-Freigabe. Die Sensorstellen
`0x1f412/14` haben erst 13 Bytes und beim zweiten Durchgang noch
eines. In der ersten Heizfreigabe liegen `0xe432/36/38`. Erst die
zweite besucht auch `0xe434`. Dort ist TX bereits aus. Ein
freigegebener TX muss bei Eintritt in Timer1 noch nicht bereit sein.

## Wie viele Paare diese Stellen berühren

Die Zahlen sind Schnitte mit der Ausgangstabelle, jeweils ohne
zusätzliche COMPA-Frist und ohne Z15. Jede Kombination aus Timer1 und
Vordergrund zählt einmal, auch beim zweiten Sensorbesuch.

| Modell | Ausgang | Im Vordergrund besucht | Davon mit UDRIE0 in mindestens einem Versuch | Paar-Phasen dieser letzten Spalte |
|---|---:|---:|---:|---:|
| Breit, TX bis 84 | 273 | 52 | 41 | 303.718 |
| Fortgesetzt, TX bis 84 | 214 | 52 | 41 | 303.096 |
| Breit, TX bis 74 | 266 | 51 | 40 | 303.081 |
| Fortgesetzt, TX bis 74 | 209 | 51 | 40 | 302.545 |

Von den 41 Paaren betreffen 14 die beiden Sensorstellen und 27 die
drei Stellen der ersten Freigabe. Die Schnittbildung überprüft
weder Gleichzeitigkeit noch die Erreichbarkeit des jeweiligen
Timer1-Zustands. **Die allgemeine Tabelle bleibt unverändert.**

## Zweite Freigabe auch mit konkurrierenden Interrupts

Nach der letzten Veröffentlichung beginnt die Rechnung am RET von
`UsbSerial::write` bei `0x2a0cc`. Bis zum Eintritt in die zweite
Freigabe bleiben 13.536 eigene Takte. Nach Abzug von maximal 640
Takten für ein altes UDR gibt es noch 8.007 offene Stellen.
Die [Intervallrechnung](wait_column.md) lässt bei 18 schreibenden
TX und je 608 Takten mindestens 647 Stellen ungedeckt. Unter dem
gemischten Budget reichen die höchstens 593 konkurrierenden Dienste
dafür nicht aus. Bei 19 Bytes bleiben nur 384 ungedeckte Stellen.

Mit der [ersten Öffnung in Timer1](wait_directrx.md) dürfen zusätzlich
3.200 eigene Takte **insgesamt** auf die Timer1-Aufrufe verteilt werden.
Die Zahl der zulässigen Eintritte bleibt an die Zeit gebunden.
Der Fixpunkt für 18 schreibende TX steigt dann auf 266.187 Takte.
Von höchstens 702 Diensten können nur 612 Stellen ohne diesen TX
erklären. Der Abstand von mindestens 35 gilt auch für alle geringeren
Anzahlen. Die zusätzliche Zeit wird nur bei den Dienstpreisen
berechnet, nicht als zusätzliche Gelegenheit im Vordergrund.

Beide Nachweise verlangen den gemessenen Vordergrundweg mit seinen
Öffnungen, gesunden Betrieb, die jeweiligen Dienstbudgets ab RET,
keinen Marker oder Nachschub sowie höchstens 18 Softwarebytes dort.
Die [Planerrechnung](wait_preheat.md) liefert einen bedingten leeren
Ring vor der Statuszeile. Das fortlaufende Zusammenwirken aller
Interrupts über den gesamten Druck bleibt offen.

## Wiederholen

Mit den [gebundenen Eingaben](../solo_auto.md#wiederholen) und der
von [accept.py](accept.py) geprüften vollständigen JSON-Zeile ab
`research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_dispatch_test
python3 -B joint/wait_dispatch.py "$W/source" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Alle vier Programme stimmen an 7.609 abgerufenen Adressen überein.
SHA-256 der sortierten JSON-Zeile mit LF
`fa89782a3ee183c2dff4065bb4f224674d59c6e8b526baf0ceb8fb14e569c21c`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
