# 0032 H1/F · Wenig Nachschub und DigitFlow auf RF2000-X44

**Entscheidung zu #2995.** Keine der drei Ersatzregeln übernehmen. Die Umkehr bei null und einem belegten Platz bleibt ein offener Fehler der Referenz. Der [Vorschlag für langsame Segmente](https://github.com/Nibbels/Repetier-Firmware/pull/117#issuecomment-7266028686) betrifft die Druckkorrektur. Sein stetiges Geschwindigkeitsziel ist als Entwurf brauchbar. Eine gerundete zusätzliche Q10-Grenze und eine Rückkopplung über die korrigierte E-Geometrie scheiden aus. Die Neutralzone bleibt vorerst außerhalb der Firmware. Für eine allgemeine Toleranz oder eine Hardwarefreigabe geben die Vergleiche nichts her.

## Größeres F bei gleicher Geometrie

Bei angeforderter Dauer t unter T = 250.000 Takten und q < 10 belegten Plätzen setzt `paceShortMove` die Dauer P = T − (T − t)·(q − 2)/(q + 1). Sonst gilt P = t. Die Steigungen bei q = 0, 1, 2 sind −2, −½ und 0. Bei acht X-Schritten sinkt die vorbereitete Obergrenze für F240, F600 und F3600 bei q = 0 von 387 über 219 auf 177 Schritte/s. Bei q = 1 sind es 474, 384 und 347. Bei q = 2 bleiben alle drei bei 512. Wer beim schnelleren Befehl die volle bisherige Nachfüllzeit erhalten will, muss bei einer monotonen Regel auch den langsameren Befehl mindestens so lange strecken.

Der Rechentest untersucht reine X-Segmente mit 2 bis 64 Schritten, 152,38 Schritten/mm, maximal 150 mm/s, M220 bei 100 %, ganzzahligem F von 1 bis 9.000 und ohne aktiven Nachschubdeckel. Das ergibt je Belegung 567.000 Werte und 566.937 benachbarte F-Paare. Verglichen werden getrennt der Rückgang des ganzzahligen `vMax` beim nächsthöheren F und die Abweichung von der rechnerischen Rate 16.000.000·N/P **vor** der Intervallquantisierung. Die Vorzeichen bestimmt der Vergleich der Produkte ohne Rundung in den Testwerten.

| q | F steigt, Rate fällt | Aufrundung | Abrundung | Größtes Plus in Schritten/s | Größtes Plus in % |
|---:|---:|---:|---:|---:|---:|
| 0 | 57.105 | 24.271 | 542.729 | 0,951 | 0,023831 |
| 1 | 39.630 | 56.177 | 510.823 | 0,956 | 0,023907 |
| 2 | 0 | 5.039 | 47.326 | 0,946 | 0,023614 |
| 3 | 0 | 137.828 | 429.172 | 1,637 | 0,031977 |
| 4 | 0 | 169.975 | 397.025 | 2,239 | 0,037356 |
| 5 | 0 | 197.041 | 369.959 | 2,862 | 0,041967 |
| 6 | 0 | 219.103 | 347.897 | 3,589 | 0,046710 |
| 7 | 0 | 237.350 | 329.650 | 4,319 | 0,051805 |
| 8 | 0 | 253.219 | 313.780 | 4,983 | 0,055340 |
| 9 | 0 | 266.147 | 300.852 | 5,656 | 0,058960 |
| 10 | 0 | 445.912 | 121.087 | 32,393 | 0,142252 |

Bei q = 8, 9 und 10 liegt jeweils ein exakter Treffer vor. Die Spaltenmaxima können aus unterschiedlichen Fällen stammen. Das größte relative Plus unter zehn Einträgen liegt bei 64 Schritten und F8889. Bei q = 10 ist die Zeitstreckung bereits aus. Gegenüber derselben quantisierten Anforderung mit gewöhnlicher Wurzel und ganz ohne Zeitstreckung ist die Rate in **keinem** der 6.237.000 Fälle höher.

## Warum die normale Geometriewurzel unter zehn Plätzen bleibt

`Motion.cpp` rechnet bei gewöhnlichen Hostbewegungen erst ab q = 10 mit `fastGeometryUpperRoot`. Verglichen mit der normalen Wurzel bei gleicher Zeitregel gibt es dadurch im Raster **null Erhöhungen**. Bei q = 10 wird die Rate 132.531-mal kleiner. Darunter sind die Rechenwege identisch.

