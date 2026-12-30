# H1 · Eine fehlende Vorwärtsflanke bei fortgesetztem Profil

**Spätestens 19.585 CPU-Takte nach der nächsten positiven Grundbuchung
ist die zuvor um einen Schritt verfehlte Grundmenge gedeckt.** Über
die drei fortgesetzten F5880-Profile sind es ab der ursprünglichen
Buchung höchstens 1.603 weitere X-Flanken. Die Zeit bis zur nächsten
Buchung bleibt ohne Nachschub oder Entleerung offen.

## Wann die Sperre endet

Es gelten alle Voraussetzungen der [Buchungsrechnung](bookings.md) auf
Arduino #2995, insbesondere ununterbrochener Besitz ab ausgeglichener
Bilanz, Advance, festes I von 36 bis 40, intakte Uhren und regulärer
Dienst. Die Grundmenge b einschließlich ECMP steigt ausschließlich
vorwärts. Vorhalt l ist nichtnegativ. M zählt die vorzeichenbehafteten
Nettoflanken. Nach der unteilbaren Buchung sei q = b − M = 1.

* Solange diese alte Schwelle fehlt, bleibt der offene Auftrag q + l
  positiv. Ein Rückpuls ist unmöglich. Ein Vorwärtspuls würde die
  Schwelle bereits erreichen. Veränderte Vorhalte lassen q unverändert.
* Fehlt die Schwelle bei der nächsten Grundbuchung noch, erhöht sich q
  um mindestens eins auf mindestens zwei. Bis zur ersten Vorwärtsflanke
  bleibt der Auftrag damit auch bei vollständiger Vorhaltrücknahme
  bedienbar. Für diese Flanke gilt die [erste Dienstfrist](interval.md)
  von 19.585 Takten einschließlich möglichem DIR-Wechsel und altem Rest.
* Sobald die alte Grundmenge erreicht ist, kann M nicht wieder darunter
  sinken. Das neue Ziel b + l bleibt mindestens so groß wie die alte
  Grundmenge, und jeder Puls geht um genau einen Schritt zum aktuellen
  Ziel.

Das gilt ab einer fehlenden Flanke der **Grundmenge**. Ein offener
Einzelschritt kann auch nur den Vorhalt betreffen. Ein Rückstand von
−1 im offenen Auftrag darf durch eine neue Vorwärtsbuchung verschwinden,
ohne dass jemals ein Rückpuls erfolgt. Eine Rücknahme der Grundmenge,
ein Abbruch, eine Verwerfung oder ein fremder Schreiber verletzt die
Voraussetzungen. Die Aussage ordnet keinem einzelnen Impuls eine
bestimmte Materialportion zu.

## Abstand zur nächsten Grundbuchung

Der [Prüfer](singleton.py) berechnet für alle 513 Zielpaare die kleinste
binary32-Anforderung w bei 33 % M221 und 30 % DigitFlow und zieht
2⁻²⁴ für die Addition des Schrittrests ab. Sei u diese Untergrenze.
Mit eingehendem und ausgehendem Schritt-Rest r und r′ gilt für die
ganze E-Zahl einer Linie e ≥ u + r − r′. Beide Reste liegen in
[−0,5, 0,5). Damit gilt e ≥ ⌊u⌋. Auf einer zusammenhängenden Folge
von Linien ohne E-Grundbuchung muss Σu < 1 gelten.

Die j-te Buchung auf einer produktiven Linie mit N X liegt im Slot
⌊jN/e⌋ ab null. Bis zur nächsten Buchung oder bis zum Ende dieser
Linie fallen höchstens ⌈N / max(1, ⌊u⌋)⌉ X-Flanken an. Der Prüfer
addiert die X-Zahlen der folgenden Linien, solange deren Summe der u
kleiner als eins bleibt. Die erste Buchung der nächsten produktiven
Linie liegt in Slot null vor ihrer ersten X-Flanke. Jedes ganze
Profil erzwingt mindestens eine Buchung. Daher genügen die neun
Kombinationen aus laufendem und folgendem Profil.

| Beginn der Lücke | Danach kurz | Danach gemischt | Danach 80 mm |
|---|---:|---:|---:|
| Kurz | 1.464 | 1.463 | 1.463 |
| Gemischt | 1.463 | 151 | 151 |
| 80 mm | 1.572 | 139 | 139 |

Die Tabelle umfasst auch Abstände ganz im ersten Profil. Das größte
Ergebnis setzt höchstens 139 X-Flanken vom Ende der 80-mm-Linie und
danach die 1.402 und 31 X-Flanken der ersten beiden kurzen G1 an.
Es ist eine Obergrenze. Die jeweils ungünstigsten Reste müssen nicht
zusammen auftreten.

Für die anschließenden 19.585 Takte zählen höchstens zwei angeschnittene
Timer1-Aufrufe und ⌊19.585 / 672⌋ ganze Aufrufe mit X-Flanke. Die
[Untergrenze von 672](bookings.md) gilt auch ohne E. So folgt
1.572 + 31 = 1.603. Bei passender Richtung oder mindestens zwei
fehlenden Flanken reichen bereits 2 + ⌊88.805 / 672⌋ = 134.
Die Weggrenzen zählen Flanken einschließlich Richtungswechsel.
Sie sind keine Bewertung der Druckqualität und setzen für die
vollständige Deckung das tatsächliche Fortsetzen des Profils voraus.

## Nachprüfung

Nach der Buchungsprüfung mit aktiven Assertions und denselben
Abhängigkeiten läuft `advance/singleton.py` mit dem unveränderten
Arduino-ZIP #2995 als einzigem Argument. Für die Funktionsprobe
dient der verknüpfte Ablauf von `0x2d42c` bis `0x2d352` und COMPA.
448 vorbereitete Folgen und 1.040 COMPA-Aufrufe prüfen den zunächst
gehaltenen Schritt, erneute Freigabe mit oder ohne ECMP-Übertrag,
Rücknahme des Vorhalts sowie alte Vergleichsziele und Wartezeiten.
Die Uhr läuft zwischen den Aufrufen nicht weiter. Die Zeitgrenze
kommt aus der Dienstrechnung. Die [vier Tests](singleton_test.py)
vergleichen unter anderem die Slotfolgen aller neun Profilübergänge
bei drei Anfangsresten und drei Flussfolgen.
