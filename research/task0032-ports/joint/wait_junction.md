# X44 · Die drei kurzen Einstiege nach dem stehenden X-Ende

**Unter den nachstehenden Bedingungen scheiden alle drei Einstiege
aus.** Das gilt beim direkten Übergang und auch für eine beliebige
Zahl der geprüften regulären Z-Warteaufrufe. Darunter sind echte
negative Z-Flanken, das Einschalten und Aufwachen des Motors sowie
ein durch eine frühere Z-Frist geteilter Aufruf. Der engste
Zeitvergleich mit der Richtungswahl behält **37 Takte** Reserve.

Gegenstand ist das Paar `0xec26 × 0xe438` mit der [vorbereiteten
E-Pulsfolge](wait_span.md). Die drei Einstiege sind Klassen von
Vorgeschichten desselben Paars. Die [Empfangsgegenprobe](wait_prior.md)
bleibt reproduzierbar.

## Voraussetzungen

* Wie beim [direkten X-Abschluss](wait_close.md) steht die alte E-Uhr
  bereits vor der letzten X-Flanke. Der Vorhalt wird beim regulären
  Abschluss freigegeben. Keine neue E-Buchung, kein Besitzerwechsel,
  keine Unterbrechung der autonomen Rückfolge bei I = 36. Es gelten
  die [Salden, Zeitfenster und Dienstbedingungen](wait_settle.md)
  und ab dem jeweiligen Einstieg weiterhin die Bedingungen der
  [kurzen Wartefolge](wait_span.md).
* Zwischen X-Abschluss und Einstieg folgen ausschließlich die
  [sechs regulären Z-Wartewege](wait_pulse.md), gegebenenfalls
  mit einer [Korrektur zwischen den Sollterminen](wait_debt.md).
  Belegte Queue ohne aktives Segment, bewegliche negative Korrektur,
  Ziel ungleich null, Rückstand vor jedem Aufruf mindestens 322.
  Es gelten die dort angegebenen Zustände, Register, Verzweigungen
  und Zeitgrenzen. Nichtnegative Zeitbasis nach der Gutschrift,
  keine mehrdeutigen Vergleiche oder verworfenen Restzeiten.
  Nach einer Aufteilung bleibt die Korrektur bis zum reinen
  Zwischenaufruf unverändert ausführbar. Keine Sonderaufträge.
* Im früheren Fenster kosten E (A), PWM (B), Überlauf, RX und TX
  höchstens 231, 423, 111, 82 und 84 Takte. Das warme Raster, die
  Reglerwege und die [Übertragungsbedingungen](wait_counts.md)
  für die Dienstpreise gelten durchgehend. Die beiden B bei
  −5.376 und −1.280 sind vor dem Heizaufruf bei null bedient.
  Der erste Rückpuls nach der Richtung und der Zielpuls kosten
  jeweils 231 Takte. Vergleich 16 ist vor null vollständig als
  regulärer pulsfreier Warteaufruf mit bereitem Motor ausgeführt.
  Für den Ausschluss einer Aufteilung unmittelbar davor wird der
  benötigte Z-Puls vor der TX-Auswahl bis +797 vorausgesetzt.

## Notwendige Reihenfolge

D bezeichnet die Richtungswahl, P den ersten Rückpuls danach.
Von der X-Freigabe bis zum betrachteten Einstieg m bleiben die
vier [Dienstfolgen](wait_settle.md) der folgenden Tabelle.

| Einstieg m | Noch offen | Dienste | Ohne Warteaufruf | Mit Warteaufrufen |
|---|---:|---|---:|---:|
| 15 bei −5.962 | 3 | D | 37 | 85 |
| 16 bei −2.961 | 2 | D | 478 | 92 |
| 16 bei −2.961 | 3 | D | 478 | 92 |
| 16 bei −2.961 | 2 | D und P | 3.038 | 37 bei einem, 95 ab zwei |

Die Zahlen sind Abstände zwischen notwendigen und möglichen Zeiten
in CPU-Takten. Für die Aufteilung unmittelbar vor 16 gilt separat
eine Reserve von 387 Takten an der Z-Probe.

Jeder reguläre Warteaufruf verlangt 3.000. Eine Anhebung verlängert
den Abstand. Ein früherer Termin erhält den Rest. Damit liegen
zwischen zwei **regulären** Treffern mindestens 3.001 Takte. Die
Korrektur zwischen den Sollterminen zählt hier nicht als regulärer
Treffer. Der erste reguläre Treffer nach X sei f, der zweite t.

Falls D bei Ende des letzten X-Timer1 noch aussteht, wartet das
frische Flag bereits. Kein niedrigerer Dienst kann vor D beginnen.
Selbst wenn Timer1 bei f gewinnt, liegt D spätestens bei
f + 381 + 168. Bei mindestens einem vorgelagerten Aufruf steht
f spätestens bei m − 3.001. Somit liegt D spätestens bei −8.414
oder −5.413. Benötigt wären frühestens −8.329 oder −5.321.
Es bleibt allein der Fall D und P vor Vergleich 16.

## Genau ein regulärer Warteaufruf vor 16

Eine Aufteilung dieses Aufrufs würde die [Z-Uhr beim
Zwischenaufruf](wait_debt.md) zurücksetzen. Bei 17 blieben vor
der Z-Probe höchstens 4.854 Takte Gutschrift. Für die benötigte
Flanke reicht das selbst auf der schnellsten Stufe nicht.
Auch beim Aufwachen ohne Puls liegt die Untergrenze der letzten
Probe über der dort verwendeten 926. Bei der Fristentscheidung
ist der Motor dann bereit.

