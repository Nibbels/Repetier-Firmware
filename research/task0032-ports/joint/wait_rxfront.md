# X44 · Vordergrund während der 64 ASCII-Bytes nach G28

**Bei Bettanforderung null und ruhender E-Ausgabe kosten j verdrängte
Öffnungen bis zur nächsten Auswahl höchstens 374 + 2j Takte
Vordergrund** für j von 0 bis 6. Die unterbrechenden Dienste selbst
kommen hinzu. Die teuerste einzelne Sperre beginnt bei `0xe438` in
`setHeaterDuty`. Eine noch laufende Z-Korrektur ist zulässig.

## Anwendungsbereich

Arduino #2995, [Referenzhost](wait_activeascii_host.md) und die
[ASCII-Bewegungsbedingungen](wait_rxascii.md) bis zur ersten untersuchten
UDR-Lesung. G28 ist erfolgreich zurückgekehrt. Leerer oder mit
Warteeinträgen beginnender Bewegungsring, aktiver Zeiger bei jeder
Vordergrundfortsetzung null, keine E-Buchung und kein COMPA. Es gelten
die Eigentums- und Registerbedingungen des [Dispatcher-Nachweises](wait_activedirect.md)
und die normalen [Kontrollpfade](wait_activeack.md) mit Startlinie null,
Druckphase 0 oder 1, ohne Pause, Bedienaktion, Scan, Stopp, Fehler,
Abschaltung, verlorene Heizfreigabe oder neue E-Freigabe. Die
Voraussetzungen erfassen auch eine am Anschnitt bereits begonnene Sperre.
Die Rechnung umfasst den normalen Präfix bis einschließlich einer
möglichen ersten Fristüberschreitung.

[Timer0 und ADC](wait_rxpoll.md) liefern für alle vier gebundenen
Vorgeschichten den Timer3-Umlauf bei 110.994.688. COMPB 25.440 prüft
und quittiert ein gesetztes TOV3 vor der ADC-Veröffentlichung bei
114.544.460. Die Hostfreigabe folgt bei 114.628.895, das erste
Byteende bei 114.638.895. Erst bei 127.771.904 kann das Flag neu
gesetzt werden. Deshalb ist die [Vordergrundkurve ohne
Synchronisierung](../solo_adc_wrap.py) verwendbar.

## Obergrenzen

F(k) zählt die eigenen CPU-Takte ab dem ersten offenen Befehl für k
offene Befehle einschließlich aller anschließenden Sperren. Der
[Prüfer](wait_rxfront.py) erhält 107.545 Zustände und 84.515 Adressen
mit gesetztem I-Bit. Er behält die Verzögerung nach Freigabe und vier
zusätzliche Takte je EECR-Besuch bei. Engere Preise werden rückwärts
nur über Befehle übertragen, die in jedem beteiligten Kontext offen
sind und ausschließlich offene Nachfolger haben. Bei Verzweigungen
zählt der teuerste verbleibende Weg.

| Fall | F(1) | F(2) | F(3) | F(4) | F(5) | F(6) | F(7) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ohne Verfeinerung von M400 | 449 | 451 | 453 | 454 | 458 | 461 | 463 |
| E-Saldo und Vorhalt null | 392 | 394 | 396 | 398 | 400 | 402 | 404 |
| Dazu Bettanforderung null | 368 | 370 | 372 | 374 | 376 | 378 | 380 |
| Beide Heizanforderungen bei Eintritt null, E wie oben | 329 | 331 | 333 | 335 | 337 | 339 | 341 |
| Ohne Besuch von `0xe438`, E wie oben | 300 | 301 | 316 | 317 | 321 | 323 | 325 |

Steht die betrachtete Anforderung durchgehend an und verdrängen j
Dienste ihre Auswahl, liefert `bound(j)` die Bett-Zeile mit F(j+1) + 6.
Bei Beginn in einer Sperre reicht das Fenster rückwärts bis zum
auslösenden offenen Befehl, einschließlich eines vollständig
eingerechneten gesperrten Unteraufrufs. Beim Anschnitt einer Instruktion
werden bis sechs weitere Takte zugelassen. Nach einem älteren Timer1
zählt der Pflichtbefehl nach RETI als erster offener Befehl. Jede
verdrängte Öffnung lässt höchstens einen weiteren solchen Befehl vor
der nächsten Auswahl zu. Nach einem Abschnitt ohne anstehende
Anforderung beginnt eine neue Rechnung. Eine Fortsetzung jenseits der
siebten Öffnung ist in der Tabelle nicht enthalten.

## Welche Sperren bleiben

* Die [M-Dekodierung](wait_activedirect.py) lässt mit den geprüften
  ASCII-Feldern nur M400 bei `0xb34e` als Aufrufer von
  `waitForMotion` übrig. G4 und Werkzeugwechsel entfallen, M104 S210
  hat kein P und einen positiven Sollwert. Ohne Pause entfallen die
  manuellen E-Aktionen, ohne thermischen Fehler die beiden Sperren
  bei `0x2b4f8` und `0x27744`. Der Kontrollgraph enthält 39.736 Adressen.
* Das Feld `e` der zweiten Freigabe liest vier Bytes ab `0x0a35`.
  E-Saldo und Vorhalt sind beide null. Ohne neue Buchung springt
  `setLeadSteps(0)` bei `0x2ee86` sofort zur Rückkehr. In `drain`
  überspringt `0x2eed2` den Timerstart. So reichen für die einzelne
  M400-Sperre `0x9fe0` auch bei leerer Queue 208 Takte. Ist noch ein
  Warteeintrag veröffentlicht, überspringt `0x9fea` sogar die
  Z-Abfrage und den Aufruf von `drain`. Dann reichen 19 Takte.
* Der [Nullzeiger](../solo_tx_dms_null.py) begrenzt die fünf
  DMS-Sperren auf 151, 164, 139, 153 und 162 Takte. Ab drei
  Öffnungen bleiben Verkettungen möglich, darunter 316 Takte ab
  `0x9d1e`. Die Druckschutzentscheidung `0x32fe2` bleibt enthalten.
* Für die [Heizkanäle](../solo_tx_grants.py) bleiben beide Zielindizes
  und gleichzeitige Reservierungen im Modell. Bei der
  [Bettanforderung null](wait_activedirect.md) darf das Hotend schon
  aktiv sein. Die engere Zeile mit zwei Nullen setzt beide alten
  Anforderungen bei jedem betreffenden Eintritt null voraus.

## Wiederholung

```sh
export PYTHONPATH=$PWD/research/task0032-ports
python3 -B -m unittest joint.wait_rxfront_test joint.wait_rxstart_test joint.wait_rxpoll_test joint.wait_rxascii_test
python3 -B research/task0032-ports/joint/wait_rxfront.py SOURCE 2995.zip observe4 | sha256sum
```

Der Lauf benötigt die gespeicherten Spuren und die Quellen zu #2995.
Er startet keine neue Simulation. Keine Hardwarefreigabe.

SHA-256 der Ergebniszeile einschließlich LF
`fc1b6f27c9f435eb4d4d6676b6d20314633549f9ef129237c213e3d8da5873b2`.
