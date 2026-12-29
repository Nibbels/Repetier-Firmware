# X44 · Timer3-Synchronisierung bei der ersten Aktivierung von N17

**Bei fortgesetzter Fahrt sind alle 46 Adresspaare bis zur ersten
Empfangslücke abgedeckt, wenn ein früher COMPA höchstens 156 Takte
braucht.** Das gilt auch bei einem TX von 84 Takten. Im breiten Modell
reichen für alle 45 Paare die Kombination aus TX bis 74 und COMPA
bis 145. Bei COMPA bis 231 bleiben in jeder Variante vier Paare offen.
Entscheidend ist dann die Zeit bis zur ersten UART-Lesung.

## Beide Heizfreigaben mit aktivem Sender

Der [Prüfer](wait_slowgrant.py) erweitert die
[erste Aktivierung von N17](wait_fresh.md) um die Synchronisierung der
Timer3-Proben. Er zählt auch `0xe434` bei der zweiten Heizfreigabe.
So umfasst die Rechnung beide Sensorzugriffe und beide Freigaben,
selbst wenn UDRIE0 dort noch gesetzt wäre. Der getrennte
[Nachweis zum Abschalten von TX](wait_dispatch.md) wird dafür nicht
benötigt.

Für die regulären Zeilen des [Fortschrittsberichts](progress.md)
ohne zusätzliche COMPA-Frist kommen bei TX bis 84 fünf Paare zu den
bisherigen 41 hinzu. Jedes Adresspaar zählt einmal, auch wenn der
Vordergrund dieselbe Stelle mehrfach besucht.

| Timer1 im geprüften Ablauf | TX bis 84 | TX bis 74 |
|---|---:|---:|
| Kombination tritt bei dieser Aktivierung nicht auf | 23 | 23 |
| RX1 endet noch im laufenden Timer1 | 14 | 13 |
| Prüfung bis zur Rückkehr in den Vordergrund | 9 | 9 |
| Gesamt | 46 | 45 |

Bei `0xe7a8`, `0xec24`, `0xec26` und `0xe8f4` gibt es innerhalb
von 167 eigenen Takten zwei weitere Öffnungen. Selbst wenn COMPA
die erste belegt, endet RX1 spätestens nach 84 + 167 + 231 + 82 =
564 Takten. Bei `0xe8f6` und `0xe802` gelten die längsten gemessenen
Restwege von 485 bzw. 483 Takten bis einschließlich RETI. Eine
noch vor der Rückkehr mögliche Auswahl wird für RX nicht benötigt.

## Wie lange der nächste Timer1 fernbleibt

Ab dem Einreihen gelten der eine direkte X30-Platz, die unveränderten
Bewegungswege, die Z-Abstände bis 320 und die
[Dienstbudgets der ersten Aktivierung](wait_fresh.md). Der Sendering
ist anfangs leer und UDRIE0 aus. Nur die 18 Einzelbytes der
Statusmeldung folgen. Die Aktivierung hat höchstens 3.400 eigene
Takte, ohne vorherigen Rest oder Aufwärmplatz.

Der Vordergrund darf bis zur zweiten Heiz-CLI höchstens **15.270 + 512
eigene Takte** benötigen. Der Zuschlag deckt selbst zwei Sensoren
und eine frühere Heizfreigabe ab. Gegenüber den kurzen Vergleichswegen
genügen 2 × (311 − 163) + (537 − 368) = 465 zusätzliche Takte,
wenn der übrige Ablauf erhalten bleibt. Die zweite Freigabe selbst
wird anschließend in den Öffnungen berücksichtigt. Andere Abzweigungen
müssen die Zeitgrenze und die verwendeten Öffnungen ebenfalls einhalten.

Der Fixpunkt für die Laufzeit steigt damit auf 42.469. Mit höchstens
3.000 Takten vor der ersten Timer1-Auswahl, vier Takten Unsicherheit
und 1.532 Takten für den Empfang genügt TOP 47.005. Bei Z-Zeitbasis
3.001 nach der Gutschrift und Stufe 15 bleibt die früheste
Korrekturfrist bei 51.017 − 3.001 = 48.016 oder entfällt.
Der wirksame TOP von 47.338 lässt 333 Takte Reserve. Die
[CTC-Bedingungen](wait_resume.md) müssen weiter gelten. Bei 845
zusätzlichen Vordergrundtakten wäre die Reserve aufgebraucht.

## Welcher E-Dienst angesetzt wird

In jedem der vier Bilder wird COMPA bei E-Saldo und Vorhalt null
mit eingeschalteter E-Uhr, den Intervallen 36 bis 40 und allen drei
DIR-Zuständen ausgeführt. Eintritt und Vektorsprung kosten acht
Takte. Kein Fall gibt einen E-Puls aus.

* **145 Takte** benötigen alle 15 Fälle ohne Restwartezeit. Der
  Dienst maskiert den E-Vergleich.
* **156 Takte** benötigen die 45 Fälle mit Restwartezeit vom jeweiligen
  Intervall bis einschließlich 40. Der Dienst verbraucht den Rest
  und programmiert den nächsten Vergleich. Selbst 36 × 64 Takte
  reichen über den geprüften Auswahlzeitraum hinaus.
