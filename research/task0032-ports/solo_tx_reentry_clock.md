# Solo X44 · Welche Timer1-Kosten gemeinsam möglich sind

Der [Prüfer](solo_tx_reentry_clock.py) führt nach der
[E-Sperre im Vordergrund](solo_tx_fg_inhibit.md) die Z-Zeitbasis und den
Vergleichswert des alten Timer1 bis zum ersten neuen regulären Aufruf
weiter. Er verkürzt nur Zeiten, in denen dieser Aufruf schon enthalten
ist. Die Vordergrundauswahlen davor und Wege ganz ohne Folgeaufruf
behalten ihre bisherigen Obergrenzen.

| Fall | TX bis | Vorher offen | Jetzt offen | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 400 | 393 | 3.035.878 |
| Fortgesetzte Fahrt | 84 | 313 | 308 | 2.455.344 |
| Breit | 74 | 361 | 360 | 2.796.335 |
| Fortgesetzte Fahrt | 74 | 282 | 281 | 2.258.631 |

Die Zahlen verwenden die 10.196 gemeinsamen Phasen und keine zusätzliche
Frist für COMPA. In beiden Klassen betreffen bei TX bis 84 noch 54 Paare
die Kraftmessung, bei TX bis 74 noch 50.

## Eintritt des Folgetimers

Bis zur ersten Öffnung bei `0xe7a4` gibt es bei Restzeit null acht Wege
und bei positiver Restzeit 24. Vor dieser Öffnung laufen alle Varianten
im selben Aufrufzustand zusammen. Die Sättigung bei `0xe6d8` betrifft die
Addition des bisherigen OCR1A-Werts plus eins zur Z-Zeitbasis. Der Test
bei `0xe796` prüft auf einen weiteren Vergleich vor der ersten Öffnung.

| Ausgeschlossener Zweig | Restzeit null | Restzeit positiv |
|---|---:|---:|
| Keiner | 172 | 204 |
| Sättigung | 169 | 201 |
| Weiterer Vergleich | 170 | 202 |
| Beide | 167 | 199 |

Bei einem übernommenen TOP ab 32.768 bleibt der zweite Vergleich im
Empfangsfenster unmöglich. Die neue Auswahl quittiert das alte Flag.
Vom ersten Vergleich bis zum Test können selbst mit dem ganzen Fenster
und dem vollständigen Eintritt höchstens 2.560 + 204 Takte vergehen.
Der neue temporäre TOP beträgt 61.000. Die Aussage verwendet die
[bisherigen Vergleichsbedingungen](solo_tx_spacing.md). Insbesondere
wird für kurze TOP-Werte keine Untergrenze aus der Laufzeit des alten
Timer1 abgeleitet. Spätere Eintritte werden weiterhin voll berechnet.

## Drei getrennte Fallunterscheidungen

**Warten bei `0xec26` und `0xec24`.** Aus der
[Prüfung des Schrittversuchs](solo_tx_cmp_wait.md) kann nur die negative
Korrektur mit Softwaregrenze die vollen 625 Takte ab `0xec26` erreichen.
Ohne `0x31044` oder ohne `0x28412` genügen auch dort höchstens 624 Takte.
Auf dem langen Weg ist die Summe aus Zeitbasis und 16-Bit-Phase positiv
und kleiner als 102.034. Bei der nächsten Addition von höchstens 65.536
bleibt die Zeitbasis damit unter 0x1000000. Die Sättigung entfällt.
Gemeinsam ist mindestens ein Takt weniger anzusetzen. Bei `0xec24`
bleibt der zusätzliche NOP mit eigener Auswahl erhalten. Bei TX bis 84
entfällt das Paar `0xec26` mit `0x204dc`.

**Schrittwiederholung bei `0x2d216` und `0xe7a8`.** Ohne Aufteilung
des Sollwerts bei `0xe816` genügen nach der
[Wiederholungsprüfung](solo_tx_retry.md) ab `0x2d216` höchstens 382
statt 386 Takte. Der E-Weg braucht höchstens 285. Der Weg über das
gesetzte Flag bei `0x2d278` markiert den nächsten Aufruf und benötigt
höchstens 381 Takte. Für die verbleibende Aufteilung über `0x2dc8c`
muss die vorzeichenbehaftete Frist 512 minus Z-Zeitbasis größer als
die nichtnegative Zählerphase und mindestens 0xff00 sein. Die Zeitbasis
liegt damit zwischen 512 − 0x7fffffff und 512 − 0xff00. Die Sättigung
entfällt beim nächsten Eintritt. Die bereits geprüfte Nullrückgabe der
Korrekturfrist lässt den auf 32.768 aufgeteilten Vergleichswert als
Untergrenze bestehen. Von den fünf so eingesparten Takten sind für
die Vereinigung aller Fälle vier nutzbar. Die 175 bzw. 177 Takte der
ersten Auswahlen ab `0xe7a8` ändern sich dabei nicht.

**Restzeit null nach `0xe7f6`.** Nur für die beiden Vordergrundstellen
`0xe40c` und `0x15686` und einen Eintritt vor der ersten weiteren
Vordergrundauswahl prüft der Lauf die Übergabe. Auf 19 Zuständen samt
gesperrten Aufrufen wird die Restzeit nicht durch `discardQueuedMoves`
gelöscht. Ohne Aufteilung genügen bis RETI 501 statt 505 Takte. Bei
Aufteilung ist der Sollwert mindestens 0xff00. Restzeit null verlangt
dann, dass der tatsächliche Vergleichswert den Sollwert erreicht hat.
Damit entfällt der erneute Vergleich beim nächsten Eintritt. Gemeinsam
genügen zwei Takte weniger. Bei positiver Restzeit bleibt der bisherige
Ansatz erhalten.

## Geltungsbereich und Wiederholung

Der Prüfer kontrolliert im verknüpften Bild die Schreibstellen der
Zeitbasis bei `0x0208…0x020b`, die nach den verwendeten Berechnungen
verbleibenden Timer1-Wege, die sechs anderen Vektoren und den
Vordergrund. Es gelten weiterhin die Bedingungen für die reguläre
Aufrufklasse, intakte Register und Objekte sowie die bisherigen
Zeit- und Phasenbedingungen. Fünf Gegenproben verändern je einen
Operanden im verknüpften Ablauf. `releaseProof=False`.

```sh
python3 -B solo_tx_reentry_clock.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
