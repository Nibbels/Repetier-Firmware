# H1 · Wann der letzte E-Schritt ohne Entleerung folgt

**Bei ausreichendem Vorhalt in der Schlussrampe genügen ab der
Freigabe auf null höchstens 25.193 CPU-Takte (1,575 ms bei 16 MHz)
bis zur letzten steigenden E-Flanke.** Das gilt auch, wenn M400 noch
auf die letzte Z-Korrektur wartet. Der Nachweis schließt den
[gehaltenen Einzelschritt](release.md) am Ende der drei neutralen
F5880-Profile unter der unten angegebenen Ratenbedingung aus.

| Profil | Letzter G1 mit X, E und Q16-Faktor | Saldo bei Freigabe | Takte bei I = 36 | Takte bei I = 40 |
|---|---|---:|---:|---:|
| Kurz | 31, 3, 147 | −3 bis 0 | 24.681 | 25.193 |
| Gemischt | 7, 1, 150 | −3 bis 0 | 24.681 | 25.193 |
| 80 mm | 12.191, 896, 96 | −2 bis 0 | 18.015 | 18.271 |

Der [Prüfer](tail.py) verwendet die [Geometrien](../solo_e_inputs.md)
bei neutralem Fluss und Advance 20 ms auf Arduino #2995. Es gelten
die [Bedingungen am stehenden X-Ende](terminal.md), insbesondere
intakte Zeitanker, durchgehender Dienst, vorwärts gebuchte Grundmenge
einschließlich ECMP, durchgehend derselbe Besitzer und kein Reset.
Das E-Intervall I bleibt fest in 36 bis 40. Die Last- und Pfadgrenze
von 19.551 Takten bis zum Abschluss der Vorhaltänderung gilt für
jede hier verwendete innere Veröffentlichung der letzten Linie.
Der Nullpunkt ist der Beginn des SEI bei `0x31318` nach dem Setzen des Vorhalts
auf null. Bis dahin keine Entleerung, danach kein neuer Auftrag.

## Welche Raten genügen

d zählt die nach einer X-Flanke noch verbleibenden Schritte der letzten
Linie. Entscheidend ist die **erreichte ganzzahlige Rate** v beim
zugehörigen Aufruf von `updateAdvanceSteps`. Sie muss die mittlere
Spalte während der angegebenen Folge erfüllen. Zwischen den
Zeilen eines Auftrags gibt es dafür keine Bedingung.

| Profil | Mindestrate in X/s | d absteigend | Alternativ Zielrate für den Weg |
|---|---:|---:|---:|
| Kurz | 892 | 5 bis 2 | 7 → 2 |
| Gemischt | 874 | 5 bis 2 | 7 → 2 |
| 80 mm | 1.366 | 10 bis 5 | 15 → 5 |

Die Mindestrate ergibt mindestens zwei ganze Schritte Vorhalt h,
denn v × Faktor ≥ 2 × 65.536. Die letzte Spalte ist eine hinreichende
Alternative für die reguläre, nicht abgeflachte Schlussrampe mit
Ausstiegsenergie null und G = 457.140 Energieänderung je X.
Die Grenze gilt dort für `targetRate` nach allen Begrenzungen und
der Intervallskalierung. Die Angabe 7 → 2 umfasst fünf Schritte.

Ab n verbleibenden Schritten ist die Energie bei d mindestens
min(V², (n − d) G, d G), wenn jede Zielrate bis d mindestens V ist.
Der Startwert null genügt. Pro Schritt kann die Beschleunigung die
Untergrenze um G anheben. Ziel und Bremsgrenze können sie nur auf
V² bzw. d G kürzen. Beim Eintritt in die Bremsrampe gilt die letzte
Grenze exakt und bleibt durch Subtraktion von G erhalten. Eine
Wiederverwendung der Periode auf dem Plateau belässt Ziel und Energie
gleich. Damit reichen für den Anstieg zwei bzw. fünf Schritte.
Die Rechnung benutzt keine positive Mindesteingangsrate.

## Den letzten Richtungswechsel eingrenzen

