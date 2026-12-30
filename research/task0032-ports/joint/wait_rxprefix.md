# X44 · Gemeinsame Lesefrist bis zum LF von N14

**Im festen Referenzprofil von Arduino #2995 sind die vier UDR-Lesungen
von G28 und alle 64 Lesungen des zweiten ASCII-Blocks abgedeckt.**
Für die fünf zuletzt offenen Positionen ergibt der [gemeinsame
Prüfer](wait_rxprefix.py) die folgenden Altersgrenzen. Gerechnet wird
vom Byteende bis zum Lesen von UDR0. Die Frist beträgt jeweils
1.279 CPU-Takte einschließlich.

| Position ab M104 | Mit dem bisherigen COMPB-Preis | Mit der bekannten ADC-Teilsumme | Höchster Wert in der Simulation |
|---|---:|---:|---:|
| 56 | 1.134 | 1.130 | 394 |
| 57 | 1.274 | 1.270 | 321 |
| 58 | 1.268 | 1.264 | 732 |
| 63 | 1.276 | 1.276 | 527 |
| 64 | 1.276 | 1.276 | 424 |

Die ersten beiden Zahlenspalten behandeln jeweils das erste wartende
Byte. Ist der Vorgänger bei diesem Byteende noch ungelesen, gilt der
[Nachweis für die zusammenhängende Folge](wait_rxpair.md). Er enthält
auch Fälle bis 1.279. Eine allgemeine Reserve von drei Takten für
den gesamten Block folgt aus dieser Tabelle daher nicht.

## Geltungsbereich

Die [Startrechnung](wait_rxstart.md) liefert 1.210, 1.047, 1.047
und 577 für G28 mit LF. Der zweite Teil beginnt am gebundenen
Schleifenkopf nach erfolgreicher Referenzfahrt. Die Zeitangaben
mit Pluszeichen beziehen sich auf das erste Byteende 10.000 Takte
später. Der [Schnitt kurz vor dem ersten Byte](wait_rxphase.md)
bindet die dritte Z-Flanke, die Uhr und die übrige Vorgeschichte
bis vor die Timer1-Auswahl. Es gelten die [Hostregel](wait_activeascii_host.md)
und das [enge Profil](wait_rxbusy.md) einschließlich gültiger
Register und Speicherobjekte, des Timer- und Interruptmodells,
ruhender Tasten und der geprüften Heizbedingungen. Die Byteenden
folgen im Abstand von genau 640 Takten. Keine anderen Befehle,
Leitungsfehler, Bedienaktionen oder Neustarts.

Ab dem gebundenen Schnitt werden die oberen Endschalterabfragen
und DIR-Lesungen bei der Korrektur einzeln freigegeben. Die anderen
modellierten Eingänge und ihre Zeitlage bleiben fest. Die acht
[Wandlerwerte vor der Veröffentlichung](wait_rxsum.md) beeinflussen
den Eintritt in den frühen Timer1 nicht. Die [vollständige Serie](wait_rxsample.md)
erlaubt für die neun fehlenden Werte und die erste Probe der nächsten
Serie je 0 bis 1.023 unter den dortigen Voraussetzungen. Aus der
Teilsumme 2.461 entstehen nur gültige Rohwerte von 307 bis 1.458.
Für B25472 genügen dadurch 489 statt 493 Takte. Nur Fälle, die B25472
wirklich in ihrer Schranke enthalten, erhalten die vier Takte Abzug.

## Weshalb der frühe Timer1 bei Zeichen 57 reicht

1. Die [erste Veröffentlichung in der Bewegungsqueue](wait_rxenqueue.md)
   liegt nach der jeweiligen Lesefrist. Der alte Leerlauf ab +32.999
   ist bis +35.167 beendet. Sein nächster Vergleich ist entweder
   +34.861 oder +36.000. Beim Byteende +35.840 kann deshalb nur die
   kurze Fortsetzung laufen. Ohne alten Timer1 gelten die gemeinsamen
   Grenzen der [Nachbarpositionen](wait_rxflank.md).
2. In allen [2.048 Präfixen mit dieser Fortsetzung](wait_rxpins.md)
   ist der TX-Ring leer. Die ersten 55 Bytes sind gelesen. Die
   Auswahlverzögerung zusammen mit einem noch möglichen leeren TX
   kostet höchstens 62. Bis zum Byteende bleibt höchstens RX 56
   zu 82 Takten. Kein Vordergrund kann im laufenden Timer1 nachlegen.
