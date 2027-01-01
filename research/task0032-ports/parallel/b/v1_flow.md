# V1-Kontur bei wechselndem Fluss

**Bis zur nächsten Grundbuchung oder zum Ende der Kontur sind es
höchstens 375 Primärschritte.** Diese Entfernung umfasst auch den
Schichtwechsel. Zusammen mit einer Dienstfrist für die Bewegung
und einer Schranke für den ersten Zugang zur Entleerung ergibt sie
eine Zeitgrenze. Ohne nutzbaren Nachschub oder Entleerung kann
ein gehaltener Einzelschritt weiterhin unbeschränkt alt werden.

RF2000-X44, Arduino #3000 und Native #1436, 16 MHz, Advance 20 ms,
I = 36 bis 40. Dieselben absoluten Eingaben wie bei den
[sechs V1-Konturen](../../joint/solo_native_contours.md).
Geändert sind die erlaubten Mengenfaktoren. Pro XY-Linie M221
33 bis 300 %, DigitFlow 30 bis 100 %, einschließlich wechselnder
Werte in diesen Bereichen. Die Rechnung verlangt keinen bestimmten
Nachschub und erlaubt mehr Kombinationen als eine einzelne
DMS-Regelkurve. Keine Änderung der Achskalibrierung, Wobble aus,
ununterbrochener Besitz und reguläre vollständige Linien.

## Tatsächlich gebuchte Geometrie

Die 192 Drucklinien erhöhen das absolute E um jeweils 1/64 mm.
Bei 280 Schritten/mm beträgt der ungerundete Wunsch je Linie
zwischen 0,433 und 13,125 Schritten. Der kompensierte Schrittrest
liegt in [−0,5, +0,5). Damit entstehen null bis 14 Grundbuchungen.
In drei benachbarten XY-Linien beträgt die Summe mehr als 1,299
Schritte vor Quantisierung. Selbst mit 2⁻²¹ Reserve pro Addition
reicht der Bereich des Rests nicht für drei aufeinanderfolgende
Nullmengen. Der Z-Hub ohne E-Zuwachs ändert den Rest nicht.

| N | Q16 bei kleinstem Fluss | Q16 bei größtem Fluss | Kleinstes N geteilt durch 14, abgerundet |
|---:|---:|---:|---:|
| 80 | 7 | 215 | 5 |
| 79 | 7 | 217 | 5 |
| 62 | 9 | 277 | 4 |
| 63 | 9 | 273 | 4 |

Oberhalb eines ungerundeten E-Schritts ist der Nenner N. Darunter
ist er selbst bei der optionalen Projektion auf die ungerundete
Achslänge größer als 61. Die Verknüpfungsprobe prüft zwölf Fälle
mit den Randfaktoren und unterschiedlichen Resten. Die Kennzeichnung
als Drucklinie bleibt auch bei null Buchungen bestehen. Bei frischem
Start, p = h = 0, rückwärts gesetzter DIR und ECMP null führt die
erste Buchung mit kleinstem Faktor zu p = 1, h = 0, Uhr aus. Bei
größtem Faktor gilt nach der ersten Flanke p = 3, h = 2, Uhr an.
Die [neutrale Regel für den zweiten Schritt](restart.md) darf
hier also nicht unverändert verwendet werden.

## Weg bis zur nächsten Buchung

Gezählt wird ab einem Slot mit Grundbuchung einschließlich dieses
Slots bis vor den Slot mit nächster Grundbuchung. Spätestens der
erste Slot einer Linie mit E-Schritten bucht bereits. Falls der
Auftrag vorher endet, zählt der Rest bis einschließlich letztem
Slot. Innerhalb einer Linie genügen höchstens 80. Die vollständige
Folge der Sollpositionen ergibt bei einer, zwei oder drei Linien
bis zum nächsten produktiven XY-Beginn höchstens **216, 296 bzw.
375** Slots einschließlich der Z-Wechsel von 153 oder 154 Schritten.

Der [verknüpfte Prüfer](v1_flow.py) bildet die längste Strecke
wirklich in der Queue. Elf normale Linien hinterlassen 48 Schritte
plus 0,125 Rest. Ab der zwölften wird der kleinste Fluss vorgegeben.

| Achse | −Y | +Z | +X | +X | +X |
|---|---:|---:|---:|---:|---:|
| Primärschritte | 62 | 154 | 80 | 79 | 79 |
| Grundbuchungen | 1 | 0 | 0 | 0 | 1 |
| Q16-Faktor | 9 | 0 | 7 | 7 | 7 |

62 + 154 + 80 + 79 ergibt 375. Die letzte Spalte bucht wieder
im ersten Slot. Hierzu sind nur die fünf Einträge ab der bestätigten
Vorgeschichte geplant. Keine bestimmte Folge von Empfangszeiten
oder erreichbaren Drucksensorwerten ist vorausgesetzt.

## Saldo und Entleerung

