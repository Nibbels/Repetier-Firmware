# X44 · Timer1 bei N258 bis N273 nach 500 ms Pause

**Für die 16 letzten Empfangsfenster sind höchstens 48
Timer1-Aufrufe zu berücksichtigen.** Der [Prüfer](wait_rxforkidleflat.py)
bindet jeden [Eingang](wait_rxforkfgspan.md) an das aktive
Segment, dessen E-Zustand und den nächsten Timer1-Termin.
Die beiden Übergänge prüfen zusätzlich die zwei folgenden
Ringplätze. Wie in der [früheren Rechnung](wait_rxforkmovezero.md)
gelten die normalen Betriebsbedingungen auf Arduino #2995,
die ungestörte X-Fahrt, neutrale Korrektur der Geschwindigkeit,
geschützte aktive Einträge, kein Drain und keine zusätzlichen
E-Schreiber. Zeitangaben relativ zu C = 120.474.342.

| Pakete | Eingangsrate | Periode ab TCNT1 | Besonderheit |
|---|---:|---:|---|
| N258–260 | 2.947 | 5.430 | X8229 wechselt auf 5.361 |
| N261–262 | 3.503 | 4.568 | Neuberechnung trotz gleichbleibender Rate |
| N263–264 | 3.402 | 4.704 | Z-Korrektur −4 übernommen |
| N265–273 | 3.640 | 4.396 | Segmentwechsel bei X8351 |

## Reservierung und verbleibender Weg

Bei X8229 reicht der neue Eintrag mit 31 Schritten über
den Bremshorizont 27 hinaus. Die Energie steigt von
2.947² um 457.140 auf 9.141.949. Die beiden abgerundeten
Wurzeln ergeben 2.947 und 3.023. Bei N261 und N262 ist
die Höchstrate 3.503 bereits erreicht. Die reservierte
Energie von 3.402² liegt darunter. Die Bremsgrenze muss
bei jedem Schritt neu geprüft werden. Der kleinste
einbezogene Rest beträgt drei Schritte. 3.402² + 2 ×
457.140 ergibt 12.487.884 und liegt weiterhin über
3.503² = 12.271.009. Schon ein Schritt weiter wäre die
konstante Rate nicht mehr belegt.

Bei X8351 steht als gerundeter Austritt des neuen Segments
3.639 im Deskriptor. Für die Bewegung zählt das gespeicherte
Energiewort des Rasters von 3.640². Der tatsächliche Eintritt
bleibt 3.640, der neue Eintrag hat 30 Schritte und einen
Horizont von 29. Der Maschinenlauf prüft diese Reservierung
ebenso wie die Phase und den folgenden Grundschritt X8352.

## E-Freigaben und Zeitschranken

Für X8207, X8240, X8283, X8301, X8352 und X8367 ist je
ein positiver Grundschritt möglich. Der Vorhalt bleibt
innerhalb jedes Fensters konstant. Die erste Auswahl des Pulsdienstes
liegt vor dem Vorhaltsvergleich. Dafür bleiben mindestens
14 Takte Reserve. Ab Auswahl des Pulsdienstes bleiben
mindestens 2.553 Takte bis zum folgenden A-Flag. Die Eingänge sind frei
von früheren A-Diensten. Die Aufnahme in die Liste erfordert
keine Überlappung mit einem Byteende. Beispielsweise liegt
die früheste Probe für X8301 bei +32.472.380 bereits
457 Takte hinter dem Nachlauf von N265.

| Timer1-Pfad | Eigene Takte bis RETI höchstens |
|---|---:|
| Wiederverwendung ohne Buchung | 1.382 |
| Wiederverwendung mit Buchung | 1.498 oder 1.516 |
| Neue Berechnung mit begrenzter Reserve | 2.408 |
| Neue Berechnung mit Buchung | 2.524 oder 2.542 |
| Übergang zum nächsten Eintrag | 4.295 |

Für beide OCR0A-Varianten und beide Timer1-Abschlüsse
gelten die [Kontingente und Voraussetzungen](wait_rxforkmovetime.md)
mit bis zu 872 Takten Anlauf. Je nach Fenster erhält der
Timer1-Dienst bis zu 13.804 Takte einschließlich möglicher
Unterbrechungen. Die frühesten nächsten Flags folgen aus
dem Beginn der TCNT1-Probe plus der Periode abzüglich vier
Takten. Am knappsten bleibt N267 mit **183 Takten** bis
zum ersten nicht mehr einbezogenen Flag.

## Kontrollen

* 576 Ausführungen im verknüpften Maschinenprogramm prüfen
  48 Schritte mit drei Eintrittsvarianten und vier möglichen
  Abständen zum alten OCR0A. Beim positiven Grundschritt
  wird die erste A-Bedienung vor dem Vorhaltsvergleich
  eingefügt und der Abschaltdienst variiert.
* Die [verzögerte Z-Übernahme](wait_rxforkz.md) erfordert
  bei N260 bis N262 einen gesonderten Nachweis. Die
  Speicherbilder von X8228 bis X8266 belegen den Auftrag
  bei B34750 und seine Übernahme bei X8266. Zum Nachlauf
  von N262 bleiben 44.809 Takte.
* 45 Rückkehrzustände bestätigen die berechneten Zeiten.
  X8301 und X8315 beginnen in der Spur erst nach dem
  jeweiligen Nachlauf. Bei X8411 reichen die noch
  verfügbaren 1.096 Takte auch für die kürzeste Rückkehr
  von 1.181 Takten nicht aus.

Die Rechnung liefert Bewegungswege und Öffnungen für den
gemeinsamen Zeitnachweis. Die RX-Fristen und die tatsächliche
A-Auswahl müssen mit dem Timer0-Kalender und den jeweiligen
Vordergrundwegen zusammengeführt werden.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidleflat_test
python3 -B -m joint.wait_rxforkidleflat source 2995.zip Csrc snapfg30c fg30-forkfgspan.out z30.out
```

SHA-256 von `WAIT_RXFORKIDLEFLAT` einschließlich LF
`f39fab245740843f38f54d9ea5ff0cfd013e0b5ef43df389e57b4539e8b22c12`.