* **162 Takte** sind die [allgemeinere Grenze bei E-Saldo null](zmove.md).
  **231 Takte** erlauben die [regulären COMPA-Wege](timer.md)
  einschließlich eines E-Pulses.

Die kurzen Preise verlangen den entsprechenden E-Zustand bei Auswahl.
Die Aktivierung selbst erzeugt [keine erste E-Buchung](wait_activation.md).
Frühere E-Schulden werden dadurch nicht beseitigt. Ein zweites A
vor der letzten benötigten RX-Auswahl ist jeweils ausgeschlossen.
Dafür muss die E-Uhr bis dahin autonom laufen, ohne weitere
Freigabe oder Verkürzung des Abstands.

## Grenzen bis zur ersten Empfangslücke

Ab TX gelten die 10.196 gemeinsamen Timer0-Phasen, ein freier
Empfänger ohne Altbestand, ein erstes Byteende während TX und
mindestens 640 Takte zwischen Byteenden. UART und RX bleiben
freigegeben, der Empfangsring hat Platz. Der erste COMPB oder
Überlauf ist frühestens bei 1.532 möglich. Die
[Sensorprüfung](grant_sensor.md) erlaubt bis zu 311 Takte ab
`0x1f414`. Für die Heizfreigabe gilt die
[breite Grenze](../solo_auto_ticket.md) von 537 Takten.
Bei fortgesetzter Fahrt gelten an `0xe436` und `0xe438` die
[geprüften 516 Takte](grant_clock.md) ab CLI mit regulärem
ADC-Vorlauf, gültigem Hotend-Vergleich und höchstens einer
reservierten Probe.

| Vordergrund | Erste vier Öffnungen in eigenen Takten, breit | Bei fortgesetzter Fahrt |
|---|---|---|
| `0x1f412` | 1, 312, 313, 314 | gleich |
| `0x1f414` | 311, 312, 313, 314 | gleich |
| `0xe432` | 2, 3, 540, 542 | gleich |
| `0xe434` | 1, 2, 539, 541 | gleich |
| `0xe436` | 1, 538, 540, 542 | 1, 517, 519, 521 |
| `0xe438` | 537, 539, 541, 543 | 516, 518, 520, 522 |

Bei fortbestehendem Rückstand kann A die erste Öffnung belegen.
RX1 wird daher spätestens an der zweiten ausgewählt, RX3 an der
vierten. Jedes Lesen erfolgt nach weiteren 33 Takten, RETI nach
höchstens 82. In der Tabelle bedeutet jede Zelle **späteste erste
Lesung in Takten / Zahl offener Paare**.

| Modell | TX bis | A bis 145 | A bis 156 | A bis 162 | A bis 231 |
|---|---:|---:|---:|---:|---:|
| Breit | 74 | 1.276 / 0 | 1.287 / 4 | 1.293 / 4 | 1.362 / 4 |
| Breit | 84 | 1.286 / 4 | 1.297 / 4 | 1.303 / 4 | 1.372 / 4 |
| Fortgesetzt | 74 | 1.255 / 0 | 1.266 / 0 | 1.272 / 0 | 1.341 / 4 |
| Fortgesetzt | 84 | 1.265 / 0 | 1.276 / 0 | 1.282 / 3 | 1.351 / 4 |

Bei fortgesetzter Fahrt mit TX bis 84 und A bis 156 ergeben
84 + 485 + 156 + 518 + 33 = **1.276 Takte**. Die erste Lesung
muss strikt vor 1.280 erfolgen. Bei rechtzeitiger Entnahme der
vorigen Bytes liegt die dritte RX-Auswahl selbst im ungünstigsten
Fall bei höchstens 1.507.
COMPB, Überlauf und ein neuer Timer1 können ab 1.532 einen bereits
laufenden RX nicht mehr unterbrechen. RX3 endet spätestens bei 1.589,
vor dem vierten Byte bei 1.920. Eine frühere Lücke beendet die Prüfung.

Bei A bis 231 bleiben genau die Kombinationen aus
`0xe8f6` oder `0xe802` mit `0xe436` oder `0xe438` offen. Bei
fortgesetzter Fahrt mit TX bis 84 und A bis 162 entfällt davon
`0xe802 × 0xe436`. Diese Restmengen zeigen Grenzen der
Zeitabschätzung. Sie belegen keinen Byteverlust.

## Wiederholen

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions erhält `joint/wait_slowgrant.py` der Reihe nach den
Quellstand, die vollständigen JSON-Zeilen von [accept](accept.py),
[wait_dispatch](wait_dispatch.md) und [wait_fresh](wait_fresh.md)
als Dateien sowie die Archive #2995, #1431, #3000 und #1436.
Der Lauf stimmt in allen vier Programmen an 615 abgerufenen
Befehlsadressen und in den Ergebnissen überein. Die
[sechs Tests](wait_slowgrant_test.py) prüfen auch die Reihenfolge
von A und RX, die zusätzlichen Paare bei `0xe434` und Gleichstände.
SHA-256 der sortierten JSON-Zeile mit LF
`7d8beb3b0b3d8b05b1ec4efb43ed7a5414c9033a5309a1f63a6c799b6559bb20`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`unconditionalPairReduction=0`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