Es gelten die [Dienstbedingungen und die angerechnete Arbeit](density.md)
einschließlich automatischer ECMP. q = p − h ist der Saldo aus
Grundbuchungen mit Zuschlag abzüglich vorzeichenrichtiger Flanken.
Der Start ist ausgeglichen. Die Dichte vier ergibt **q ≤ 9**.

Ein Achswechsel unterbricht das gleichgerichtete Raster nach
höchstens drei Linien. Der reguläre Übergang an der Ecke überträgt
höchstens die aus Ruhe erreichbare Eintrittsrate der nächsten Linie.
Das folgt aus der [Paargrenze](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MotionPlanner.cpp#L485-L503)
und der gekappten Fortsetzungsrate. Bei Eintritt aus Ruhe gilt es
ebenfalls. Innerhalb einer Seite zählt pro Primärschritt höchstens
G = 2 × 228.570 Energiegewinn. Ein Raster oder eine Wiederholung
behält die Energie, ein neuer regulärer Eintritt hat wieder seine
eigene Schranke. Deshalb genügen bei X (80 + 238) G und bei
Y (63 + 187) G. Das liefert Raten bis 12.056 bzw. 10.690 und
zusammen mit den Q16-Grenzen höchstens 40 bzw. 46 Schritte Vorhalt.
Da nur positive Grundbuchungen vorkommen, fällt q nie unter −46.
Zusammen gelten **−46 ≤ q ≤ 9 und −46 ≤ p ≤ 55**. Der Saldo
passt mit der Reservierung weiterer zwei Pulse.

Am **stehenden Ende einer vollständigen XY-Linie** mit Ausstieg
null und intakter Zeitführung folgt die engere Spanne −6 ≤ q ≤ 1.

* Mit N ≥ 62 und höchstens 14 Buchungen bleiben mindestens vier
  Schlussabstände frei. Über 94.675 Takte reichen für alle neun
  Vorwärtspulse, falls mindestens zwei Schritte fehlen oder DIR
  passt. Ein gehaltener Einzelpuls bleibt möglich.
* Für eine schon an der ersten Flanke laufende ununterbrochene
  Rückforderung mit Betrag mindestens zwei gibt es selbst bei
  N = 62 mindestens 369.739 Takte. Das reicht für mehr als 46
  Rückpulse. Eine später begonnene solche Folge erfordert eine
  Änderung des Vorhalts. Wie in der [Schlussrechnung](restart_tail.md)
  ist bei d noch ausstehenden Flanken der vorherige Vorhalt höchstens
  ⌈277 × ⌊√((d+1)G)⌋ / 65.536⌉. Zur vorherigen einen offenen
  Rückforderung kommt höchstens dieser Betrag hinzu. Der Prüfer
  zieht für d ≥ 2 die garantierten Pulse in den letzten d−1
  vollständigen Abständen ab. Das Maximum sechs entsteht bei d = 1.
  Die Rechnung erfordert keine Obergrenze für die Dauer der
  vorletzten Veröffentlichung.

## Zeitnull und Fortschritt

* Ab einer Grundbuchung mit mindestens zwei noch fehlenden Schritten
  oder passender Richtung reichen **74.961 Takte** bis zur dauerhaften
  Deckung dieser Summe. Solange sie fehlt, können h ≥ 0 und weitere
  positive Buchungen die Vorwärtsanforderung nicht aufheben. Spätestens
  nach dem ersten Puls passt auch die Richtung. Bis auf einen Schritt
  gilt die Deckung ebenfalls für jede zunächst gehaltene Anforderung.
* Ist nur ein Gegenschritt offen, genügen ab der nächsten positiven
  Buchung bei weiter fehlender Deckung **19.585 Takte**. Ein zuvor
  geänderter Vorhalt kann den Schritt schon früher freigeben. Werden
  höchstens T Takte je Primärabstand einschließlich der nötigen
  Zwischenvergleiche und zusammen W für Nachschub, Anlaufen und
  zusätzliche Wartezeiten garantiert, genügen daher 375 T + W +
  19.585. Alternativ zählt bei vorherigem Ende der Weg bis zur
  Freigabe und der gesonderte [Zugang zu M400](drain_rounds.md).
* Ab tatsächlichem Eintritt in drain bei h = 0 ohne neue Buchungen
  und mit durchgehender Freigabe reichen **53.140 Takte** bis zur
  letzten Flanke. Das sind 18.530 + 5 × 6.922. Bei frühem Widerruf
  für einen einzelnen Gegenschritt gilt die gesonderte Z-Bedingung.
  Kein Zeitversprechen bis zur Ankunft oder Rückkehr von M400.

T und W sind von der gemeinsamen Zeitachse abhängig. Eine bloße
Sollgeschwindigkeit ist keine Obergrenze für die Ausführungszeit.
Das Modul `parallel.b.v1_flow` verwendet dieselben drei Eingaben
wie [restart](restart.md), mit Assertions. Die Mengenfaktoren werden
im RAM vor der echten Planung vorgegeben. Einen Test der M221-Aufrufe
und Richtungsflanken enthält [die Mehrlagenprobe](contour_edges.md).
