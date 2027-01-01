# Kurze COMPB-Dienste ohne ADC-Veröffentlichung

**Für den Nachschub genügen 333 CPU-Takte einschließlich Eintritt und
RETI**, wenn bei regulärem warmem Betrieb kein Heizrahmen beginnt,
keine ADC-Veröffentlichung stattfindet, kein Kompensationsping und
kein 39er- oder 391er-Tick ansteht und beide gespeicherten Heizwerte
von der alten Heizphase abweichen. Ein Tastenscan mit freien Tasten
ist dann erlaubt. Ohne diese beiden Ungleichheiten ergeben sich beim
Scan 339 Takte. Das Überschreiten einer hinreichenden Rechengrenze
belegt keinen UART-Verlust.

Der [Prüfer](pwm_short.py) verwendet beide X44-Bilder von
`1f6acee1620b7bbcfa29eea233b76f39011e60a2` mit der
[aktuellen Wärmeprüfung](thermal_current.py). Vorausgesetzt sind
[der warme Betrieb](../../joint/pwmprice.md) einschließlich
fehlerfreier Heizfreigaben, der dort geprüfte Ruhezustand der Tasten
und ihrer Folgeaktionen, X24 aus, reguläre ADC-Kanäle, gültige
Objektzugriffe und durchgehend geschlossene COMPB-Interrupts.
Die Zeiten beginnen bei der Auswahl mit acht Takten einschließlich
JMP. Die zusätzlichen zwei Takte des konservativen Eintritts aus der
[Überlaufrechnung](wrap_current.md) sind hier bereits abgezogen.

## Gemeinsame Rechnung für B

Jeweils 17.013 verknüpfte Zustände liefern die längsten vollständigen
Wege zu einem ursprünglichen RETI. Der Ausschluss des veröffentlichten
Messwerts erfolgt bei `0xe042`. Im verbliebenen Graphen sind die
drei Timer3-Synchronisierungen und die Wiederholung bei `0xde68`
unerreichbar. Erfolgreiches Summieren bei `0xe34a` und fehlendes
ADC-Ergebnis werden getrennt gezählt. Der Prüfer behält die
Unverträglichkeiten des [PWM-Prüfers](../../joint/pwmprice.py).

| Zusätzliche Arbeit | Ohne Kompensationsping | Mit Kompensationsping |
|---|---:|---:|
| Weder Heizrahmen noch Tastenscan | 286 | 354 |
| Tastenscan | 355 | 423 |
| Heizrahmen | 395 | 463 |

Die Tabelle erlaubt beide periodischen Ticks und eine erfolgreiche
ADC-Probe. Für die genauere Auswahl beginnt man mit 241 und addiert
die Beiträge der tatsächlich durchlaufenen Ereignisse.

| Ereignis | Beitrag |
|---|---:|
| ADC summiert, keine Veröffentlichung | +29 |
| Heizrahmen oder Tastenscan, nie beide | +109 oder +69 |
| Kompensationsping | +68 |
| 39er-Tick | +6 |
| 391er-Tick oder nur Feature bei 196 | +10 oder −3 |
| Je nachgewiesene Ungleichheit außerhalb eines Heizrahmens | −3 |

Am Vergleich bei `0xdf66` bzw. `0xdf78` zählt der gespeicherte
Wert in `pwm_pos_set` gegenüber dem alten `pwm_count_heater`.
Bei Ungleichheit entfällt der jeweilige Gleichheitspfad über
`0xdf6a` bzw. `0xdf7c`. Das Ausbleiben einer physischen Flanke
allein genügt dafür nicht, da auch Gleichheit mit 254 keine
Abschaltung auslöst. Für die drei möglichen Mengen ausgeschlossener
Gleichheiten wiederholt der Prüfer den Graphlauf. Der Preis ohne
zusätzlichen Ausschluss gilt auch bei unbekannter Heizphase.

## Einordnung für den Nachschub

* Ohne Heizrahmen, Ping und Tastenscan genügen 280, sofern 39er-
  und 391er-Tick nicht zusammentreffen. Treffen sie zusammen,
  genügen mit beiden Ungleichheiten ebenfalls 280.
* Unter den eingangs genannten Bedingungen kosten Dienste ohne
  Tastenscan höchstens 264, mit Tastenscan 333. Damit gilt die
  [Phasenzeile](phase.py) mit 264, 333, 333 und 333. Tritt stattdessen
  nur der Ping auf, sind es bis 332. Die 264 für die erste Spalte
  setzen auch dort ausbleibenden Ping voraus.
* Fehlt das ADC-Ergebnis, gehen 29 ab. Damit liegen Ping allein und
  Tastenscan allein sogar mit beiden periodischen Ticks bei 325 bzw.
  326. Eine ausgelassene Probe darf nur mit Nachweis vorausgesetzt werden.

Bei unveränderten Initialzählern zählt n die B-Dienste ab eins.
Rahmenbeginn gilt für n modulo 128 gleich 1. Der aktualisierte
Zähler löst den Tastenscan bei n modulo 4 gleich 2 oder 3 aus.
Der Ping liegt bei n modulo 125 gleich 62 oder 0. Die 39er- und
391er-Ereignisse liegen bei Rest null, das einzelne Feature bei
Rest 196 modulo 391. Der Prüfer `by_index` setzt die ausbleibende
ADC-Veröffentlichung voraus. Für die Auswahl einer konkreten Zeile
müssen die Bediennummer, der ADC-Zähler und gegebenenfalls die beiden
Heizwerte aus dem Verlauf folgen. Der Graphlauf belegt keine solche
Vorgeschichte und keine Hardwarefreigabe.

Ab `research/task0032-ports` mit aktiven Assertions, Python ab 3.11,
NetworkX 3.4.2 und SOURCE auf dem angegebenen Checkout.

```sh
python3 -B -m parallel.d.pwm_short "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.pwm_short_test
```

SHA-256 der sortierten Ergebniszeile mit LF
`43d57ed1788b27e849655bb3ed96d634505a31163fdd21d9411367250fd72d61`.

Bei der [vorbereiteten Gegenprobe](early_current.md) ist B Nummer
33.631. Es gelten Rest 3 modulo 4 und Rest 6 modulo 125. Die
alte Heizphase ist 188, gespeichert sind 250 und 254. Keine
Veröffentlichung, kein Rahmen, kein periodischer Tick. Damit
ergeben sich 241 + 29 + 69 − 6 = 333 wie im ausgeführten Weg.
