# Solo · Vollständige X-Rampe mit und ohne Extrusion

**Bei 98 mm/s Sollvorschub erreicht die simulierte Fahrt mit Extrusion im gleichförmigen Abschnitt 58,45 mm/s.** Ohne E sind es 64,38 mm/s. Die beiden E-Fahrten brauchen schon für Timer1 allein mehr CPU-Takte, als für die gewünschte Folge der X-Flanken verfügbar sind. Der Vergleich erfasst Kaltstart, Druckvorlauf, alle Beschleunigungs-, Konstantfahrt- und Bremsintervalle, den Segmentwechsel und die Entleerung auf dem unveränderten Arduino-Abbild #2995 des RF2000-X44.

## Reproduktion

Die [Eingaben der durchgehenden Druckfahrt](solo_endpoint_flow.md#wiederholung) einschließlich der vorbereiteten Dateien in `$out/app` und der Prüfung von #2995 weiterverwenden. Der Prüfer verwendet die [E-Zeitannahmen](solo_e_levels.md#wiederholung) aus dem zugehörigen Buchungsbericht. Die drei Simulationen liefen mit PyPy 3.11, die Auswertung mit CPython 3.12 und NetworkX 3.4.2. Assertions eingeschaltet lassen. Für jede Simulation eine neue Ausgabedatei verwenden.

```sh
set -eu
mkdir -p "$out/ramp"
python3 -B "$R/solo_booking.py" "$CURRENT" "$ARDUINO" >"$out/ramp/booking.json"
for name in dry wet split
do
    pypy3 -B "$R/solo_ramp.py" "$name" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$out/app" "$ARDUINO" "$out/ramp/$name.json"
done
python3 -B "$R/solo_ramp_check.py" "$ARDUINO" "$out/ramp/booking.json" "$out/ramp"
python3 -B "$R/solo_ramp_floor.py" "$CURRENT" "$ARDUINO" "$out/ramp"
```

Der [Beobachter](solo_ramp.py) protokolliert die Register vor und nach den Helferaufrufen sowie an der Übergabe der Periode. Er verändert den Code des Prüflings nicht. Der [Prüfer](solo_ramp_check.py) bindet das Archiv und die Befehlsadressen. Er verwirft elf veränderte Spuren mit Fehlern in Argumenten und Ergebnissen, Interruptzuordnung, UART, Achsen- und Extruderbilanz, Zeitrastern oder Flanken. Die vier [bisherigen E-Prüfungen](solo_e_check.py) und deren Gegenproben liefern mit den gemeinsam verwendeten Funktionen dieselben Ergebnisse.

## Gleicher Sollweg

Die drei Starts verwenden X44 Auto, Vulcano, denselben synthetischen Messverlauf und ein gültiges BedMesh. Nach Referenzfahrt und Anfahrt zu X9,4 bei Z0,2 folgen fünf V2-Pakete. F5880 ist der Sollvorschub.

| Fall | N15 | N16 | N17 bis N19 |
|---|---|---|---|
| dry | G1 X29.4 E0 | M105 | M400, M114, M104 S0 |
| wet | G1 X29.4 E0.8 | M105 | M400, M114, M104 S0 |
| split | G1 X19.4 E0.4 | G1 X29.4 E0.8 | M400, M114, M104 S0 |

Die 3.048 X-Anstiege liegen jeweils in unmittelbar aufeinanderfolgenden Timer1-Aufrufen, einer pro Aufruf. Fünf negative Z-Schritte führen von 256 auf 251. Die X-Position geht von 1.432 auf 4.480. Die drei Routen enthalten je nach N16 unterschiedlich viele UART-Bytes. Bei jeder kommen alle Bytes an. Das größte Alter beim Registerlesen liegt jeweils bei 948 Takten. Die Prüfung kontrolliert das durchgehende COMPB- und Überlaufraster, ADC-Veröffentlichungen, Ein- und Ausgänge des Extruders, Befehlsgrenzen und leere Warteschlangen am Ende.

Für den gemessenen Punkt ergibt die ganzzahlige Referenzrechnung an Grenze k von 0 bis 3.048 die Rate

```text
v(k) = min(14939, floor(sqrt(457140 × min(k, 3048 − k))))
P(k) = ceil(32000000 / (v(k) + v(k+1)))      für k = 0 bis 3047
```

Die Konstanten sind die für diesen Fall rekonstruierten Profilwerte. An jeder neu berechneten Stelle stimmen der wirkliche Teiler, das Wurzelargument und das Ergebnis mit der jeweiligen Referenz überein. Alle 3.048 Perioden je Fahrt einschließlich der Wiederverwendungen sind identisch und summieren sich auf 4.312.912 Takte. Das gilt auch beim Übergang nach 1.524 Schritten. Der PC `0x2d9c0` ist sowohl Rückkehrstelle eines CALL als auch direktes Sprungziel des Wiederverwendungspfads. Die Unterscheidung erfolgt anhand des tatsächlich betretenen Aufrufs.

## Die Kosten der gesamten Rampe

Gemessen wird von der Auswahl des Aufrufs, der die erste Periode vorbereitet, bis einschließlich RETI des Aufrufs mit der letzten X-Flanke. Das sind 3.049 Timer1-Aufrufe. Die Eigenzeit schließt Eintritt und RETI ein und zieht alle eingeschobenen Interrupts ab. Zwischen Aufrufen kann weiterer Code laufen. Die letzte Spalte misst gesondert die Zeit über 3.047 tatsächliche Flankenabstände. Die erste geplante Periode liegt vor dem ersten X-Anstieg.

| Fahrt | Gesamtdauer | Timer1 eigen | Darin verschachtelte Dienste, separat | Erster bis letzter X-Anstieg |
|---|---:|---:|---:|---:|
| dry | 6.029.820 | 3.558.186 | 323.950 | 5.981.334 |
| wet | 6.535.848 | 4.231.090 | 427.559 | 6.486.958 |
| split | 6.530.816 | 4.230.635 | 424.010 | 6.481.927 |

Alle folgenden Zeiten sind ebenfalls CPU-Takte bei nominal 16 MHz. Die [Helfergrenzen](solo_math_pair.md) gelten für die dort definierten Ausschnitte. In den real ausgeführten Modellpfaden enthalten die C27- und C28-Zeiten den jeweiligen CALL. Die gemeinsame Zeile umfasst die Zwischenbefehle. Die letzte Zeile beginnt am Eintritt in `armQueuedEnergy` und enthält die Helfer, den Rücksprung zum Aufrufer und keinen aufrufenden CALL. Diese Zeilen dürfen nicht addiert werden.

| Eigenzeit je Aufruf | Anzahl dry / wet / split | Minimum | Maximum | Summe dry / wet / split |
|---|---:|---:|---:|---:|
| C27, Perioden | 979 / 979 / 980 | 65 | 120 | 70.265 / 70.265 / 70.330 |
| C28, Wurzeln | 976 je Fahrt | 176 | 324 | 189.612 je Fahrt |
| C28 mit anschließendem C27 | 976 je Fahrt | 253 | 456 | 271.385 je Fahrt |
| armQueuedEnergy | 979 / 979 / 980 | 350 | 895 | 557.379 / 557.379 / 544.543 |

## Wo die Sollzeit verloren geht

Zur Konstantfahrt zählen die 2.070 Intervalle, deren beide Randraten 14.939 sind. Eine gerundete Zeit von 1.072 Takten allein würde vier weitere Intervalle am Rand der Rampen einschließen. Der Messbereich beginnt beim X-Anstieg mit Index 488 und endet bei Index 2.558, jeweils ab null. Für die Geschwindigkeit wird die Zahl der Intervalle durch 152,38 Schritte/mm und die tatsächliche Dauer dividiert.

| Zeitanteil zwischen den X-Flanken | dry | wet | split |
|---|---:|---:|---:|
| 2.070 Sollperioden | 2.219.040 | 2.219.040 | 2.219.040 |
| Vom X-Anstieg bis zur nächsten Fälligkeit, abzüglich Sollperiode | 64.813 | 80.699 | 82.844 |
| Fälligkeit bis Auswahl von Timer1 | 10.939 | 38.925 | 34.407 |
| Eigene Takte ab Auswahl bis X-Anstieg | 956.340 | 1.241.494 | 1.241.494 |
| In diesen Vorlauf eingeschobene Dienste | 125.099 | 138.299 | 141.510 |
| Summe | 3.376.231 | 3.718.457 | 3.719.295 |
| Modellgeschwindigkeit in mm/s | 64,38 | 58,45 | 58,44 |
| Kleinster / größter X-Abstand in Takten | 1.563 / 2.195 | 1.691 / 2.418 | 1.691 / 3.807 |

Die vier letzten Zeitanteile vor der Summe werden für jedes einzelne Intervall berechnet. Keiner ist negativ. Der Vorlauf umfasst auch Vorbereitungen der Ausgänge. Die Differenz zur Sollzeit ist kein frei abziehbarer Betrag. Der Übergang zwischen den beiden Teilstrecken dauert bei split 3.807 statt 1.822 Takten bei wet. Der übrige konstante Abschnitt ist bei split um 1.147 Takte kürzer. Die Gesamtdifferenz von 838 Takten enthält auch die veränderten IRQ-Phasen und den unterschiedlichen N16. Sie lässt sich dem Segmentwechsel nicht isoliert zurechnen.

Für die **Prozessorbelegung** wird von der Auswahl des ersten bis unmittelbar vor die Auswahl des letzten zugehörigen Timer1 gemessen. Der Zählbereich enthält damit genau 2.070 ganze Aufrufe. Die Differenz zur X-Zeit entspricht dem letzten Vorlauf abzüglich des ersten. In der Zeile für andere Vektoren sind Verschachtelungen schon enthalten.

| Zeitanteil zwischen den Auswahlen | dry | wet | split |
|---|---:|---:|---:|
| Timer1 eigen | 2.114.853 | 2.565.477 | 2.577.513 |
| Andere Vektoren | 269.854 | 354.619 | 354.883 |
| Verbleibender Vordergrund | 991.191 | 798.231 | 787.033 |
| Summe | 3.375.898 | 3.718.327 | 3.719.429 |
| Letzter minus erster Vorlauf | +333 | +130 | −134 |

**Entscheidung zur Einzelbedienung.** Bei wet fehlen allein für die Eigenzeit von Timer1 346.437 Takte, bei split 358.473. Im konstanten Abschnitt gibt es nur einen bzw. zwei Aufrufe von `armQueuedEnergy` und keine Wurzelberechnung. Selbst das Streichen der beiden vollständigen Aufrufe zum gemessenen Höchstpreis würde das Defizit nicht decken. Ohne Extrusion liegt die Eigenzeit knapp unter dem Soll. Mit den bereits innerhalb von Timer1 eingeschobenen Diensten sind es aber 2.330.767 Takte.

Wenn man die Ausführungswege beibehält und nur die Zahl der Timer1-Aufrufe reduzieren will, muss zumindest ein Teil der Aufrufe mehrere Schritte vorbereiten oder ausgeben. Die Messung belegt keine hinreichende Gruppengröße. Eine andere Ausführung muss die tatsächlichen Flankenabstände einschließlich Z und E, Reaktionszeiten, Profilgrenzen, Abbruch und Wiederanlauf erneut belegen. Eine gröbere logische Aktualisierung auf dem Plateau allein lässt die wesentlichen Kosten bestehen. Es wurde keine Zeit vom Bewegungsanker abgezogen.

## Untergrenzen für den unveränderten Ausführungsweg

Die [Kontrolle der kürzesten Wege](solo_ramp_floor.py) bewertet jeden Befehl vorsichtig mit einem Takt, nur PUSH, POP, LD, LDD, LDS, ST, STD und STS mit zwei. Der Eintritt, das ausgewählte Ziel und verschachtelte Dienste bleiben unbezahlt. In den 38.254 Timer1-Zuständen braucht der Weg bis vor das Setzen des X-Ausgangs an `0x2d65e` damit mindestens 338 Takte. Für alle 2.070 betrachteten Intervalle liegt die nächste Fälligkeit frühestens eine volle Sollperiode nach dem vorigen X-Anstieg. Solange diese Ankerbedingung und der Weg zur Flanke bestehen bleiben, reichen 1.072 Takte als tatsächlicher Abstand schon wegen des Vorlaufs nicht aus.

Auch eine kürzere Wartezeit allein wäre unter den folgenden Bedingungen nicht ausreichend. Im COMPB-Graphen mit 17.013 Zuständen braucht jeder Weg bis vor RETI mindestens 206 Takte. Im gewünschten Zeitfenster von 2.219.040 Takten treten bei durchlaufendem Raster mindestens 541 COMPB-Flags auf. Unter der [Timer0-Bedingung](solo_timer_chunks.md) dürfen am Ende noch der letzte und sein Vorgänger unvollständig sein. Damit sind mindestens 539 COMPB innerhalb des Fensters vollständig zu bezahlen.

Wenn jeder der 2.070 Timer1-Aufrufe mindestens so viel Eigenzeit kostet wie der kürzeste tatsächlich beobachtete im gleichen Abschnitt, folgen für dry mindestens `2070 × 1021 + 539 × 206 = 2224504` Takte. Bei wet und split sind es mindestens `2070 × 1229 + 539 × 206 = 2655064`. Weitere Vektoren und Vordergrundarbeit fehlen in beiden Summen. Der Timer1-Mindestwert ist eine ausdrückliche Bedingung für die Hochrechnung. Die Graphgrenze von 338 Takten ist davon unabhängig.

## Physischer E-Ausgang im Modell

Beide E-Fahrten buchen genau 224 Basisschritte. Die Aufteilung bei 1.524 X-Schritten und 112 E-Schritten ändert keinen Buchungsindex. Die [Kontrolle des E-Eigentümers](solo_e_check.py) rekonstruiert aus den Zeitpunkten, Vorhaltargumenten und COMPA-Auswahlen den vollständigen Ablauf einschließlich Start, eventueller Übernahme des alten Ziels, Registerzugriffen, DIR, STEP und Entleerung.

| Größe | wet | split |
|---|---:|---:|
| Vorhalt maximal in Schritten | 21 | 21 |
| Ausgegebene Schritte vorwärts / rückwärts | 229 / 5 | 229 / 5 |
| Offener Saldo gemessen | −2 bis +2 | −2 bis +2 |
| Bedingte Grenze aus den Zielzeiten | −2 bis +3 | −2 bis +3 |
| Längste bis zur Flanke offene Forderung in Takten | 56.723 | 56.669 |
| Kleinster Abstand zwischen zwei E-Anstiegen | 2.559 | 2.559 |
| Kürzester DIR-Vorlauf | 2.806 | 2.808 |
| Letzter E-Anstieg nach dem letzten X-Anstieg | 963 | 962 |
| Letzter E-Anstieg vor M114 | 17.295 | 19.424 |

Die E-Fahrten haben jeweils 465 COMPA-Aufrufe und 229 Freigaben. Bei split wird einmal das alte Vergleichsziel beibehalten. M400 liegt bereits vor dem ersten X-Schritt zur Ausführung vor. Der letzte E-Anstieg folgt auf das Austragen der Bewegung und liegt vor dem ersten Entleerungsaufruf. Bis M114 ist auch der letzte COMPA-Aufruf beendet. Die [Zielzeitgrenze](solo_e_levels.md) bleibt an die geprüfte Folge der Sollwerte und Zeitpunkte, die dortige Dienstannahme und diese Geometrie gebunden. Die Simulation misst keine Materialförderung, Mechanik oder Druckqualität. `releaseProof=False`.
