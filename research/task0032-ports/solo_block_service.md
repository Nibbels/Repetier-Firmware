# RF2000 Solo · E-Rückstand bei beliebigem Nachschub im Mischprofil

**Am Eintritt in die abschließende Entleerung bleiben höchstens vier Rückschritte oder ein Vorwärtsschritt offen.** Bis zur letzten steigenden E-Flanke genügen dann 38.528 CPU-Takte, also 2,408 ms. Die Aussage gilt für die unten beschriebene Familie mit gekoppelten Raten und gesichertem E-Dienst. Der [Prüfer](solo_block_service.py) verwendet dafür weder gemessene Wartezeiten noch einen aus den beobachteten Fahrten abgeleiteten Zeitpunkt für den nächsten G1.

## Geltungsbereich

- [256 G1 ab N15](solo_block_geometry.md), F5880, 6.392 positive X-Schritte und 734 positive E-Grundbuchungen an den festgelegten Indizes. Je Grundbuchung höchstens ein ECMP-Zusatz mit Verhältnis von 0 bis 419.431 in 2⁻²³ und durchgehendem Rest. Kein Zurücksetzen des Rests. Für die Zeilen ohne Zusatz gilt Verhältnis null.
- Ausgeglichener Start, ein Inhaber des E-Ausgangs, keine fremden E-Aufträge, keine Unterbrechung durch Fehler, Stoppbefehl oder Wechsel des Besitzers. Reguläre Übergänge bei null sind erlaubt, auch mit beliebig langer Pause. Jede Grundbuchung einschließlich Zusatz ist eine Transaktion. Der Vorhalt wird an den X-Grenzen mit dem zugehörigen Ratenwert und Faktor 147, 150 oder 152 aktualisiert. Eine zusätzliche Veröffentlichung an derselben Stelle ist bei Stillstand mit Rate und Vorhalt null erlaubt. Die letzte Veröffentlichung nach X 6.392 setzt den Vorhalt auf null. Danach folgen keine neuen Aufträge.
- [Dienstbedingungen der E-Ausgabe](solo_booking.md) einschließlich IRQ-, Freigabe- und Wartebedingungen aus der [signierten Rechnung](solo_signed_service.md), I = 36, alter Rest höchstens 40 Ticks. Ab durchgehend mindestens zwei offenen Schritten derselben Richtung kommt der erste Puls innerhalb von F = 19.585 Takten, jeder folgende innerhalb B = 6.666. Eine neue Buchung oder ein unveränderter Vorhalt verlängert die laufende Frist nicht. Ab Eintritt in drain() kostet der erste Puls höchstens 18.530 Takte, auch bei nur einem Gegenschritt.
- Genau ein X-Schritt je produktivem Timer1-Aufruf. Innerhalb jedes G1 mindestens die angesetzte Sollperiode zwischen steigenden X-Flanken. Für den zusätzlichen Beitrag 338 muss der Zeitanker frühestens an der letzten Flanke liegen, die Wartezeit bis zum nächsten Eintritt mindestens die volle Sollperiode umfassen und der nächste Schritt wieder über 0x2d65e laufen. Der [kürzeste verlinkte Pfad](solo_ramp_floor.py) ab Vektorroutine bis vor diesem SBI kostet mindestens 338 Takte. Für G1-Wechsel gibt es keinerlei Zeitgutschrift.
- Die ganzzahlige Rate v ist die abgerundete Wurzel der Energie E, höchstens 14.939 Schritte/s. Ohne weitere Kopplung sind mindestens 1.072 Takte je vollständigem inneren Abstand nötig. Bei gekoppelten Raten gelten die Grenzen der folgenden Abschnitte zusätzlich für die Endpunkte der jeweils verwendeten Zeitrechnung.

## Ergebnisse auf #2995

D bezeichnet die erlaubte Änderung von E pro X-Schritt einschließlich einer etwaigen Übergabe. Die beiden Zeitspalten begrenzen die Dauer einer zusammenhängenden Folge mit mindestens zwei offenen Schritten in der genannten Richtung. Alle Zeiten sind CPU-Takte. Die Bereiche sind äußere Grenzen. Ihre Endpunkte müssen auf keiner tatsächlichen Fahrt auftreten.

