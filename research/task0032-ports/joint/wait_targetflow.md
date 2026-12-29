# X44 · Wann die zweite Linie das Z-Ziel −322 erhalten kann

**Zwei reguläre Veröffentlichungen mit einem Sense-Dienst dazwischen
schließen die drei späten Wechsel aus**, wenn beide Rechnungen nach
Aktivierung der ersten Linie und vor dem letzten pulsfreien
Zwischenvergleich der zweiten Linie liegen. Bei durchgehend bedientem
Kompensationstakt bleiben dafür unter den unten genannten Bedingungen
mindestens **479.297 Takte**. Auch ein alter Löschauftrag und ein
SenseOffset bis 300 µm sind dabei erfasst.

Bei absichtlich verzögerter zweiter Veröffentlichung erzeugen die vier
Programme die Zielwechsel und alle drei [Z-Alter](wait_age.md). Der
[Prüfer](wait_targetflow.py) führt dazu den regulären DMS-Dienst und
die ganze Neuberechnung aus. Die Zeiten der Aufrufe gibt er vor.
Die [V2-Referenzfahrt](wait_job.md) mit nominalem Z = 256 und ohne
tieferes Modellniveau hat eine eigene, engere Grenze.

## Wer den Offset löschen kann

Beide [Linien](wait_singleline.md) sind gewöhnliche positive X/E-Züge
mit je einem Schritt, ohne Z-Bewegung und mit `FLAG_JOIN_FIRST_LAYER`.
Bei 1.280 Schritten/mm kann bereits die erste Aktivierung das ausgeführte
Minimum von 1.050 auf 1.000 senken. `FirstModelLayer::activate` verlangt
eine Bewegung in X oder Y. Die Wahl von E zur Primärachse sperrt erst
`continuesAtMinimum` und damit neues Lernen. Die zweite Aktivierung
bei gleicher Höhe kann kein weiteres `Lower` anfordern.

Ein früher aktivierter geeigneter Modellzug bei 640 würde das neue
`Lower` ausschließen. Der Ausblendstart 640 allein belegt einen solchen
Zug jedoch nicht. `PrintLayers::recordPlannedMove` kann eine vorgemerkte
Absenkung auf 640 bereits durch positive reine E-Bewegung bestätigen.
Ein weiterer Z-Zug und positive reine E-Bewegung bei 1.000 ermöglichen
die Folge 640 → 1.000, ohne das ausgeführte Modellminimum zu verändern.
Die Vorgeschichte bis zu einem hohen erlernten Offset bleibt offen.

`beginSenseOffsetService` übernimmt außerhalb einer Offsetbearbeitung
den noch offenen Löschauftrag. Der Wert wird vor der Temperaturprüfung
des Sense-Dienstes gelöscht. Erst die [folgende Veröffentlichung](wait_publish.md)
koppelt den neuen Offset mit dem Z-Ziel und dem ECMP-Verhältnis.

## Die Grenze aus der ersten E-Buchung

Für das [gemessene Profil](wait_mesh.md) sei D die Höhendifferenz
und d die örtliche Tiefe. Das Verhältnis ist höchstens d/(20D), weil
die Überlappung beim Schichtwechsel höchstens der ganzen Schichthöhe
entspricht. Bei D = 0 gibt es keine positive Korrektur. Für d < D
liegt der größte mögliche Quotient bei 65.534/(20 × 65.535).
Mit je einem relativen Fehler bis 2⁻²³ für beide Umwandlungen nach
binary32 und die Division sind das auf dem Raster von 2⁻²³ nach
Rundung höchstens **419.424**. Die Multiplikation mit 2²³ ist exakt.
Die für die erste Buchung geforderten **419.430** setzen also d = D
voraus. Das gilt auch bei Ausblendung über eine Schichtgrenze.

Bei nominalem Z = 1.000 und Ausblendstart 1 bis 1.280 schwächt die
Ausblendung jede Tiefe um höchstens ⌈999/20⌉ = 50 Schritte ab.
Im Übergang sind es aufgerundet d × (1.000 − Start)/(20D). Oberhalb
des Endes ist bereits D ≤ 49. Am tiefsten Punkt kann somit die Form
gegenüber **jeder** späteren XY-Position höchstens um 50 Schritte
fallen. Bei gleichem Ausblendstart entfällt selbst dieser Abfall.

Falls Ziel und Verhältnis bei der ersten E-Buchung aus derselben
Veröffentlichung bei Z = 1.000 stammen, gilt damit auch bei beliebig
verspäteter Löschung die folgende notwendige Untergrenze. Ein Abbau
von s µm bringt mit beiden Rundungsfehlern höchstens ⌊1,28 s + 1⌋
Schritte. Ein **tatsächlicher Altwert bis 180 µm** erlaubt insgesamt
höchstens 281 Schritte. Ein nachträglich gesenktes Limit genügt nicht.

| Vorheriges Ziel | Abfall bis −322 | Mindestens bei variablem Ausblendstart | Mindestens bei festem Ausblendstart |
|---:|---:|---:|---:|
| +5 | 327 | 216 µm | 255 µm |
| +4 | 326 | 215 µm | 254 µm |
| +1 | 323 | 213 µm | 252 µm |

## Warum zwei Veröffentlichungen genügen

