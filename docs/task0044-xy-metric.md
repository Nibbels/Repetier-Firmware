# Task0044 · Weg je Takt für kurze XY-Züge

## Ergebnis und Grenze

Kann der Diagonalversuch mit 139/128 durch eine für jede kurze XY-Richtung berechenbare Größe ersetzt werden? Für die **reine Weg- und Periodenrechnung** genügt ein vorzeichenloses Byte je vorbereiteter Sehne mit 1–64 Primärschritten. [Rechenkern](../research/task0044-lookahead/xy_metric.cpp) und [Prüfung](../research/task0044-lookahead/xy_metric.py) sind isoliert. Die Firmware benutzt diesen Faktor bisher nicht. Die 64 ergeben sich aus dem Untersuchungsbereich der Nachschubregelung und begrenzen keine erlaubte G1-Länge.

## Gemeinsame Auflösung

Mit S Schritten/mm für X und Y sei n der größere und m der kleinere absolute Schrittbetrag. Die tatsächliche Länge ist √(n²+m²)/S, der Weg je Takt √(n²+m²)/(n S). X und Y tauschen zu dürfen folgt für diesen Betrag aus der [gemeinsamen Auflösung](https://github.com/Nibbels/Repetier-Firmware/pull/267). Die Vorzeichen und die Zuordnung zu den einzelnen Motoren bleiben für die Übergangsprüfung erforderlich.

Der Versuch misst in Einheiten einer XY-Motorteilung. Er rundet den Weg je Schritt auf Vielfache von 1/512 nach oben. Der ganzzahlige Faktor q liegt dadurch zwischen 512 und 725. Nur q − 512 muss gespeichert werden. Bei einem eigenen Byte in allen 40 Slots wären das 40 Byte zusätzlich vor Layout- und Stackprüfung. Die Queue bleibt im Versuch unangetastet.

Der entscheidende Rechenschritt ist q = 1 + ⌊isqrt((n²+m²) × 2¹⁸ − 1) / n⌋. isqrt liefert die abgerundete Ganzzahlwurzel. Mit dem Abzug vor der Wurzel wird der nächstgrößere ganzzahlige Faktor auch bei exakter Teilbarkeit korrekt gewählt. Selbst bei 64 × 64 liegt das Argument mit 2³¹ − 1 noch im Eingabebereich der bestehenden HAL-Funktion. Die Verschiebung erfolgt vorzeichenlos.

| Projektion | q | gespeicherter Wert |
|---|---:|---:|
| Achsparallel | 512 | 0 |
| 6 × 5 oder 5 × 6 | 667 | 155 |
| Gleiche Beträge | 725 | 213 |

Das Verhältnis der beiden letzten Zeitfaktoren ist 725/667. Der [frühere Versuch](task0044-diagonal.md#weshalb-eine-streckenkorrektur-hilft) normiert dagegen auf die 5 × 6-Sehne. Die Nenner der beiden Versuche haben unterschiedliche Einheiten. Ein Wechsel des Bezugs macht eine Umrechnung von Energie, Rate, Bremsgrenzen, Advance und Nachschub erforderlich.

## Perioden

Sei d die positive Summe beider Geschwindigkeitswurzeln im gemeinsamen Maßstab. Der Versuch beschränkt d wie die bisherige Rechnung auf 1 bis 62.500. Die ideale Zeit in CPU-Takten beträgt 32.000.000 × √(n²+m²)/(n d).

- Unter 489 passt der Grundwert womöglich nicht in 16 Bit. Hier genügt einmaliges Aufrunden von 62.500 × q / d. Der Zähler passt einschließlich Rundungszuschlag in 32 Bit.
- Ab 489 nutzt der Versuch T = ⌈32.000.000/d⌉ aus der bestehenden Rechnung und addiert ⌈T × (q−512)/512⌉. Zwei kleine Teilprodukte vermeiden die 32-Bit-Schiebeschleife. Die Hostprüfung vergleicht jeden Fall zusätzlich mit der breiten Multiplikation.

Beide Rundungen können die Periodendauer nur verlängern. Das gilt relativ zur angegebenen idealen Zeit bei gleichem d. Die Aussage umfasst keine physische Geschwindigkeitsgarantie.

## Nachweise

Die Hostprüfung deckt alle 2.144 sortierten Paare mit 1 ≤ n ≤ 64 und 0 ≤ m ≤ n ab. Davon ergeben sich 205 verschiedene Faktoren. Sie prüft die exakten quadratischen Grenzen für q und alle 13.375.000 Kombinationen aus den 214 möglichen Bytewerten im Bereich 0–213 und den positiven Nennern. Für festes q und d ist die längste relative Periode bei der kleinsten geometrischen Strecke je Takt erreicht. So reicht je Faktor die ungünstigste Projektion für den Gesamtvergleich.

- Größte relative Aufrundung der Länge 0,191122 % bei 46 × 5.
- Größte gesamte Periodenverlängerung 0,578382 % bei 45 × 4 und d = 62.499. Eine unabhängige ganzzahlige Rechnung hat das Quadrat des maximalen Verhältnisses mit 84.569.203.876.775.409 / 83.599.360.000.000.000 bestätigt.
- Für 5 × 5, 6 × 6, 5 × 6 und 6 × 5 bis d = 10.000 liegt die maximale Verlängerung bei 0,177026 %. Das ist eine Teilmenge zur Einordnung der ersten Diagonalbeispiele.

### Isolierter AVR-Link

ATmega2560, AVR GCC 7.3.0, Os und LTO. Der Test mit der Option `--avr-bin` übernimmt den unveränderten Körper von HAL::integerSqrt und die Periodenhelfer aus dem Forschungsstand. Der AVR-Interpreter misst jeweils ab Funktionseintritt bis einschließlich Rückkehr mit Unteraufrufen. Keine Unterbrechungen oder Kosten des Aufrufers. Diese Messungen gelten für das eigenständige Testprogramm.

Die Berechnung des vorgehaltenen Bytes benötigt über alle 2.144 Paare 517–693 Takte. Der Timervergleich verwendet die fünf Bytewerte 0, 1, 127, 155 und 213 je ausgewähltem d. Die Differenzen beziehen sich auf jeweils denselben Nenner.

| d | geprüfte Nenner | Grundwert, Takte | Mit Wegfaktor, Takte | Zusatz je Paar, Takte |
|---|---:|---:|---:|---:|
| 1–488 | 28 | 626–653 | 679–712 | 38–77 |
| 489–511 | 23 | 248–264 | 329–345 | 81 |
| 512–8.191 | 69 | 80–125 | 152–197 | 72 |
| 8.192–62.500 | 406 | 73–79 | 145–151 | 72 |

Das sind beobachtete Zeiten für die ausgewählten Operanden. Bei einer ohnehin wiederverwendbaren Plateauperiode entfiele eine Neuberechnung. Die Versuche messen weder eine Ersparnis am Firmware-Image noch die freie Timer1-Reserve.

## Nächste Entscheidung

Vor einer Übernahme müssen die tatsächlichen vorzeichenbehafteten Motoranteile, die zulässigen Übergänge, die Bremsenergie und jeder mögliche bereits scharfgeschaltete Schritt zusammenpassen. Dazu kommt der Wechsel zwischen kurzen und längeren Zügen sowie Z und E als Taktgeber. Eine feste Grenze der virtuellen Rate kann Diagonalen unnötig verlangsamen. Das zuerst am Durchsatz prüfen. Danach die [Gegenfälle für Advance und Nachschub](task0044-diagonal-clock.md), den letzten E-Ausgleich, Timer1-Fristen, Flash und Stack auf dem gemeinsamen Stand prüfen. Die bisherigen Versuche qualifizieren nur die Arithmetik.