| D | Zusatzzeit je innerem Schritt | ECMP maximal in 2⁻²³ | Offen während der Fahrt | Dauer vorwärts | Dauer rückwärts | Bei Entleerung | Bis letzter Puls ab drain() |
|---:|---:|---:|---:|---:|---:|---:|---:|
| frei | 0 | 0 | −35 bis +39 | 1.039.483 | 239.563 | −35 bis +3 | 245.174 |
| frei | 0 | 419.431 | −35 bis +40 | 1.246.129 | 239.563 | −35 bis +4 | 245.174 |
| 457.140 | 0 | 0 | −5 bis +9 | 386.215 | 52.915 | −4 bis +1 | 38.528 |
| 457.140 | 0 | 419.431 | −5 bis +10 | 466.207 | 52.915 | −4 bis +1 | 38.528 |
| 457.140 | 338 | 0 | −5 bis +7 | 186.235 | 46.249 | −4 bis +1 | 38.528 |
| 457.140 | 338 | 419.431 | −5 bis +8 | 239.563 | 46.249 | −4 bis +1 | 38.528 |
| 480.000 | 338 | 0 | −5 bis +7 | 192.901 | 52.915 | −4 bis +1 | 38.528 |
| 480.000 | 338 | 419.431 | −5 bis +8 | 252.895 | 52.915 | −4 bis +1 | 38.528 |

Das Alter einer einzelnen, entgegen der letzten Richtung offenen Anforderung ist bei beliebig langem Warten auf die nächste Buchung unbeschränkt. Auch die 38.528 Takte beginnen erst beim Eintritt in drain(). Die [drei offenen Rückschritte der Fahrt join1](solo_block_stop_intervals.md) liegen innerhalb des berechneten Bereichs. Eine mechanische Toleranz und ein gemeinsamer Zeitnachweis für alle Betriebsarten bleiben offen.

## Rechnung über beliebige Teilstücke

Betrachte eine Richtung und die offene Bilanz p in dieser Richtung. Eine zusammenhängende Folge mit p ≥ 2 beginnt durch eine Veröffentlichung aus einem Zustand mit p ≤ 1. Ein Puls vermindert den Betrag, ein Richtungswechsel allein ändert ihn nicht. Bis zum betrachteten Ereignis heben sich die inneren Änderungen des Vorhalts auf. Übrig bleiben die orientierte Grundsumme einschließlich ECMP und die orientierte Differenz der Vorhalte. Sei A eine obere Grenze für diese Summe. Nach mindestens t Takten gilt einschließlich möglicher Gleichzeitigkeit mit einer Veröffentlichung

    p ≤ 1 + A − max(0, ceil((t − F) / B)).

Ein genau jetzt fälliger Puls ist dabei noch nicht abgezogen. An einem Ereignis, für das die rechte Seite mindestens zwei ist, kann die Folge ohne weitere Buchung höchstens bis F + (A − 1) B ab ihrem Beginn andauern. Für das tatsächliche letzte Ereignis der Folge gilt dieselbe Rechnung. Zwischen Ereignissen erhöht sich der Betrag nicht.

Die Indizes i und j zählen bereits ausgeführte X-Schritte bei der ersten und letzten betrachteten Veröffentlichung. Der Prüfer behandelt alle 20.438.421 Paare mit 0 ≤ i ≤ j ≤ 6.392. Für jeden Abstand d = j − i werden die drei ungünstigsten Größen getrennt über alle Startlagen gewählt.

- Vorwärts zählen alle Grundbuchungen in [i,j] und je Fenster höchstens der aufgerundete Zusatz aus ihrer Anzahl mal Maximalverhältnis. Bei Gegenrichtung werden nur die sicher enthaltenen Grundbuchungen in (i,j) abgezogen.
- Für die Dauer zählen ausschließlich die vollständigen Abstände von Xₖ zu Xₖ₊₁ mit i < k < j, sofern bei k kein G1 endet. Ihre Mindestanzahl sei m.
- An einem Ende ist der Vorhalt h bekannt, für die Vorwärtsrichtung vor der ersten Änderung, rückwärts nach der letzten. Für alle h von 0 bis 34 gilt wegen der Abrundung mit Faktor mindestens 147 die Schranke Eₕ = ceil((h + 1) × 65.536 / 147)² − 1. Beim Aufbau rundet trackLead ab. Beim Abbau kann es aufrunden, ohne den bisherigen Vorhalt zu überschreiten. Damit bleibt die Obergrenze 34 ab dem ausgeglichenen Start erhalten.