Beide Rechnungen nehmen ihre XYZ-Probe erst nach der ersten Aktivierung.
Der Sense-Dienst übernimmt zwischen den Rechnungen den Löschauftrag,
sofern vorhanden. Bis zum produktiven Ende der zweiten Linie bleibt
der Offset danach gleich. Es gelten durchgehende Freigabe, gültiges
festes Profil, feste Kalibrierung, Referenz und manuelle Werte,
ein serieller Vordergrund ohne fremde Schreiber sowie die Bewegungs-
und E-Bedingungen aus der Altersprüfung. Kein Reset, Homing, Druckende,
Pause, Direktzug, Scan, Fehler, Schrittverlust oder Überlauf.

* Liegt die zweite Probe noch **vor** der ersten X-Flanke, ist bereits
  die erste Veröffentlichung vollständig. Das Verhältnis für die
  erste E-Buchung stammt aus einer Rechnung am selben XY. Auch wenn
  der produktive Timer1 die zweite Rechnung unterbricht, ist diese
  Position daher ein tiefster Punkt.
* Liegt die zweite Probe **nach** der X-Flanke, verbleibt bis zum
  späten Wechsel genau diese XY-Position. Die Ausblendung kann die
  Form auch hier nur um bis zu 50 Schritte verschieben.

Damit liegt das zweite Ziel bei einem späteren Ziel −322 bereits bei
höchstens −272. Dasselbe gilt für jede weitere Veröffentlichung davor.
Ohne vorangegangene Z-Flanke ist noch +1, +4 oder +5 angewendet.
Spätestens der letzte vermeintlich pulsfreie Zwischenvergleich muss
also nach unten pulsen. Vorausgesetzt sind ein bereiter Z-Motor,
freier Weg, reguläre Zwischenaufrufe und mindestens 51.017 Takte
Gutschrift bei der Probe ohne schwebenden Vergleich. Der Prüfer
kontrolliert diese Gutschrift schon vor dem Vergleich.

Für eine ausreichende Zeitgrenze endet die erste Aktivierung spätestens
nach 32.769 Takten. Timer0 COMPB läuft warm im Abstand 4.096, ohne
verpasste Treffer und mit höchstens einer Periode Verzögerung bis zur
Meldung. Die nächsten zwei frischen Kompensationsmeldungen werden je
vor der folgenden Meldung im regulären Vordergrund verarbeitet, mit
Sense-Dienst zwischen den Veröffentlichungen. Die dritte Meldung ist
spätestens nach 63 + 62 + 63 Perioden zuzüglich Verzögerung da.
Damit reichen ab dem ersten Aktivierungsvergleich höchstens
32.769 + 189 × 4.096 = **806.913** Takte. Das einzelne Tick-Bit kann
Meldungen zusammenfassen. Diese Bedienbedingung ist gesondert zu prüfen.

| Flanken | Letzter pulsfreier Vergleich der zweiten Linie | Frühestens ab erstem Aktivierungsvergleich | Alter bei 17 in der späten Gegenprobe |
|---:|---:|---:|---:|
| 5 | 16 | 1.286.210 | 36.007 |
| 4 | 17 | 1.318.979 | 38.994 |
| 1 | 21 | 1.450.055 | 48.012 |

Für die Untergrenze zählen die 761.906 Takte der ersten Linie und die
angegebenen Perioden zu 32.769 der zweiten. Der Übergang erhält
vorsorglich null Takte.

## Gegenproben und Wiederholung

Pro Programm laufen drei Fälle mit je fünf Varianten. Das vorbereitete
2×2-Gitter hat bei 10 und 30 mm in beiden Achsen eine Tiefe von 340
am ersten Eckpunkt und sonst null. X = 1.000 und X = 1.001, Y = 0
liegen beide vor der ersten Stützstelle. Vor und nach der ersten
Aktivierung berechnet das Programm das alte Ziel in je 3.755 eigenen
Takten. Bei 255 µm mit Referenz 20/128 µm dauert der DMS-Dienst mit
Löschung 2.075 Takte, bei 255 oder 252 µm mit Referenz null jeweils
1.578. Die nächste Neuberechnung benötigt 3.770. Die gemessenen
DMS-Zeiten gelten für den vorbereiteten Dienst ohne Lernfreigabe.

* Die späte Veröffentlichung nach dem letzten pulsfreien Vergleich
  ergibt die drei Alterswerte, bei leer werdender Queue und altem
  OCR0A-Abstand zehn. Ein bereits anstehender Auftrag bei Minimum
  1.000 ergibt dieselben Werte.
* Bei früher Übergabe wird schon im dritten Zwischenaufruf der
  ersten Linie gepulst. Bei Übergabe genau einen Aufruf vor der späten
  Variante fällt die Flanke bereits in Vergleich 16, 17 bzw. 21.
* Bei gleichem Minimum ohne Altauftrag bleiben Ziel und Istwert gleich.

Vorbereitet bleiben unter anderem Modellmarkierung, Planerzustand,
Profil, Offset, ECMP-Rest und Eintrittsphasen. Die Aufrufe bilden keine
durchgehende CPU-Zeitachse mit Scheduler, UART und Heizregler.
Die [Quellen und vier Archive](../solo_auto.md#wiederholen) erhält
`joint/wait_targetflow.py` in der Reihenfolge Quelle, Arduino #2995,
Native #1431, Arduino #3000, Native #1436, mit aktiven Assertions.
Die [Tests](wait_targetflow_test.py) prüfen alle positiven 16-Bit-Reliefs,
Schichtgrenzen, Offsets, Reihenfolgen und Zeitgrenzen. An 5.796
abgerufenen Befehlsadressen stimmen die Programme überein.
SHA-256 der sortierten JSON-Zeile mit LF ist
`39b9b4ed7bead9bf7dbec1e504c836b450a8d4f477d8b33b67f66f96f44b8f1d`.

`conditional=True`, `preparedProfile=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
