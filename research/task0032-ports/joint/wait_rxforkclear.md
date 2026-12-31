# X44 · Fünf Pakete vor dem nächsten Timer1 bei 275 ms

**Die 110 Bytes von N248 bis N250 sowie N256 und N257 lassen
sich unter den gebundenen Eingangsbedingungen vollständig vor
dem nächsten Timer1 lesen.** Die kleinste Reserve beträgt 244
Takte bis zur Auswahl und noch 162 Takte nach RETI des letzten
RX. Alle Zeiten gelten ab C = 120.474.342 für Arduino #2995.

| Paket | Letztes Byteende | Späteste RX-Auswahl | Nächster Timer1 | Reserve nach RX-RETI | Größtes gemessenes Bytealter |
|---|---:|---:|---:|---:|---:|
| N248 | 27.992.037 | 27.992.637 | 27.992.881 | 162 | 356 |
| N249 | 28.038.664 | 28.038.924 | 28.041.086 | 2.080 | 322 |
| N250 | 28.088.758 | 28.089.018 | 28.090.186 | 1.086 | 223 |
| N256 | 28.437.008 | 28.437.268 | 28.438.481 | 1.131 | 117 |
| N257 | 28.485.748 | 28.486.008 | 28.487.581 | 1.491 | 289 |

## Warum der Nachlauf kürzer sein darf

Die 1.919 Takte der zweiten und dritten Lesung zählen ab dem
ersten Byteende eines zusammenhängenden Warteabschnitts. Bei
22 Bytes sind nur 22 erste, 21 zweite und 20 dritte Lesungen
zu untersuchen. Für Rang zwei liegt der späteste Anfang 640
Takte vor dem letzten Byteende, für Rang drei 1.280 Takte davor.
Selbst mit dem vollen zulässigen Budget liegt die letzte Auswahl
damit höchstens 1.246 Takte nach dem letzten Byteende. Für N248
reicht diese Überlegung allein noch nicht.

Der [Prüfer](wait_rxforkclear.py) übernimmt den [offenen
Vordergrund](wait_rxforkfgspan.md) mit leerer Empfangsfolge und
abgeschaltetem COMPA. Bis zum nächsten Timer1 fehlen eine neue
E-Buchung und eine Freigabe von A. Die erste Öffnung kostet mit
freiem Anschnitt höchstens 176 Takte. Für B und Überlauf ergeben
sich am [Timer0-Raster](wait_rxforkgrid.md) höchstens 599 und
680 Takte bis RETI. Bei N249 kostet das frühere B33728 bereits
495 Takte. Deshalb sind dort 755 und 836 anzusetzen. B33728
liegt 7.854 Takte vor dem ersten Byteende und ist rechtzeitig
erledigt.

## Bedingte Grenze

Jeder Warteabschnitt enthält höchstens einen B-Dienst und einen
Überlauf. Aus der Lage der zulässigen Termine folgen zusammen
höchstens 350 Takte. Mit bis zu 84 Takten für einen bereits
laufenden UART-Dienst, 33 bis zur UDR0-Lesung und 82 pro früherem
RX ergeben sich ab Wartebeginn **646, 730 und 814 Takte** bis
zur ersten, zweiten und dritten Lesung. Der Prüfer berechnet
für jeden Anfang und Rang die absolute Auswahlzeit. Alle 315
Kombinationen liegen einschließlich 82 Takten bis zum Ende von
RX strikt vor dem nächsten Timer1-Flag. Ein erster Eingriff von
Timer1 in eine dieser Folgen wäre damit zu spät. Bei N248 kommt
das Flag schon 844 Takte hinter dem letzten Byteende, die Auswahl
ist aber spätestens nach 600 Takten erledigt.

Es gelten das fortgesetzte Betriebsprofil, die [Z-Zuordnung](wait_rxforkz.md),
die unveränderten Eingänge und die [TX-Schranke](wait_rxbraketx.md).
Die einzelnen RX-Lesungen der Aufzeichnung dienen erst anschließend
zum Vergleich. Der Nachweis endet mit dem Empfang. Er sagt nichts
über eine folgende Richtungsänderung oder die Hardwarefreigabe aus.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkclear_test
python3 -B -m joint.wait_rxforkclear "$W/observe4" "$FORKFGSPAN" "$FORKGRID" "$FORKZ" "$BRAKETX"
```

SHA-256 von `WAIT_RXFORKCLEAR` einschließlich LF
`21cb2257d1354935ebfccead10944750b525b13e5c79e2a1b0932ccdbce1e4e5`.
