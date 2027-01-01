# Vergleich der Interruptpfade und Heizzeiten auf 1f6acee1

**Diagnose auf Arduino #3002 und Native #1438** mit den
[gebundenen Archiven](current.py) und [Vorbehalten](STATUS.md).
Der ältere Vergleich kommt aus Arduino #3000 auf c48c392c.

## Vektoren

Der [Graphvergleich](irq_current.py) setzt die Einsprungadresse des
geänderten `performMove<1>` bei 0x2d1f8 an. Das Ende wandert von
0x2ddaa auf 0x2dd44. Hinter diesem Bereich werden 102 Bytes zum
Namen der neuen Adressen addiert. Verglichen werden Länge, Operation
und Operanden, bei Verzweigungen und Aufrufen das aufgelöste Ziel.
Die Kante in den geänderten Teil bleibt ausdrücklich als Schnitt.
Befehle im geänderten Teil und Zustände mit einer Rückkehr dorthin
sind von der Weggleichheit ausgenommen.

| Vektor | Zustände alt | Zustände neu | Gleiche Zustände außerhalb | Geprüfte Adressen inkl. JMP |
|---|---:|---:|---:|---:|
| Timer1 | 38.254 | 38.223 | 27.540 | 6.371 |
| COMPA | 224 | 224 | 224 | 225 |
| COMPB | 1.259 | 1.259 | 1.259 | 810 |
| Überlauf | 45 | 45 | 45 | 46 |
| RX | 47 | 47 | 47 | 48 |
| TX | 48 | 48 | 48 | 49 |
| Timer3 | 50 | 50 | 50 | 51 |

Auch die Nachfolger und die Sperrzuordnung dieser Zustände sind
gleich. Timer1 maskiert sich selbst. Die anderen sechs Vektoren
haben keine offene Stelle. Ab der CLI 0xe802 bis RETI endet der
Rückweg in allen vier Aufrufkontexten ohne weitere Öffnung. Nur
zwei der vier Kontexte erlauben die Auswahl an der CLI. Für die
[veränderte E-Freigabe](arm_current.md) zählen die neu ermittelten
Ausführungszeiten. Aus gleichen Wegen folgt keine gleiche Ankunftszeit.

## Freigabe und PWM

Die [zweite Prüfung](thermal_current.py) benutzt auf beiden Bildern
den verfeinerten COMPB-Graphen mit 17.013 Zuständen. Sie liest
Befehle, Symbole, Vektoren und Sprungziele jeweils aus dem
betreffenden Archiv. Für die drei Quellprüfungen in HAL.cpp,
HotendCoolers.cpp und TemperatureAdcDomain.h werden die Arduino-
Quellen nach Abgleich mit dem Checkout benutzt. Das Native-Archiv
enthält die Objekte. Den Vergleich der geladenen Abschnitte und die
Fortschaltung des Rasters deckt [wrap_current](wrap_current.md).

Ab CLI 0xe438 bis zur ersten sicheren Auswahl ergeben die
[Heizbedingungen](../../joint/grant_clock.md) mit gültiger
Vergleichsprüfung und höchstens einer der ersten beiden Reservierungen
392 Takte ohne Synchronisierung, sonst je nach Aufruf 501 oder 516.
Ohne diese Vergleichsannahme hat der Prüfer einen 537er-Pfad.
Bei freier Timer3-Probe und [Hotend als Ziel](../../joint/wait_hotonly.md)
gelten 381, bei vorher ausgeschaltetem Hotend 334. Nur die freie Probe
allein lässt im allgemeineren Kanalmodell auch 394 zu.
Die Kontrolle der letzten Flagprobe liefert 179 Takte ab CLI.

Für [warme PWM](../../joint/pwmprice.md) gelten die dort erforderlichen
Bedingungen zu Tastenzustand, Lüfter, ADC, Reservierungen, Heizvergleich,
einmaliger Synchronisierung und regulärem Dienstindex. Eintritt mit
acht Takten bis zum Handler im wachen Modell. Im Prüfer stehen je
zwei Takte mehr für die ältere Eintrittsrechnung.

| COMPB bis RETI, eigene CPU-Takte | Rest 0 | Rest 1 | Rest 2 oder 3 |
|---|---:|---:|---:|
| Warm | 728 | 837 | 797 |
| Ohne Synchronisierung und ohne Wiederholung | 582 | 691 | 651 |
| Beide Heizkanäle aus | 654 | 738 | 723 |

Die Spalten benutzen die Dienstnummer modulo vier. **333 ist keine
allgemeine Obergrenze.** Die engere Klasse braucht einen eigenen
Beleg. Die Prüfungen bewerten die Preise unter den genannten
Betriebsbedingungen. Das Erreichen der Bedingungen in einer
Druckvorgeschichte bleibt offen.

## Anschlusspunkt für die Timerphasen

Bei den [Phasenrechnungen](phase.md) ist die Zeile X mit Z-Termin
und warmem B erneut verwendbar. Die neu berechneten Eingaben sind
TX ≤ 84, Rückweg ≤ 487, G ≤ 392, Überlauf ≤ 85, RX ≤ 82,
Lesung binnen 33 ab Auswahl. Für T = 1.532 genügen bei I = 36
TCNT1 ≤ 1.464 / 1.283 / 1.392 für Rest 0 / 36 / 40 und
Z-Basis plus TCNT1 ≤ 4.466. Unter den übrigen dort genannten
Voraussetzungen bestehen **12.132 von 16.384** Phasen für jeden
ersten Abschluss in TX. 4.252 Phasen bleiben mit dieser groben
Rechnung unentschieden. Die Zahlen sind keine Häufigkeiten.
Kein pauschaler Übertrag von Druckzeiten oder anderen Tabellenzeilen.

## Nachprüfung

Ab `research/task0032-ports`, Assertions aktiv, Python 3.12,
NetworkX 3.4.2. SOURCE ist der vollständige Checkout von 1f6acee1.
Die Prüfungen schreiben jeweils eine sortierte JSON-Zeile mit LF.

```sh
python3 -B -m parallel.d.irq_current "$SOURCE" 3000.zip 3002.zip 1438.zip
python3 -B -m parallel.d.thermal_current "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.irq_current_test parallel.d.phase_test
```

* Graphvergleich SHA-256 `2ea6bcf31853870f57351bb07f1edb05bd7564edfb6390223cb4b3d2e4145f37`.
* Heizzeiten SHA-256 `94f86c9c699244d787501b8a863bdd144c925e0417f9971079e5d011fa39ba9a`.