Eine Kontrollrechnung setzt die obere Näherung versuchsweise schon bei kleiner Belegung ein. Die negative Steigung kann hier trotz des längeren Rechenwegs die Dauer verkürzen. Die Tabelle trennt die Zahl der höheren und niedrigeren Raten, das größte absolute Plus in X und auf der Bahn, das größte relative Plus und die größte Verkürzung der rechnerischen Periode ⌈16.000.000 / vMax⌉.

| q | Höher | Niedriger | Schritte/s mehr | mm/s mehr | Relatives Plus | Periodenverkürzung in Takten |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 24.141 | 11.246 | 3 | 0,019688 | 2,380952 % | 8.859 |
| 1 | 14.043 | 11.246 | 1 | 0,006563 | 1,176471 % | 2.189 |

Das relative Maximum entsteht jeweils bei zwei X-Schritten, F4336 mit 42 → 43 und F2168 mit 85 → 86 Schritten/s. Ab q = 2 gibt es selbst in dieser Gegenrechnung keine Erhöhung. Diese Zahlen beschreiben nominale Grenzen. Die reale Folge der STEP-Flanken, Übergänge, Beschleunigung und Bremsung bleiben separat zu prüfen.

## Nachschub mit gleichen Zeitvorgaben

Die [drei Varianten](pace_study.py) sind unverändert. `floor` verwendet bei geeigneten kurzen XY-Fahrten die längere Dauer aus t und 750.000 − 3.072·N bei q = 0 bzw. 375.000 − 768·N bei q = 1. `pair` lässt einen früheren Messbeginn bei zwei Einträgen zu. `both` kombiniert beides. Die 96 G1 beginnen ohne Vorlauf. Die Pause bezieht sich auf die letzte erfolgreiche Veröffentlichung. L20, 40 Plätze, E = X/16 als Wegänderung und 280 E-Schritte/mm gelten für alle vier Vergleiche.

Bei jeweils 30 X-Schritten, F5880, 12 ms Abstand und 64 ms zusätzlich nach je 16 G1 bleiben 2.880 X und 331 E netto gleich. Alle drei Varianten erzeugen einen vorzeitigen Leerlauf. Der größte Abstand zwischen X-Flanken nach der ersten Linie wächst trotz kürzerer Gesamtdauer.

| Variante | Erstes vMax | E rückwärts | Leerläufe | Innere Nullraten | Größte Lücke in Takten | Bewegung in Takten |
|---|---:|---:|---:|---:|---:|---:|
| Referenz | 700 | 28 | 0 | 7 | 48.338 | 26.617.031 |
| floor | 729 | 17 | 1 | 5 | 54.338 | 26.536.985 |
| pair | 700 | 13 | 1 | 4 | 102.338 | 26.348.551 |
| both | 729 | 17 | 1 | 5 | 132.338 | 26.450.671 |

- 38 X, F600, 20 ms und 150 ms zusätzlich nach je acht G1. Mit `floor` fällt die erste Grenze von 1.523 auf 960. Die Rückpulse steigen von 23 auf 86, die Leerläufe von eins auf fünf und die inneren Nullraten von neun auf 36.
- 16 X, F3600, 4 ms und 80 ms zusätzlich nach je zwei G1. Bei `floor` und `both` sinken die Leerläufe von fünf auf einen, die Bewegungszeit steigt von 77.587.914 auf 100.198.273 Takte. Bei 64 ms Zusatzpause bleiben null Leerläufe und sechs innere Nullraten erhalten.
- In den drei zeitgesteuerten Mischprofilen mit je 256 G1 bleiben die Schranken auf der ursprünglichen Hostkonfiguration verbindlich. Referenz und `floor` bestehen sie. Bei `pair` und `both` steigt `alternating` auf 31 Rückpulse bei erlaubten 29 und überschreitet 26.200.000 Takte. Bei `blocks` erreicht die längste Lücke 880.338 bzw. 886.338 Takte bei erlaubten 404.000.

