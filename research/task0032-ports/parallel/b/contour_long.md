# Geänderte Kontur über 1.024 Lagen

**Bei unveränderten Eingabewerten bleibt der Rundungsrest gebunden.**
Alle 16 Varianten treffen auf dem Host an jeder der 4.096 Ecken
die Sollposition X/Y. Die nominale Höhe und das getrennt berechnete
Z-Ziel stimmen in jeder Schicht. Die E-Grundbuchungen folgen in jedem
Präfix der gewichteten **eingegangenen** Menge bis auf die normale
Rundung. Zwei Abweichungen zur ungerundeten Vorlage sind getrennt
zu bewerten.

## Prüffolge

Zeitnull vor der ersten Höhenänderung, X65 Y40, Schrittreste null.
RF2000-X44 mit 152,38 XY-, 1.280 Z- und 280 E-Schritten/mm. Eine
Schicht hebt Z um 0,125 mm. Das gedrehte Quadrat besteht aus vier
Seiten mit je acht Abschnitten. Der erste Abschnitt geht um 2/32 mm
in X und 1/32 mm in Y weiter. Nach jeder Seite 90° Richtungswechsel.
Die absoluten X/Y-Positionen werden aus ganzzahligen Zweiunddreißigsteln
mit 7.619/50 Schritten/mm gegengeprüft. Je Variante 32.768
Druckabschnitte. Der direkte Vergleich erfolgt **nach jedem Abschnitt**.
Alle Lagen schließen bei X9.905 Y6.095 in Schritten. Nach Lage 1.024
steht Z nominell bei 163.840 Schritten.

Der Sollzuwachs je Abschnitt ist 1/512 mm Filament. Fluss konstant
100 % oder periodisch 100, 50, 50, 100 %. Jeder zweite Test setzt
den Beginn der nächsten bestätigten Lage vor die Aktualisierung der
aktuellen, die Gegenprobe danach. Die Rechnung gibt diese
Planungsstände vor. Sie simuliert keine tatsächliche Geschwindigkeit
des Nachschubs.

## Ausblendende

Konstante Mesh-Tiefe −128 im Bereich des Quadrats, oberster Punkt
außerhalb bei 0, keine weiteren Offsets. Die erste Lage liegt bei 160,
die letzte Ausblendgrenze bei 2.720 Schritten. Das Z-Ziel gegenüber
dem Nennwert ist min(0, 8 × (Lage − 17)). Bei Bestätigung der
Folgelage vor der Neuberechnung entfällt der Zuschlag für Lage 17,
wie im [AVR-Vergleich](contour.md). Der Unterschied kann zunächst
nur im Rest sichtbar sein.

| Fluss und genaue Eingabe | E-Grundmenge | ECMP spät | Q23-Rest spät | ECMP früh | Q23-Rest früh |
|---|---:|---:|---:|---:|---:|
| Konstant | 17.920 | 13 | 8.388.496 | 13 | 838.756 |
| Wechselnd | 13.440 | 10 | 4.194.220 | 9 | 7.130.238 |

Die Gegenrechnung summiert die veröffentlichten ganzzahligen
Verhältnisse über alle Grundbuchungen. Die Differenz bleibt außerhalb
der Ausblendung konstant, solange kein weiterer Zuschlag anfällt.

## Eingangsauflösung bei absolutem E

Beginnt die absolute E-Koordinate mit 32.768 mm, hat das nächste
darstellbare binary32-Feld bereits 1/256 mm Abstand. Bei Rundung
zur geraden Endziffer lauten die gelieferten vier Zuwächse in
1/512 mm jeweils **0, 2, 2, 0**. Bei konstantem Fluss stimmt die
Gesamtsumme am Ende jeder Seite. Dazwischen weicht der kumulierte
E-Wunsch um höchstens 280/512 Schritte ab. 16.384 nominell positive
Zuwächse werden zu null.

Bei der vorgegebenen Wechselphase liegen beide doppelten Zuwächse
im halben Fluss. Somit treffen 8.960 statt der aus dem ursprünglichen
Entwurf erwarteten 13.440 Schritte ein. Dieselbe Rechnung mit
absolutem E ab 0 oder relativem E bei beiden Startwerten ergibt alle
13.440. Dieser zugespitzte Test belegt eine Grenze der Eingangsdaten.
Er belegt keine solche Flussfolge im Druck und keinen Verlust bereits
gebuchter Schritte.

Allgemein ergibt sich für die gewichtete Differenz vor weiteren
Rundungen bei absoluten Koordinaten mit Darstellungsfehler δ und
Fluss f durch Verschieben der Summe

    Σ fᵢ (δᵢ − δᵢ₋₁) = fₙ δₙ − f₁ δ₀ + Σ (fᵢ − fᵢ₊₁) δᵢ.

Die rechte Summe endet bei n−1. Bei konstantem Fluss zählen nur
die beiden Endpunkte. Bei wechselndem Fluss kann der Unterschied
mit der Summe der betragsmäßigen Änderungen wachsen. Eine Garantie
allein aus korrekten Endkoordinaten reicht dann nicht.

## Nachprüfung

[contour_long.py](contour_long.py) als Python-Modul
`parallel.b.contour_long` ab `research/task0032-ports`, mit dem
Arduino-Originalarchiv #3000 für
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`. Python 3.12 mit
Assertions, g++ und C++17. Der [Quelltest](contour_long.cpp)
nutzt die Header aus dem Archiv einschließlich MoveTarget,
ExtrusionPlanner, der unveränderten internen Bresenham-Phase
von StepExecutor, PrintLayers und BedCompensation. Die Hostoption
für den Zugriff auf StepErrors ändert die Firmware nicht.

Die Rechnung setzt angenommene, vollständig ausgeführte Linien
ohne Überfahrt, Störung, Jog oder Wobble voraus. Sie zählt nominelle
Achsschritte und E-Buchungen. Ein ausgeregeltes Z-Ziel ist keine
Messung der physischen Z-Flanken. Timing, DIR-Einstellung, Vorhalt und
Motorpositionen sind im [separaten AVR-Vergleich](contour.md)
nur für dessen eigene Eingaben beobachtet.

## Nach der Umstellung auf positive XY-Deposition

Der Prüfer akzeptiert zusätzlich den Pfad zum Originalarchiv
[Arduino #3002](deposition.md) und die Laufnummer 3002 als
zweites Argument. Er verwendet dann die Header von `1f6acee1`
mit `addDepositionStep()`. Alle im Versuch tatsächlich gebuchten
Grundschritte sind positive XY-Ablage. Die 16 Ergebniszeilen
einschließlich der Endreste stimmen exakt mit dem Wiederholungslauf
auf #3000 überein. Das prüft auch den Wechsel der ECMP-Rechnung
im Inneren der langen Folge. Die Bestätigung der Lagen ist in diesem
Versuch als jeweils echter XY-Druck vorgegeben. Ein stationärer
Wiedervorschub kommt hier nicht vor. #3002 war im separaten
Z-Kettentest fehlgeschlagen.
