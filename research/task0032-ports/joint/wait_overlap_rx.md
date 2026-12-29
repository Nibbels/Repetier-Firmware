# X44 · Die beiden RX im produktiven Timer1

**Bei lückenloser Eingabe passt keiner der 16 produktiven
[Ausgänge](wait_age.md) zur anschließenden Z-Wartefolge mit den
dort gemessenen Z-Stempeln.** Im knappsten Fall fehlen 48 Takte.
Der Ausschluss verwendet weder die Lage von CR der Antwort auf N16
noch eine Obergrenze für die Zahl früherer Timer1-Aufrufe.

## Was schon vor der letzten Zählerprobe erledigt sein muss

Null ist der Eintritt in die Heizfunktion. Angenommen sind zwei
direkt aufeinanderfolgende G1 mit je 22 Bytes und je 640 Takten pro
Byte. Für [s von −489 bis −486 und x von 1 bis 32](wait_shifts.md)
und jede der 22 Positionen j liegt das letzte Byte von N20 bei
s + x − j × 640. Über alle 2.816 Zuordnungen beginnt die Folge
der Abschlüsse spätestens bei −13.894 und dauert mindestens bis
−488. Es reicht auch jede andere Eingabe mit zwei Abschlüssen
strikt nach der produktiven Timer1-Auswahl und bis 1.280 Takte danach.

Der [Prüfer](wait_overlap_rx.py) trennt im zweiten produktiven
Timer1 der [beiden Einzelschritte](wait_singleline.md) die 180 Takte
des Richtungsdienstes D ab. Bei jedem der 16 Wege bleiben 188
wählbare Stellen in der Eigenzeit. Die achtletzte liegt bei 1.380
bis 1.442. Alle acht liegen vor dem Lesen von TCNT1L bei `0xe8fa`.
Die Stelle direkt nach SEI oder Schreiben von SREG zählt nicht.
Die folgenden Bedingungen müssen auch unter Einschüben gelten.

* Der Timer1 hat die gemessene Befehlsfolge und seine Auswahlstellen.
  Keine Änderung der Buchungen, kein zweiter Timer1, kein Abbruch.
  Der kurze und der lange Start von COMPA stehen jeweils für die
  [beiden geprüften OCR-Wege](wait_singleline.md). Die neue
  Freigabe mit gehaltenem Gegenschritt und DIR negativ bleibt wirksam.
  Nach der Zählerprobe bei 581 wird der erste Vergleich spätestens
  drei Timer0-Ticks später sichtbar, also nach höchstens 192 weiteren
  Takten. Die [Startbedingungen](wait_singleline.py) für OCR und
  Flag müssen erhalten bleiben. D kostet 180.
* Erfolgreicher RX kostet 82. Durchgehend freigegebener Empfang, kein
  vorheriger Verlust, keine andere Entnahme aus UDR0. Die Stelle
  eines Byteabschlusses darf vor oder nach der Auswahl liegen. Die
  acht Stellen sind sämtlich strikt später. Die zweite Spalte mit TX
  setzt zusätzlich mindestens ein normales ausstehendes Ringbyte bei
  Vektorauswahl, freigegebenes UDRE, spätestens nach 640 Takten
  einen freien Platz und 74 Takte für den Schreibdienst voraus.
* Nur COMPA, COMPB, Überlauf, RX und TX dürfen vorziehen. Der
  billigste Dienst kostet selbst bei der [verkürzten
  Vektorrechnung](wait_ack.md) mindestens 61 Takte. Wenn an allen
  acht Stellen ein Dienst eintritt, kosten sie mindestens 488.
  Bleibt eine Stelle frei, sind D und beide RX bis dahin erledigt,
  bei der Zusatzannahme auch TX. Somit genügen als Untergrenzen
  **344 bzw. 418** Takte. Die Rechnung verlangt keine feste
  Reihenfolge und der Richtungsdienst wird nur einmal bezahlt.

## Beide Grenzen für denselben produktiven Treffer

T ist der produktive Treffer, b sein gespeichertes Alter nach
Gutschrift, K die Stufenfrist. Es gelten die [Bedingungen für den
pulsfreien Vergleich 16](wait_clamp.md) mit TOP 3.000, unveränderter
Stufe, lückenloser Gutschrift und ohne weitere Flanke. Insbesondere
gilt b + (−2.961 − T) ≤ K − 3.000. Das ergibt die **früheste**
Zeit für T. Die Auswahl kann später erfolgen, spätestens vor dem
ersten Wartevergleich, also bis −2.961. In diesem gesamten Bereich
liegen die verlangten zwei Abschlüsse nach Auswahl.

Andererseits liegt der nächste Treffer frühestens 161 Takte nach
der letzten Zählerprobe des produktiven Timer1. Die gemessene
Eigenzeit bis dahin plus den Mindestaufwand für die Einschübe
liefert die **späteste** Zeit für T. Jede verspätete Auswahl
verschärft diese Grenze. Die Rechnung benutzt die Registerzeit des
AVR-Modells und die [reguläre Anhebung](wait_cadence.md), ohne
Zählerüberlauf, übersprungene Vergleiche oder fremde OCR-Schreiber.

| Frühe Z-Flanken | Erstes Warten | T frühestens | Frei nach D, maximal | Mindestens fehlend mit RX | Mit RX und TX |
|---|---:|---:|---:|---:|---:|
| 5 | 15 | −7.934 | 102 | 62 | 136 |
| 1 | 15 | −7.933 | 101 | 63 | 137 |
| 4 | 16 | −4.903 | 116 | 48 | 122 |
| 3 und Rücksetzung | 15 | −7.926 | 97 | 67 | 141 |

Jede Zeile enthält beide Queue-Ausgänge und beide Startlängen.
Ein um 48 Takte späterer letzter Stempel bringt den engsten Fall
ohne TX auf Gleichheit. Für solche verschobenen Flanken, andere
Dienste, eine andere Drucklinie oder Paketpausen muss man neu
rechnen. Die [Gegenproben](wait_align.md) bleiben ausführbar.
Die gekoppelte Firmware wurde hier abschnittsweise geprüft.

## Wiederholen

Mit den [gebundenen Eingaben](../solo_auto.md#wiederholen) und
aktiven Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_overlap_rx_test
python3 -B joint/wait_overlap_rx.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

5.034 verglichene Befehlsadressen. SHA-256 der sortierten JSON-Zeile mit LF
`10bccca13be6d6c887d31fcd1bf14e96ab8231fd5807302d88a275d1a7ea6f7a`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