Ohne Aufteilung bestimmt die letzte Probe in f, ob bis 16 mehr
als 3.001 Takte vergehen können. Zunächst sind ein Anschnitt und
elf Plätze zu bezahlen. Bis 16 sind nur D und P zulässig.
Mit je zwei B und Überläufen ergibt sich eine Verzögerung von
381 + 2 × (231 + 423 + 111) + 6 × 84 = **2.415**. Die letzte
Öffnung liegt bis 840 + 2.415 = 3.255. Ein drittes B bräuchte
selbst bei laufendem Vorgänger und bereits folgendem Flag
mindestens 4.096 − 423 Takte. Für den Überlauf gilt entsprechend
16.384 − 111. Der vorläufige TOP ist rechtzeitig wirksam.

1. Die letzte Probe liegt spätestens bei 1.339 + 2.415 + 4.
   Einschließlich Anhebung und Gleichheit gilt
   **−6.848 ≤ f ≤ −5.962**. D ist seit spätestens −6.865 vorbei.
   P darf erst ab −5.113 beginnen.
2. Das B bei −9.472 und der Überlauf bei −13.632 sind bereits
   älter als die [Grenzen aus den letzten X-Öffnungen](wait_earlier.md).
   Bis zum Vergleich 16 bleibt nur ein B. Die lange Vordergrundlücke
   endet spätestens bei −6.220 − 1.038. Damit reichen 163
   Vordergrundtakte und eine Verzögerung von
   163 + 231 + 423 + 10 × 84 = **1.657**.
3. Bei fünf der sechs Wege bleibt die letzte Probe damit unter 2.872.
   Nur beim Aufwachen mit Puls reicht die Abschätzung zunächst bis
   3.000. Dann liegt f frühestens bei −6.090. Nach Auswahl dieses
   Aufrufs bleiben bis null höchstens
   6.090 − 1.403 − 1.038 − 2 × 231 = **3.187** eigene
   Vordergrundtakte. Mit beiden B zu mindestens 232 bleiben 2.723.
   Die [neun Reglerwege](wait_bridge.md) begrenzen die Lücke auf
   31 bzw. 15. Die letzte Probe liegt damit einschließlich vier
   Takten Reserve spätestens bei **2.868 bzw. 2.852**.
4. Also ist TOP genau 3.000 und f = −5.962. Von D spätestens
   bei −7.048 bis f wären 1.086 Takte nötig. Die [Rückkehrrechnung
   für X](wait_close.md) erlaubt höchstens 1.049.

## Mindestens zwei reguläre Warteaufrufe vor 16

Es gilt f ≤ t − 3.001 und t ≤ −5.962. D ist spätestens
t − 2.452 gewählt. Das Flag für P folgt nach höchstens
136 + 1 + 42 × 64 = 2.825 Takten, also bis **t + 373**.
Die letzte Öffnung liegt selbst beim kürzesten Weg ab t + 430.
D ist längst beendet, ein angeschnittener niedrigerer Dienst
darf bis zu 423 Takte kosten.

* Ist das Flag bis zur ersten Öffnung fällig, gewinnt P spätestens
  bei max(t + 423 + 163, −6.220) + 168 = **−5.208** oder früher.
* Lag D schon vor f oder kam vor der Auswahl bei f nur eine kurze
  Lücke vor, ist das Flag spätestens bei t + 155 fällig. Die frühe
  zweite Gruppe in t enthält noch eine Stelle nach +155. Von der
  ersten Stelle bis dorthin sind es höchstens 90 eigene Takte.
  Einschließlich eines Gleichstandstakts genügt daher
  t + 155 + 423 + 90 + 1 ≤ **−5.293**.
* Endet die lange Lücke mit der Auswahl von f, müssen danach
  mindestens f, t, 16 und der Zielpuls vor null liegen. Das Ende
  der Lücke ist spätestens bei −6.220 − 2 × 888 − 1.038 − 231
  = −9.265. Das Flag ist bis −9.265 + 168 + 2.825 = −6.272
  fällig. Mit der längsten inneren Lücke ergibt sich
  −6.272 + 423 + 600 + 1 = **−5.248**.

P müsste frühestens bei −5.113 liegen. Selbst die späteste Grenze
liegt 95 Takte davor. Die Rechnung ist monoton in den beiden
Trefferzeiten und braucht keine Obergrenze für die Zahl der Aufrufe.

## Kontrolle

Der [Prüfer](wait_junction.py) verbindet die Einzelergebnisse und
die [Tests](wait_junction_test.py) prüfen alle Positionen über eine
volle Timer0-Periode sowie beide Seiten der Verlängerungsgrenze.
Mit aktiven Assertions ab research/task0032-ports ausführen.

```sh
python3 -B -m unittest joint.wait_junction_test
python3 -B joint/wait_junction.py
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`5c2a75536bd2a71532f41909f1a612da8436d339262a87918e2cbe013af1208e`.
Die Rechnung ersetzt keinen vollständigen Drucklauf. Ein anderer
E-Auftrag, eine andere Zeichenfolge oder Pulsphase, die leere Queue
und andere Bewegungsbesitzer bleiben getrennte Fragen.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