Die beiden verwendeten Vorhalte liegen höchstens d + 1 Schritte auseinander, weil der vorherige Vorhalt noch zu Xᵢ₋₁ gehören kann. In Entfernung k vom Ende mit h gilt Vₖ = min(14.939, floor(sqrt(Eₕ + k D))). Die orientierte Differenz ist also höchstens min(34, ceil(152 V_d₊₁ / 65.536)) − h. Ohne Kopplung genügen V = 14.939 und h = 0 sowie der Deckel 34.

Für einen inneren Schritt in Entfernung k sind beide Raten des Zeitnenners höchstens Vₖ. Auch der Nenner des Dreiecks aus dem Stand bleibt unter 2 Vₖ. Die Mindestdauer beträgt deshalb ceil(16.000.000 / Vₖ) plus den jeweils zugelassenen Beitrag des nächsten Eintritts. Zur unteren Zeitschranke zählen nur die m kürzesten dieser Abstände, also die letzten m aus k = 1 bis d + 1. Für die Entleerung steht das rechte Ende fest. Der Prüfer setzt dort E und Vorhalt exakt null, zählt die tatsächlich verbleibenden Grundbuchungen und berechnet die Mindestzeiten von hinten.

## Übergaben zwischen zwei G1

Bei gleicher Schrittbasis und ohne Wechsel der Energie ergibt sich D = 2 × 228.570 aus dem X-Beschleunigungslimit. Zusätzliche Aufrufe mit Rate null am stationären Übergang ändern nichts. Für eine Projektion über continuationRate rechnet der Prüfer alternativ mit D = 480.000. Dafür müssen die beiden Nennraten aus derselben positiven Übergangsgeschwindigkeit stammen, die höchstens so groß ist wie beide Vollgeschwindigkeiten. Auf jeder Seite muss die verwendete Länge relativ zur Schrittzahl mal gemeinsamer X-Schrittweite zwischen 0,999999 und 1,000368 liegen. Diese Zeile setzt normale binary32-Operationen ohne Unterlauf sowie je X-Schritt höchstens eine solche Projektion voraus.

Die Vollgeschwindigkeit entsteht aus Division und Multiplikation, die Projektion aus Kehrwert und zwei Multiplikationen. Mit relativem Fehler je Operation höchstens 2⁻²³ ist das Verhältnis der beiden ungerundeten Projektionen kleiner als 1,0004. Die Sättigung bei vMax überspringt keinen ganzen Wert. In jedem benachbarten Paar hat mindestens ein G1 höchstens 31 X-Schritte. Die Hüllkurve aus dem Stand begrenzt dessen Nennrate auf floor(sqrt(31 × 457.140)) = 3.764. Die abgerundeten Nennraten unterscheiden sich daher höchstens um zwei.

Bei erreichter Rate r zwischen null und alter Nennrate a liefert die Übergabe an b die Rate floor(br/a). Die Differenz zu r beträgt höchstens zwei. Mit der verlorenen Wurzelfraktion sind es weniger als drei und die Summe der beiden Wurzeln bleibt unter 2 × 3.767. Einschließlich der gewöhnlichen Änderung bleibt die Energiedifferenz unter 457.140 + 6 × 3.767 < 480.000. Ein beliebiger Sprung oder eine andere Geometrie ist dadurch nicht abgedeckt.

## Wiederholung

Wie bei [solo_booking.py](solo_booking.md) den sauberen Stand 1b16d032 und das Arduino-Archiv #2995 verwenden. Python 3.11 mit aktiven Assertions, NetworkX 3.4.2 und NumPy. Die vier Verzeichnisse für den [Gegencheck](solo_block_service_test.py) sind die [früheren und vollständigen Fahrten](solo_block_stop_intervals.md#wiederholung). Die allgemeine Rechnung läuft auch ohne diese Fahrten.

```sh
python3 -B "$R/solo_block_service.py" "$CURRENT" "$ARDUINO"
python3 -B "$R/solo_block_service_test.py" "$BLOCK_ROOT" "$GAP_ROOT" "$SUPPLY_ROOT" "$p"
```

Der Gegencheck zählt auf 2.730 kurzen Wegen alle 70.390 Indexpaarungen direkt und prüft die Ränder der Vorhalt- und Übergaberechnung an 89.271 bzw. 75.296 Punkten. Er kontrolliert die Buchungsorte, Energien und inneren X-Abstände für 163.924 Ereignisse in 23 F5880-Fahrten. Die Daten bestätigen diese Beispiele. Die Dienstbedingungen bleiben Voraussetzungen. `releaseProof=False`.
