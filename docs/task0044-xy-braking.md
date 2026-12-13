# Task0044 · XY-Takt, Grenzgeschwindigkeit und Bremsweg

## Entscheidung

Der nächste Hostversuch soll die Diagonale als gemeinsame Wegeinheit verwenden. Die [frühere Rechnung](task0044-xy-metric.md) mit einer Achsteilung als Einheit begrenzt die virtuelle Rate zu früh. Bei 152,38 Schritten/mm entsprechen 31.250 Einheiten/s höchstens 205,08 mm/s. Bei 45° sind jedoch beide Motoren bei einer Bahngeschwindigkeit von 240 mm/s rechnerisch erst bei je rund 25.860 Schritten/s. Das ist eine Untersuchung der Zahlendarstellung. Erreichbare Druckgeschwindigkeiten müssen auf dem vollständigen System gemessen werden.

Die Softwareänderungen liegen allein in der Forschung. [Main 95cdf225](https://github.com/Nibbels/Repetier-Firmware/commit/95cdf22582dabb920b0287691569f8ac838e3f93) enthält die gemeinsame XY-Kalibrierung, den bisherigen Paar- und Rasterplaner und die 40 Slots. Es gibt kein neues Drucker-Image aus diesem Versuch.

## Welches EEPROM gemeint ist

Die [Community-Firmware](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/Eeprom.h#L29-L30) verwendet für X und Y die Adressen 3 und 7 im unteren internen EEPROM. [Schema 6](https://github.com/Nibbels/Repetier-Firmware/blob/95cdf22582dabb920b0287691569f8ac838e3f93/Repetier/EepromZoneLayout.h#L10-L17) beginnt oben bei 0x0800. Die neue Verwaltung liest oder migriert die Community-Werte nicht. Ohne gültigen oberen Header gilt die Ersteinrichtung. Ein Erhalt bei beliebigen Flashprogrammen, externen Schreibzugriffen oder Downgrades folgt daraus nicht.

„Bisher getrennt“ bezieht sich bei [PR 267](https://github.com/Nibbels/Repetier-Firmware/pull/267) auf frühere **Entwicklungsstände von Schema 6 im oberen Bereich**. Dort enthielten 0x0823 und 0x0827 zwei gültige positive Werte. Der neue gemeinsame Wert liegt bei 0x0823, die vier Bytes ab 0x0827 sind reserviert und müssen null sein. Ein früherer positiver Y-Wert scheitert an der [Blockprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/95cdf22582dabb920b0287691569f8ac838e3f93/Repetier/EepromZoneValidation.h#L49-L54), auch bei identischer Auflösung. Die normale Einzelblockreparatur setzt XY- und Z-Auflösung, XY-Mikroschritte und die drei Verfahrwege zurück. Sie entwertet die externen Bettprofile einschließlich des flachen Profils und der Profiloffsets. Andere gültige Blöcke bleiben bei diesem isolierten Fall erhalten. Der untere Speicherbereich wird dafür nicht benötigt.

Zusatzprüfung auf Main 95cdf225 im temporären [EEPROM-Test](https://github.com/Nibbels/Repetier-Firmware/blob/95cdf22582dabb920b0287691569f8ac838e3f93/tests/eeprom-zone-defaults.cpp#L334-L364). Vor dem ersten Start waren die unteren 2.048 Bytes mit einem Muster belegt, X an Adresse 3 mit 178,75 und Y an Adresse 7 mit 167,5. Der obere Bereich war zunächst leer. Der Adapter erlaubte nur Adressen im Bereich 0x0800–0x0BFF. Nach Erstinitialisierung sowie den beiden vorhandenen Fällen mit oberem Y gleich 152,38 bzw. 168,25 und anschließendem Quittieren und Neustart wurde der untere Bereich byteweise mit seinem Original verglichen. Acht Konfigurationen, 16 Reparaturfolgen, alle unverändert. Der obere XY-Wert entsprach dem Werkswert. Diese Messung prüft die Adresstrennung mit Testdaten. Die externe Mesh-Entwertung ist in diesem Replay ein gezählter Aufruf.

## Geometrie und Rechenaufwand

Für n = max(|x|, |y|) und m = min(|x|, |y|) bleiben es n reale Primärschritte. Die Diagonaleinheit entspricht √2 Motorteilungen. Der normierte Schrittweg wird auf k = ⌈512 √(n²+m²)/(n√2)⌉ aufgerundet. Für n von 1 bis 64 gilt k zwischen 363 und 512. Das Byte 512 − k reicht aus. Die [Ganzzahlrechnung](../research/task0044-lookahead/xy_normalized.inc) verwendet dieselbe HAL-Wurzel wie die Achsvariante. Für die längeren Sehnen im Bremsversuch bestimmt eine breite Host-Referenz k. Die Vorbereitung größerer n auf dem AVR ist damit offen.

Die virtuelle Höchstrate ist ⌊Primärgrenze × k/512⌋. Entsprechend wird das Energiegefälle pro Schritt mit dem Quadrat des Faktors umgerechnet und abgerundet. Jede Projektion des Motors i beträgt bei virtueller Rate U genau U × 512 × Δi/(n k) vor Periodenrundung. Der Test begrenzt die Summe der absoluten **signierten** XY-Änderungen und separat E. Die Reserven betragen sechs Schritte/s für XY und drei für E. Der vorhandene paarweise Anschluss bleibt Voraussetzung. Für eine Geschwindigkeit von nur einem Primärschritt/s kann die abgerundete virtuelle Rate null werden. Für diese Fälle ist vor einer Umsetzung ein eigener Grenznachweis erforderlich.

[Arithmetiktest](../research/task0044-lookahead/xy_metric.py) mit Option `--normalized` und dem bestehenden AVR-Werkzeugpfad. Geprüft sind 2.144 Geometrien und 9.375.000 Kombinationen aus Nenner und Bytewert, davon 8.010.710 innerhalb der unabhängig angesetzten Wurzelgrenze. Hier betragen die nominalen Intervalle mindestens 512 Takte. Maximale Periodenverlängerung gegenüber dem geometrischen Ideal im zugelassenen Bereich 0,605634 %. Der frühere Ansatz lag bei 0,578382 %. Das ist der Preis der anderen Skalierung in dieser Metrik.

Der isolierte ATmega2560-Link mit GCC 7.3.0, Os und LTO benötigt für die 2.144 Vorbereitungen jeweils 511–686 Takte. Für die ausgewählten Operanden der [vorherigen Bereichseinteilung](task0044-xy-metric.md#isolierter-avr-link) lagen die Zusatzkosten gegenüber dem Periodenhelfer bei 40–82 Takten unter 489, 77 Takten bei 489–511 und 66 Takten ab 512. Ein- bis Austritt samt Unteraufrufen ohne Aufrufer und Interruptlast. Im Kostenvergleich sind auch bewusst zu hohe Nenner für einzelne Bytewerte enthalten. Der Test belegt keine freie Zeit im echten Timer1.

## Reproduktion des Bremsversuchs

[xy_braking.py](../research/task0044-lookahead/xy_braking.py) erzeugt aus Main 95cdf225 und dem im Git-Verlauf enthaltenen Versuch 421da234 ein temporäres Hostprogramm. Es verwendet das bestehende Testgerüst task0044-grid, die echten Körper für Paarplanung, Reservierung, Energiefortschreibung und Abschluss sowie die Rückwärtsrechnung mit zusätzlicher Kantengrenze aus dem früheren Versuch. Die [synthetische Eingabe und das Orakel](../research/task0044-lookahead/xy_braking.inc) setzen bereits zugelassene Bewegungen voraus. Es gibt keine Änderung an den Standardtests.

Verglichen werden die nominellen Timerintervalle einer vorgefüllten Queue. Alle drei Varianten erhalten dieselben ganzzahligen Wege und vorbereiteten Vorgaben. Die erste verwendet die bisherige Primärrate, die zweite die Achseinheit, die dritte die Diagonaleinheit. Jeweils 60 mm/s Vorgabe außer in den beiden 240-mm/s-Fällen, 1.500 mm/s² je Achse, XY-Jerk 8 mm/s, E-Jerk 6 mm/s. Die Zahlen enthalten weder Vorbereitungszeit noch reale Wartezeiten.

| Fall | Primärschritte | Referenz, Takte | Achseinheit, Takte | Diagonaleinheit, Takte |
|---|---:|---:|---:|---:|
| X gerade | 296 | 1.151.964 | 1.151.964 | 1.152.268 |
| Gleichmäßige Diagonale | 222 | 1.002.244 | 1.002.402 | 1.002.244 |
| 36 Wechsel 5×6 und 6×5 | 222 | 2.056.326 | 1.213.838 | 1.213.914 |
| Wechsel mit 6×6 dazwischen | 222 | 1.860.684 | 1.008.210 | 1.007.958 |
| Kurze und lange Sehnen | 942 | 4.051.145 | 2.773.805 | 2.773.930 |
| Gemischt mit E-Basisschritten | 222 | 1.860.684 | 1.008.210 | 1.007.958 |
| Zwei rechte Winkel | 296 | 1.843.984 | 1.835.938 | 1.836.213 |
| Zwei G1 pro Slot | 444 | 3.086.752 | 1.546.024 | 1.545.698 |
| Vorzeichenwechsel | 50 | 732.502 | 732.548 | 732.904 |
| 240 mm/s, kurze Beschleunigungsstrecke | 1.152 | 2.272.552 | 2.273.384 | 2.272.552 |
| 240 mm/s, längeres Plateau | 3.328 | 3.871.086 | 3.960.436 | 3.871.086 |
| Ein Schritt aus und bis Stillstand | 1 | 66.946 | 67.032 | 66.946 |

Der Plateaufall hält die Verlangsamung um 2,3081 % als Gegenprobe fest. Die Diagonaleinheit muss dort die Referenzzeit exakt erreichen. Auch der Verlust auf X wird begrenzt. Die großen Zeitunterschiede auf wechselnden Sehnen enthalten zugleich die Wirkung der erweiterten Vorschau. Sie sind kein isolierter Geschwindigkeitsgewinn durch die Wahl einer Einheit.

Für jede der beiden Varianten wurden alle 7.397 Primärschritte mit drei Eingriffen wiederholt. Stop, Pause und Direktanforderung treten jeweils nach dem Armieren ein. Der komplette Präfix einschließlich des bereits geplanten Schritts muss dieselbe Energie und Dauer wie ohne Eingriff haben. Danach muss die Energie um genau das unabhängig berechnete Gefälle des jeweiligen Schritts bis auf null sinken. Pro Variante bestanden 22.191 Eingriffe. Die Summen der beim Bremsen überfahrenen Grenzen betragen 93.735 für die Achseinheit und 96.846 für die Diagonaleinheit. Wiederholungen im selben Slot zählen mit. Bei den E-Fällen wurde die nominelle Basisschrittzahl pro Präfix geprüft.

## Offene Grenzen

Die Vorbereitung ist synthetisch und der Motorzugriff im Testgerüst ersetzt. Es gibt keine Aussage zu Richtungsumschaltung am Treiber, Retry vor einem tatsächlichen Puls, physischem E, Advance, verriegeltem Vollabbruch oder Gerätebetrieb. Die nächste Entscheidung erfordert eine Gegenprobe mit echter G1-Aufnahme und derselben Projektion für Advance und Nachschub. Die [95- und 273-G1-Fälle](task0044-diagonal-clock.md) und die historischen L-Werte einschließlich L28 gehören dazu. Ebenso offen bleiben ungleich kalibrierte Z/E-Übergänge, sehr niedrige Raten, Verbrauch der 40 Slots, Zeitgrenzen und integrierter Speicherbedarf.
