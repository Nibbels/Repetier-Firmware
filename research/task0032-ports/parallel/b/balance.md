# Richtungswechsel bei unterschiedlicher Bettkorrektur

**Ein gleich langer Rückzug und Wiedervorschub kann bei neutralem
Fluss trotz erfolgreicher Entleerung einen bleibenden E-Versatz
erzeugen.** Das betrifft zwei reine E-Bewegungen an verschiedenen
Stellen innerhalb der Ausblendung. Die Firmware wendet ECMP auch
auf diese beiden Bewegungen an. Der Versatz ist Teil der gebuchten
Menge. Die Frage für A ist, ob solche Paare das Filament unabhängig
vom Ort wieder auf die Ausgangsposition bringen sollen.

## Kürzester Vergleich bei unveränderter Einstellung

RF2000-X44, 152,38 XY-, 1.280 Z- und 280 E-Schritte/mm. Zeitnull ist
die erste M400-Prüfung bei ruhender Queue, ausgeglichenem Z, Vorhalt,
E-Saldo, Schrittrest und ECMP-Rest null. Ein Rückzug um 1 mm, ein
E-freier Ortswechsel und ein Wiedervorschub um 1 mm reichen. Vor
beiden E-Bewegungen ist die örtliche Korrektur neu berechnet. Auch
eine Rückfahrt ohne E zum ersten Ort und erneutes M400 beseitigen
den Unterschied nicht. Die Bilanz endet nach dieser Prüfung.

[Prüfer](balance.py) für Arduino #3000 und Native #1436 auf
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`. Bei I = 36 ergibt
sich mit und ohne eingeschalteten Advance dieselbe Tabelle.
Die Flanken zählen vorzeichenrichtig, Rückzug negativ.

| Nominales Z | Rückzug → Vorschub | Grundmenge nach Fluss | Nettoflanken | ECMP-Rest in 2⁻²³ |
|---:|---|---:|---:|---:|
| 0,5 mm | oben → Tal | 0 | +13 | 8.388.496 |
| 0,5 mm | Tal → oben | 0 | −14 | 112 |
| 0,5 mm | Tal → Tal | 0 | 0 | 0 |
| 2,25 mm | oben → Tal | 0 | +13 | 8.388.496 |
| 2,5 mm | oben → Tal | 0 | 0 | 0 |
| 2,5 mm | oben → oben, Vorschub mit halbem Fluss | −140 | −140 | 0 |

## Wann sich die Differenz addiert

Für ganzzahlige vorzeichenbehaftete Grundschritte dᵢ ∈ {−1,+1},
veröffentlichte Q23-Verhältnisse rᵢ, U = 2²³ und Eingangsrest u
gilt nach Abschluss aller vollständigen Buchungen ohne Reset oder
Sperre

    ECMP-Zusatz = floor((u + Σ dᵢ rᵢ) / U)
    neuer Rest  = u + Σ dᵢ rᵢ − U · ECMP-Zusatz.

Das folgt aus der Normalisierung nach *jedem* Grundschritt, auch
rückwärts. M400 setzt diesen Rest nicht zurück. Bei exakt gleichen
Vor- und Rückzahlen und gleichem Verhältnis verschwinden die
Zusatzschritte für das Paar unabhängig vom Anfangsrest. Allgemein
entscheidet die Differenz der beiden gewichteten Summen. Bei festem
Paar mit den zwei veröffentlichten Werten 0 und 419.430 sind es
±117.440.400 Einheiten je Wiederholung. Für **20 gleich orientierte
Paare** ergeben sich rechnerisch aus u = 0 insgesamt +279 bzw.
−280 Schritte, also rund 1 mm Filament. Umgekehrte Paare mit
ausgetauschten Orten können dies vollständig ausgleichen. Das ist
keine Prognose über die Verteilung der Orte in einem Druck. Eine
Änderung des Flusses kann bereits die Grundmenge ändern, siehe die
letzte Kontrolle.

## Herkunft und Reichweite

* Gültige Rechengeometrie mit 11 × 11 Stützstellen, X ab 15 und Y ab
  30 mm im 20-mm-Raster, Referenz und weitere Offsets null. Die ersten
  beiden Spalten liegen oben, die übrigen 128 Z-Schritte tiefer.
  Bei X = 35 und 55 mm, Y = 30 mm liefert die Interpolation genau
  0 und −128. Erste bestätigte Schicht 320, vorherige und aktuelle
  Schicht 320 und 640. Das Ausblendende liegt bei 320 + 20 · 128 =
  2.880. Im Tal sind Z-Ziel −112 und ECMP 128/2.560, gerundet
  419.430 Einheiten. An der Grenze 2.880 gilt bei vorheriger Schicht
  2.560 noch der volle Zuschlag trotz Z-Ziel null. Diese Probe deckt
  vertauschte aktuelle und vorige Schichten in der RAM-Vorbereitung
  auf. Bei 3.200 mit vorheriger Schicht 2.880 entfällt der Zuschlag. Während der reinen E-Bewegungen
  bleiben Ausblendung, XY und Z unverändert, auch bei einer erneuten
  Veröffentlichung. Keine weitere Z-Anforderung im Planervorlauf.
* [MotionPlanner.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MotionPlanner.cpp#L398)
  setzt den Vorhaltfaktor bei reinen E-Linien auf null.
  [StepExecutor.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L1011-L1023)
  prüft beim ECMP-Zusatz die Queue-Zugehörigkeit und die Richtung.
  Die [M400-Schleife](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/GCodeMotion.cpp#L199-L210)
  erzwingt die erneute Berechnung bei aktiver Kompensation nach
  erfolgreichem Warten.
* Als Python-Modul `parallel.b.balance` mit aktiven Assertions aus
  `research/task0032-ports`, Argumente Original-ZIP #3000 und #1436.
  Die [Eingabeprüfung](images.py) bindet beide Programme. Vorbereitete
  RAM-Zustände an den Endpunkten, gelinkter M400-Zweig ab `0xb346`,
  einschließlich `recalculateZCompensation`, gelinktes
  `prepareSteps`, E-Buchung ab `0x2d42c` und COMPA bis zur Ruhe.
  Die Probe prüft alle 24 Fälle gegen den ganzzahligen Ausdruck und
  liest DIR und STEP. Sie setzt erfolgreiche Zulassung, unveränderte
  Zuständigkeit, ungestörte Bedienung und korrekte Positionierung
  voraus. Die XY-Fahrt, der Upload der Messwerte und die Zeit zwischen
  den Aufrufen sind nicht simuliert. Kein Nachweis einer Fehlfunktion
  im Referenzdruck, einer mechanischen Toleranz oder einer IRQ-Frist.