Für die Solo-Projektion gelten ein Werkzeug, XY-Limit 150 mm/s, XY-Ruck 13 mm/s und 280 E-Schritte/mm. Die alte Kontrolle nutzt zwei Werkzeuge, 200 und 8 mm/s sowie bei Mischprofilen 256 E-Schritte/mm. Alle vier Anlaufprüfungen ergeben auf beiden Konfigurationen dieselben Werte. Die Mischprofile erhalten in beiden Fällen den nominellen Ansatz von 17,5 E-Schritten/mm X und zehn nur zur ersten Aufnahme gesetzte Platzhalter. Durch die Rundung des absoluten E-Ziels endet `alternating` auf Solo mit 731 statt 732 E-Schritten. Der separate Restvergleich bestätigt beide Bilanzen. Über alle 56 Läufe bleiben X und Netto-E innerhalb jeder Konfiguration zwischen den Varianten gleich. Die alte Zeitgrenze für `alternating` überschreitet bereits die Solo-Referenz mit 26.556.990 Takten. Bei `blocks` liegen 30 Rückpulse, fünf innere Nullraten und 22.015.576 Takte über den alten 28, vier und 22.000.000. Es gibt keine Übertragung dieser Grenzwerte als bestandene Solo-Qualifikation.

## Neutralbereich bei geringem Drucktempo

An der Bedienung nichts einschränken. `Commands.cpp` und `UiSettings.cpp` begrenzen M220 auf 25–500 % und M221 auf 33–300 %. `DigitCompensation.h` wählt bei einem Mengenwert A von 30 bis 100 % für das Tempo mindestens ⌈500/A⌉ %. Bei 6.816 ganzzahligen Kombinationen aus A und einem gewünschten Tempo von 5 bis 100 % werden 294 angehoben. Der Test sättigt jedes Profil mit 110 Beobachtungen oberhalb der oberen Druckschwelle. Für A = 30 und Wunsch 5 ergeben sich 17 % und die Intervallskala S = 6.023. Das gemeinsame Minimum von 5 % gilt für das nominelle stationäre DMS-Profil. Druckschutz, Stillstand, Bremsung, Restzeiten und die reale Pulsfolge bleiben eigenständig.

Für den Vorschlag bezeichne v den **unkorrigierten nominalen Segmentvorschub** in mm/s nach M220 und nomineller Planung. Weder der rohe F-Wert noch die laufende Rampengeschwindigkeit eignen sich als Ersatz. Zwei X-Schritte bei F600 und q = 0 ergeben 45 Schritte/s und nur 0,295314 mm/s. Bei festem Druckfaktor f ist das Ziel u = min(v, max(1, f·v)) stetig und monoton. Es folgt bis einschließlich 1 mm/s dem Vorschub, bleibt bis 1/f bei eins und folgt dann f·v. Das erzwingt keine Mindestgeschwindigkeit. Beide DigitFlow-Faktoren wären bei v ≤ 1 neutral, M221 bliebe aktiv.

- **Ratenziel.** Bei fester Geometrie, N Primärschritten, Länge L und m = vMax kann der Vordergrund h = ⌊N/L⌋ für die Schwelle vorbereiten. Für das aktuelle Q10-Modell wäre der ganzzahlige Druckwunsch min(m, max(h, ⌊1024·m/S⌋)) bei S > 0 und m bei S = 0. Das ist bei festem h und S monoton, auf m begrenzt und benötigt im Timer keine weitere Gleitkommarechnung. Geprüft sind m von 1 bis 31.250 bei h = 152 und sechs Skalen. Die Schwelle gilt vor der Abrundung. Für reines X entsprechen 152 Schritte/s rund 0,9975 mm/s. Die korrekte Berechnung und Speicherung von h bei wechselnder Geometrie wäre noch zu qualifizieren.
- **Verworfene Abkürzung.** Wer S vor der Division nur auf einen gerundeten Wert von 1024·v begrenzt, erhält bei konstantem S = 20.480 sogar ohne Zeitstreckung fallende Zielraten. Beim Abschneiden ergeben fünf X- und vier Y-Schritte für F71 → F72 den Übergang 119 → 118, beim Runden auf ganze Zahlen für F64 → F65 ebenfalls 119 → 118. Beim Aufrunden liefern sechs X und fünf Y für F62 → F63 den Übergang 117 → 116. Der direkte ganzzahlige Wunsch bleibt jeweils bei 118, 118 und 117.
- **Restzeit.** In `StepExecutor::armQueuedEnergy` gilt die laufende Tempoanpassung nur bei X/Y als Hauptachse. Bremsen kann weiter null fordern. Auch `queuedRestPeriod` muss dieselbe effektive Reduktion abbilden. Bei m = 1 und S = 20.480 liefert `reductionRestFloor` 640.000.000 Takte gegenüber 32.000.000 im neutralen Fall. Eine isolierte Änderung des Druckwunsches lässt diesen Unterschied bestehen.
- **Menge.** Ein beispielhafter stetiger Übergang von 1 bis 2 mm/s verwendet den Faktor 1 − (1 − A/100)·min(1, max(0, v − 1)). Bei den acht X-Schritten mit q = 0 und A = 30 steigen die rechnerischen Faktoren für F240, F600, F3600 von 0,300 über 0,694 auf 0,887. Das Druckziel für f = 0,17 bleibt dreimal bei 1 mm/s. Die Umkehr der unkorrigierten Vorschubwirkung würde sich so auch auf die E-Menge übertragen.
- **Längenprüfung.** Bei M221 = 300 %, einem E-Weg von 34 mm und A = 30 sieht `Printer::isExtrusionAllowed` 30,6 mm. Würde der Mengenfaktor erst nach dieser Prüfung neutral, ergäben sich 102 mm und 28.560 statt 8.568 Schritten. Damit wäre die bestehende Grenze von 100 mm übergangen. Auch X als Hauptachse verhindert das Beispiel bei 200 mm und 30.476 X-Schritten nicht. Das ist eine Gegenprobe zu einer hypothetischen Änderung. Im Bestand verwenden Prüfung und Buchung den bisherigen Faktor.
- **Rückkopplung.** Beispiel mit F640, q = 0, sechs X-Schritten, nominell 19 E-Schritten, −0,4 E-Rest, M221 bei 100 % und A = 30. Bei neutraler Vorschau ergeben 19 E-Schritte als Hauptachse 1,985714 mm/s. Der vorgeschlagene Übergang liefert rund 0,31. Eine zweite Vorschau mit diesem Faktor ergibt fünf E-Schritte, X als Hauptachse und 0,990944 mm/s. Wer den Faktor auf dieser Basis erneut bestimmt, erhält wieder eins. Die Folge wiederholt sich auch bei konstantem Druck. Der Gegenversuch bucht keinen Schritt und belegt keine Schwingung in der heutigen Firmware.

