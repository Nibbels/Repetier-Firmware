# X44 · Leere Queue mit ausgeglichener Z-Korrektur

**Ab der TX-Auswahl bei `0xec26 × 0xe438` braucht der alte Timer1
bei leerer Queue und ausgeglichenem Z höchstens 317 Takte bis
einschließlich RETI.** Dieser Fall ergänzt die
[Übernahme bei belegter Queue](wait_live.md). Ein leerer
Bewegungspuffer allein garantiert weder abgearbeitete E-Schritte
noch ein erreichtes Korrekturziel.

## Abgrenzung

Die Voraussetzungen für den regulären [Leerlauf](../solo_adc_idle.md)
und die geprüfte [Heizfreigabe](grant_clock.md) gelten zusammen.
Der aktive Zeiger, die Queue-Belegung und der E-Vorhalt sind null.
Das Ziel der Z-Korrektur stimmt an beiden Prüfungen mit dem
angewandten Wert überein. Kein Direktauftrag, keine Wiederfreigabe
von E, keine neue Buchung, Pause, Abschaltung oder Störung.
Timer1 sperrt sich selbst. Der alte Dienst kehrt vor die CLI zurück.
Die Heizfunktion erreicht den geprüften Rückweg mit den offenen POP.
Insbesondere gelten die Voraussetzungen für die Reservierung und bei
positivem Tastgrad den gültigen Vergleich. Keine weiteren IRQ-Quellen.

Für RX gelten die ersten [10.196 gemeinsamen Phasen](progress.md).
B und Überlauf sind nicht vor 1.532 fällig. Bei TX-Auswahl ist
der Empfänger leer. Das erste Byte endet während TX, die weiteren
frühestens im Abstand 640. Der Sender kostet höchstens 84. Bei
ausstehendem Empfang kann nur A oder ein frischer Timer1 vorziehen.

## Zeiten ab TX

Der [Prüfer](wait_clear.py) verfolgt die 211 Zustände ab der CLI
einschließlich der Gleichheitszweige bei `0xec84` und `0x30f8e`.
Keine weitere Auswahl, höchstens 312 eigene Takte bis zum RETI
bei `0xe6a2` und fünf für RETI. Auf einem neuen Timer1 werden die
ersten drei Stellen bei `0xe7a4`, `0xe7a6` und `0xe7a8` mit
acht Takten für Eintritt und Sprung angesetzt. Die Zahlen in der
Tabelle gelten jeweils unter allen Bedingungen der betreffenden Zeile.

| E-Timer | Zusätzliche Bedingung | Heizweg | Frischer Timer1 bis Stelle drei | Lesen RX1 | Ende bis zur ersten Lücke |
|---|---|---:|---:|---:|---:|
| Aus | Regulärer Eintritt auch mit Restwartezeit | 516 | 204 | ≤ 1.154 | ≤ 1.371 |
| Höchstens ein leerer Dienst | Freie Heizprobe, stepperWait null, Vergleichsflag bei `0xe796` frei | 392 | 170 | ≤ 1.143 | ≤ 1.276 |

In der zweiten Zeile gelten die [Bedingungen für den leeren
A-Dienst](wait_early.md) mit 145 Takten, Saldo und Restwort null.
Weder ein gehaltener Gegenschritt noch ein Richtungswechsel ist ein
leerer Dienst. Die kurze Eintrittszeit setzt die Gleichheit bei
`0xe716` und den Sprung über `0xe798` voraus.

Solange es noch keine Lücke gibt, kann jede freie Stelle nur A
oder RX auswählen, sofern Timer1 nicht gerade erstmals davor
eintritt. Die drei Stellen im frischen Timer1 reichen für drei RX
oder ein A und zwei RX. Die Rechnung setzt zwischen den Diensten
je zwei eigene Takte an, auch bei den kürzeren NOP. Bis zum Lesen
braucht RX 33, bis zur Rückkehr 82. In Zeile eins ist spätestens
nach drei RX Schluss, vor dem vierten Byte und vor B und Überlauf.
In Zeile zwei endet schon RX2 vor dem frühesten dritten Byte.
Ein weiterer neuer Timer1 kann vor diesen drei Stellen nicht eintreten.

## Nachprüfung

Ab `research/task0032-ports` erhält `joint/wait_clear.py` die
[Referenzquelle und vier Archive](../solo_auto.md#wiederholen)
in der Reihenfolge 2995, 1431, 3000, 1436. Die Ausführung verwendet
die vier Graphen der [Prüfung für belegte Einträge](wait_live.md)
und kontrolliert auch deren vollständige Prüfsumme. SHA-256 der
eigenen sortierten JSON-Zeile einschließlich LF ist
`b23048f41cd7ae498a05f8cb645ee30a4b1f0e816f5e89767db99e7774557d2c`.
Die [Tests](wait_clear_test.py) prüfen alle Positionen von A und
Timer1 bis zur Lücke einschließlich negativer Grenzfälle.
Die Eintrittsbedingungen müssen an einer konkreten Druckstelle
gesondert nachgewiesen werden.

`conditional=True`, `firstGapOnly=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
