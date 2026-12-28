# Solo X44 · Zweiter Blick auf die Z-Korrektur im selben Timer1

**Bei TX bis 84 bleiben breit [von 548 Paaren](solo_tx_fg_start.md) noch 537 offen.** Die Verbesserung betrifft die letzten beiden Rückkehrstellen im Z-Warteweg. Für 0xec26 sinkt die Obergrenze bis einschließlich RETI von 630 auf 625 Takte. Für 0xec24 kommt ein NOP mit einer weiteren Auswahl hinzu, also 626 statt 631 Takte. Die übrigen Timer1-Grenzen bleiben erhalten.

## Was seit dem Schrittversuch geschehen sein kann

Der [Prüfer](solo_tx_cmp_wait.py) verfolgt im verknüpften X44-Bild aus #2995 den Aufruf bei 0xec16 bis zur CLI bei 0xec26 und von dort zur Fristberechnung bei 0x31060. Den Zweig über 0xebf0 decken die [bisherigen 522 Takte](solo_tx_timer_state.md) ab. Auf dem Warteweg ist der Sollwert 3.000.

Vom ersten Aufruf bis zur CLI hat der Graph 513 Zustände. Die anschließende Strecke zur Fristberechnung hat 311. Beide Teilgraphen sind azyklisch, eine Kante kostet höchstens fünf eigene Takte. Die zweite Strecke bleibt gesperrt. Auf der ersten rechnet der Prüfer sogar an allen sechs Stellen von 0xec1c bis 0xec26 je einen vollständigen fremden Dienst ein, einschließlich des ersten NOP nach SEI. Die sechs anderen Vektoren öffnen sich selbst nicht und brauchen mit Eintritt höchstens je 1.567 Takte. OCIE1A ist seit 0xe786 gesperrt. Damit liegen zwischen den Zählerproben höchstens `5 × (513 + 311) + 6 × 1.567 = 13.522` Takte. Der Zähler kann in dieser Zeit um höchstens diesen Betrag steigen.

Auf der langen Fristberechnung haben beide Richtungsprüfungen denselben von null verschiedenen Rückstand aus Soll- und Istwert bei 0x046a und 0x046e. Die negative Richtung mit gesetztem Referenzbyte bei 0x0487 verwendet die Softwaregrenze. Nur für diese Kombination braucht die Rechnung die folgende Unterscheidung.

- **Schritt ausgeführt.** Nach der Flanke bei 0x311e8 schreiben 0x31248 bis 0x31254 die negierte 16-Bit-Phase in die Zeitbasis. Selbst die größte folgende Zählerprobe kann das Alter dann nur bis 65.535 erhöhen.
- **Kein Schritt.** Terminal- und Scanbyte müssen schon bei 0x310b0 und 0x310b8 frei gewesen sein. Ist der Z-Motor erst durch 0x30d6a bereit geworden, liest 0x30d6e das Bit sofort zurück. Mit der Anforderung 4 kehrt der Aufruf erfolgreich zurück und führt ebenfalls zu 0x310c8. Rückstand, Referenz, Position und Softwaregrenze haben sich ohne Schritt nicht verändert. Dieselbe Grenzprüfung bei 0x311ac kann daher keinen zuvor abgelehnten Schritt erklären. Ein bei 0x31130 gesetztes OCF1A wäre beim späteren Test 0x31010 noch gesetzt. Damit bleibt nur der Rückweg über 0x3119c.

Die Prüfung bei 0x3119a vergleicht das auf 0 bis 0xffffff begrenzte Alter mit einem auf 32 Bit erweiterten 16-Bit-Wert. Bei Ablehnung lag das Alter unter dieser Schranke. Die Zeitbasis bleibt ohne Schritt unverändert. Selbst mit 65.535 als Ausgangswert ergeben sich höchstens 79.057 Takte. Für die beobachteten Bytes prüft der Lauf auch die direkten Schreibzugriffe der sechs anderen Vektoren. Die bisherigen Voraussetzungen für gültige Objekte, indirekte Zugriffe, Stack und Register bleiben bestehen.

Damit scheiden auf dem negativen Weg mit Softwaregrenze die Sättigung bei 0x31052 und der Vergleichsausgang ab 102.034 bei 0x28410 aus. Der Neustart bei Richtungswechsel über 0x28406 bleibt möglich. Für elektrische Endschalter wird keine zeitliche Stabilität vorausgesetzt.

| Fall ab 0xec26 | Eigene Takte bis einschließlich RETI |
|---|---:|
| Anderer Weg über 0xebf0 | 522 |
| Warteweg ohne bereiten Z-Motor | 409 |
| Bereit, positive Richtung | 624 |
| Bereit, negative Richtung mit elektrischem Endschalter | 592 |
| Bereit, negative Richtung mit Softwaregrenze | 625 |

Die Rechnung belässt die [möglichen Rückgaben der Fristberechnung](solo_tx_timer_compare.md) einschließlich Zählerstand plus eins, die beiden Flagtests und sämtliche bisher zulässigen Folgeeintritte. Sie benötigt keinen zusätzlichen Mindestabstand zum nächsten Timer1.

## Restmasken je Klasse

| Vordergrund | TX bis | Ohne zusätzliche COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 537 | 47 | 34 |
| Breit | 74 | 499 | 44 | 29 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 412 | 19 | 11 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 380 | 16 | 10 |

Für die beiden Adressen werden nur die Phasen behalten, die beim selben Paar vorher und jetzt offen sind. In der ersten Zeile ohne zusätzliche COMPA-Grenze betrifft das 184 bisher offene Paare, von denen 173 verbleiben. Insgesamt sind 3.858.025 Kombinationen aus Paar und Phase offen. 74 der 537 Paare betreffen die Kraftmessung. In den 6.200 Phasen mit spätem COMPB und spätem Überlauf sind 370 Paare offen, davon 58 in der Kraftmessung. Die Klasse mit möglicher erneuter E-Freigabe bleibt getrennt. `releaseProof=False`.

Den Prüfer mit aktiven Assertions und denselben drei Eingaben wie den Vorgänger ausführen.

```sh
python3 -B solo_tx_cmp_wait.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