q ist die Grundmenge minus die vorzeichenbehafteten E-Flanken.
P = q + h ist der offene Saldo. Bei mindestens sieben X je
Grundbuchung gilt [q ≤ 5](interval.md). Die letzte Grundbuchung
steht in Slot ⌊(e − 1) N / e⌋ ab null, vor der zugehörigen X-Flanke.
Bei noch 6 X für kurz und gemischt bzw. 11 X für 80 mm ist sie
bereits erfolgt. Danach ändern nur Pulse das q.

Der Schnitt liegt unmittelbar **vor** der Veröffentlichung bei d = 1
bzw. 4. Vom Beginn der Ratenbedingung bis dorthin gilt h ≥ 2.
Sobald q ≤ −2, kann ein Puls q nicht mehr über −2 heben. Falls q
durchgehend mindestens −1 bleibt, ist P positiv. Es gibt dann nur
Vorwärtspulse. Der einzige nicht ausführbare Fall ist q = −1,
h = 2 bei rückwärtiger Richtung. Eine unbekannte Richtung scheidet
wegen des früheren Vorwärtspulses bei q < 0 aus.

Die Tabelle zählt verfügbare Takte bis zum Schnitt. F = 19.585 bis
zum ersten und B = 4.234 + 64 (I + 2) bis zum nächsten Puls gelten
auch für den letzten Einzelpuls in schon passender Richtung.

| Beginn der letzten durchgehend ausführbaren Folge | Kurz und gemischt | 80 mm | Für q ≤ −2 bei I = 40 nötig |
|---|---:|---:|---:|
| Spätestens an der X-Flanke bei d = 6 bzw. 11 | 68.620 | 62.334 | 7 Pulse, 61.117 |
| Spätestens ab der Veröffentlichung bei d = 5 bzw. 10, q ≤ 1 | 38.964 | 35.477 | 3 Pulse, 33.429 |
| Nach gehaltenem Vorwärtsschritt bei q = −1 | 27.786 | 35.477 | 1 Puls, 19.585 |

* Ist q bei der ersten Veröffentlichung mit h ≥ 2 noch mindestens
  zwei, muss dies schon seit der genannten X-Flanke gelten. Ein
  Rückpuls kann q höchstens auf null erhöhen. Damit genügt Zeile eins.
  Sonst beginnt die Rechnung bei q ≤ 1 nach Zeile zwei.
* Wird später ein Vorwärtsschritt gehalten, kann nur eine Anhebung
  auf h ≥ 3 ihn wieder ausführbar machen. `trackLead` rundet nur bei
  fallendem Vorhalt auf. Der ganzzahlige Anteil selbst muss also drei
  erreichen. Wegen v ≤ ⌊√(d G)⌋ ist das letztmals bei d = 4 bzw. 10
  möglich. Zeile drei erfasst die letzte solche Aktivierung.
* Für jeden vollständigen Abstand von d nach d − 1 zählen mindestens
  ⌈32.000.000 / (⌊√(d G)⌋ + ⌊√((d − 1) G)⌋)⌉ Takte. Für Zeilen
  zwei und drei gehen davon 19.551 Takte bis zur Veröffentlichung
  ab. Die kleinste Reserve beträgt 1.217 Takte. Ein Puls genau an
  der rechten Grenze wird nicht angerechnet.

Damit bleibt am Schnitt q ≤ −2 oder q = −1 mit DIR rückwärts.
Ab dem Schnitt ist der ganzzahlige Zielanteil höchstens eins.
Bei q ≤ −2 kann selbst Aufrunden auf h = 2 keinen positiven Bedarf
erzeugen. Für q = −1 oder 0 ist Aufrunden auf zwei ausgeschlossen.
Es würde altes h ≥ 2 bei gleichzeitig q + h ≤ 0 voraussetzen.
Bei DIR rückwärts kann daher kein Wechsel auf vorwärts entstehen.
Ein Rückpuls, der q auf −1 oder 0 hebt, hinterlässt DIR rückwärts.
Die Eigenschaft bleibt bis zur Freigabe erhalten.