Für eine spätere Umsetzung muss die neutrale Vorschau im Vordergrund eine feste Bezugsgeometrie vorgeben. Die abschließende Entscheidung nach `waitForFreeLine` muss denselben effektiven Faktor für die Längenprüfung und die E-Vorbereitung benutzen, die tatsächlich resultierende Geometrie erneut absichern und den Rest genau einmal übernehmen. Auch die frühe Prüfung reiner E-Befehle berücksichtigen. Keine nachträgliche Änderung gebuchter E-Schritte. Zu prüfen bleiben insbesondere Wechsel der Hauptachse und des Drucksignals, reale Rampen und Ruhezeiten, Druckschutz, Stopps sowie Platz und Laufzeit auf dem verlinkten Bild.

## Reproduktion und Grenzen

[solo_pacing.py](solo_pacing.py) erhält den unveränderten Quellbaum `1b16d0320fe91624862b47eaf07987b5c74c0f00` und das vollständige Arduino-Archiv #2995 als zwei Positionsargumente. Der Prüfer benötigt Python 3.11, GNU C++ mit UBSan und eine Little-Endian-Umgebung mit IEEE binary32. Er prüft Archivhash, Commit, Quellabgleich und die [bestehenden Varianten](pace_study.py). [Die Rechenprobe](solo_pacing.inc) verwendet die extrahierte Zeitfunktion, die bestehenden Umrechnungs-, Wurzel-, E- und Druckhelfer und eine beschränkte Nachrechnung der Vorbereitung. Die Ausgabe `depth` enthält q, fallende und steigende Paare, positive, negative und gleiche Abweichungen, die beiden Maxima sowie N und F des relativen Maximums. `metric` enthält q, Abnahmen im Bestand, die Spalten der Gegenrechnung und N, F, alte und neue Rate des relativen Maximums.

Die Option `--host` ergänzt die 56 gezielten Läufe aus dem Hostprüfer in temporären Kopien. Für die Solo-Projektion werden zwei unbenutzte Zweiwerkzeug-Szenarien durch Abbruchprüfungen gesperrt. Je Ergebniszeile folgen auf die erste Grenze X, Netto-E, Rückpulse, vorzeitige Leerläufe, innere Nullraten, größte X-Lücke und Bewegungszeit bis zum Leerlaufen. Nach dem E-Ausgleich wird die Bilanz geprüft. Die idealisierte Timerbedienung enthält weder UART noch konkurrierende Dienste. Die Ergebnisse begründen das Ausscheiden dieser Varianten. Ein anderer Kandidat muss die vollständigen Start-, Nachschub- und Unterbrechungsprofile sowie die verlinkte Ausführung erneut bestehen.