3. Der alte Timer1 hat seine letzte Öffnung spätestens bei
   34.861 + 62 + 82 + 640 = **35.645**. Für eine erste Verspätung
   nach seinem RETI zählen höchstens 1.119 eigene Takte, also bis
   **+36.124**. Erst danach werden Überlauf und COMPB fällig.
4. Ab RETI zählen maximal 212 für den Vordergrund, 172 für einen
   frischen Leerlauf bis zur dritten Öffnung, 80 für den Überlauf,
   489 für COMPB und 33 bis UDR. Es ergeben sich
   36.124 + 212 + 172 + 80 + 489 + 33 − 35.840 = **1.270**.
   Auch eine Anhebung des regulären Vergleichs ist enthalten.
   Der nächste mögliche Z-Termin liegt erst ab +43.863.

Für 56 und 58 greift die [Rechnung ab dem offenen Timer0-Flag](wait_rxflank.md).
Bei 63 und 64 begrenzt der [Heizrahmen bei ausgeschalteter Bettanforderung](wait_rxframe.md)
den verbleibenden Dienst. Ein anfangs voller Sendering kann im
betrachteten Intervall auch den [blockierenden Schreibfehler](wait_rxtx.md)
nicht zuerst auslösen. Dafür fehlen selbst mit der minimalen
Interruptarbeit 786 Takte.

## Was bis N15 noch vorausgesetzt wird

Für die letzte Veröffentlichung einschließlich RX-RETI genügen
je Block weitere 49 Takte. Das Alter einer offenen Zeile bleibt
damit bei höchstens drei bzw. sechs Millisekunden. Unter den
[Leserbedingungen](wait_activeascii.md) und den zusätzlichen
[Bedingungen für den Sender](wait_rxhandoff.md) bei M und C bleiben
31 Takte nach dem letzten leeren TX bis zum ersten V2-Byteende.
Die Benutzung des Lesers, Verfügbarkeit der Ausgabe, die Dienstgrenzen
und das Ausbleiben zusätzlicher Schreiber über die spätere Bewegung
bleiben Voraussetzungen. Die UDR-Fristen des binären Druckauftrags
sind eine eigene Prüfung. Weder ein abweichender G28-Vorlauf noch die
Kombination aller Startversätze mit allen Eingangswerten ist erfasst.
Keine allgemeine Transport-, Server- oder Hardwarefreigabe.

## Wiederholung ohne doppelte Kaltstarts

Ab `research/task0032-ports` mit aktiven Assertions. In einem lokalen
Berichtsordner je Tabellenzeile den vollständigen Standardausgabestrom
oder die unveränderte Ergebniszeile samt LF als `<Name>.log` ablegen.
Die 14 Kennungen sind an SHA-256 gebunden. Schon vorhandene Ergebnisse
mit denselben Eingaben und Werkzeugen bleiben verwendbar.

| Name | Prüfer |
|---|---|
| start | [G28](wait_rxstart.md) |
| pair | [Vorgänger und die übrigen Positionen](wait_rxpair.md) |
| phase | [Z-Uhr, Rechenlauf](wait_rxphase.md) |
| enqueue | [Queue, Rechenlauf](wait_rxenqueue.md) |
| sum | [ADC bis zur Auswahl](wait_rxsum.md) |
| sample | [ADC bis zum Blockende, Rechenlauf](wait_rxsample.md) |
| flank | [Zeichen 56 und 58](wait_rxflank.md) |
| frame | [Zeichen 63 und 64](wait_rxframe.md) |
| tx | [Sendeschleifen, Rechenlauf](wait_rxtx.md) |
| handoff | [Übergabe](wait_rxhandoff.md) |
| planner, txseed, cut, pins | Gemeinsamer Lauf unten oder die jeweiligen Einzelprüfungen |

Der Modus `capture` erzeugt nur die vier letzten Dateien aus einem
gemeinsamen Start. Der Prüfer liest den Speicher am Schleifenkopf,
verfolgt auf einer Kopie die kurze Strecke bis zum Z-Schnitt und
beginnt die Verzweigungen am ursprünglichen Zustand. Er überschreibt
keine der vier Dateien. Bei bereits vorliegenden Ergebnissen genügen
die letzten beiden Befehle.

```sh
python3 -B joint/wait_rxprefix.py capture "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" "$RUN" "$REPORTS" --jobs 7
python3 -B -m unittest joint.wait_rxprefix_test
python3 -B joint/wait_rxprefix.py "$REPORTS" | sha256sum
```

SHA-256 der gemeinsamen Ergebniszeile mit LF
`025447f51c0b2c057c04401e4caea00d10a2f408b37c3eb43b812b835b915763`.