Die [Rückwärtsrechnung](terminal.md) liefert mit den größten Faktoren
152 bzw. 96 höchstens drei bzw. zwei Rückschritte. Bei einem
einzigen passt die Richtung bereits. Beim größten Rückstand und
unpassender Richtung startet die Uhr [frisch](release.md).
Für M als größten Betrag gilt somit 11.349 + (M − 1) B.

## Kontrolle anhand der X-Abstände

Für die [vier Kurzprofilfahrten](../solo_e_levels.md) prüft
`tail.py` die vier erreichten Raten ohne Zugriff auf die E-Flanken,
Vorhaltwerte oder einen Entleerungszeitpunkt. Die Eingaben sind durch
die Prüfsummen aus [wait_actual](../joint/wait_actual.py) gebunden.
Die Fahrten enthalten jeweils 9.174 X-Flanken. M400 beginnt vor der
letzten davon. Für einen Abstand A von d nach d − 1 liefert der
[Zeitanker](../solo_booking_scope.md) die Untergrenze

    v(d) ≥ ⌈32.000.000 / A⌉ − ⌊√((d − 1) G)⌋.

Für d ≥ 2 ist auch der Ersatznenner eines einzelnen Schritts von
Ruhe zu Ruhe höchstens der abgezogene Term. Der Prüfer schreibt
weder den Zeitaufwand im Timer1 selbst noch eingeschobene Dienste
gut. Die Spuren prüfen so die zusätzliche Ratenbedingung. Die
gemeinsamen Dienst- und Lastannahmen bleiben erforderlich.

| d | Größter X-Abstand in Takten | Kleinste abgeleitete Rate in X/s |
|---:|---:|---:|
| 5 | 11.801 | 1.360 |
| 4 | 13.303 | 1.235 |
| 3 | 15.667 | 1.087 |
| 2 | 20.247 | 905 |

Der engste Fall ist die Pause von 500 ms mit 905 statt der
benötigten 892 Schritte/s. Die vier Prüfungen beziehen sich auf das
Kurzprofil. Für die anderen beiden Profile bleiben die Bedingungen
an die Rate separat nachzuweisen.

## Gegenproben und Wiederholung

Der Prüfer führt auf #2995 neun vorbereitete Rampen mit 87
Schritten aus. Für jede Endgeometrie testet er die Mindestrate,
einen Schritt/s darunter und 14.939. Er prüft die Energie, die
Wurzel und jede Periode. Daneben laufen 960 Vorhaltaufrufe und
vier vorbereitete Gegenproben. Bei einem Schritt/s unter der
jeweiligen Zweierschwelle erreicht eine Buchung mit einem Schritt
Vorhalt zwei Pulse vorwärts. Danach bleibt bei Freigabe ein
einzelner Rückschritt bis zur Entleerung stehen. Diese Aufrufe
haben keine gemeinsame Peripheriezeit und belegen keine vollständige
Fahrt mit der gewählten Rate.

Nach [Freigabe](release.md) und [Endrechnung](terminal.md) mit
denselben Eingaben ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest advance.tail_test
python3 -B advance/tail.py "$W/source" "$W/2995.zip" "$W/observe4"
```

Die [Tests](tail_test.py) variieren Zielraten und untersuchen die
möglichen Richtungswechsel und Pulszahlen bis zum Schnitt. Danach
erlauben sie beide Rundungen und alle Anschnitte der E-Dienste.
Ohne das letzte Argument entfällt der Vergleich mit den Fahrten.
SHA-256 der sortierten JSON-Zeile mit LF in diesem Fall
`0f8d28353a48c6b9bcf5032456c72ce830f1a6e755b32f0ede85f84d69f8c9ef`.
Mit den vier Fahrten lautet die Prüfsumme
`74f7c6f67adfa70b62d126141f74e6d3967c88c7292a027f308df9636f9a2c46`.
Die Zeit bis zum Eintritt in `drain()` selbst bleibt offen. Bei
anderen Mengen oder kleineren Raten gilt weiterhin die bedingte
[Rechnung für den gehaltenen Schritt](release.md). Keine
mechanische Bewertung oder Hardwarefreigabe. `releaseProof=False`.
