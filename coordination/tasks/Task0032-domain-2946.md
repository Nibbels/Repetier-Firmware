# Task0032 F – Auflösung, Geschwindigkeit und Timer in #2946

**Stand.** [Prüflauf #2946](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262276) auf dem Testmerge `bab44f808aac1b41ac08cf2ff8ed40b404997d8f`. Die Tabellen ergänzen die [früheren Messungen S3.135](https://github.com/Nibbels/Repetier-Firmware/blob/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf/coordination/tasks/Task0032-motion-domain-working.md). Der Lauf scheiterte später in der verknüpften Simulation. Hier werden Hostrechnungen am gebauten Quellstand ausgewertet. Dauerbetrieb, Motormoment, Mischbewegungen und gemeinsame Bedienzeiten bleiben offen.

**Nachrechnen.** `python3 tools/task0032-domain.py <ZIP-Archiv>` verwendet [Artefakt 17344221434](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262276/artifacts/17344221434) mit SHA-256 `3806c8612c7bb21cf4fe53bb0e3126d6b23653dee58542ed6c54bd4a1b9b1529`. Alternativ funktioniert das Verzeichnis `Repetier/` aus `209d6430cdc14b320905943ada03feacb7771b1b`. Die 199 geprüften H-/CPP-Dateien stimmen in allen vier Builds und im Git-Baum überein. Beide Eingaben lieferten dieselbe Ausgabe. Das Hostprogramm benutzt die echten Werkseinträge, Blockprüfungen, Achsenbegrenzung aus MotionPlanner und Timerfunktionen. Die E-Begrenzung entspricht der Rechnung aus Extruder::applyCurrentSettings. Der Test hält Nachbarwerte und ungültige Zahlen gegen die EEPROM-Prüfung. Bei festen übrigen Feldern ergeben monotone Produkte und Summen je ein zusammenhängendes positives binary32-Intervall. So genügt eine binäre Suche für beide Grenzen.

## Reine Achsen mit Werkskalibrierung

Die kleinste positive **nominelle** Rate eines zugelassenen gewöhnlichen Hostsegments beträgt 1 Primärschritt/s. Bei S Schritten/mm entspricht das 1/S mm/s. Die Spalten f und v geben das größte gespeicherte vMax in Schritten/s und die zugehörigen mm/s für eine gesättigte Anforderung an. Die Rechnung lässt Nachfüllregelung und die Drosselung kurzer Warteschlangen außen vor. Für X und Y steht rechts das Ziel bei 5 % DigitFlow, für E die Grenze bei maximal gespeichertem Vorschub 99,9999924 mm/s statt der üblichen 25. Die Kennung E gilt je eingebautem Werkzeug. RF1000 und RF2000-X44 haben E0, RF2000 und RF2000v2 haben E0 und E1.

| Achse und Varianten | Mikroschritte | S | 1/S | f | v | 5 % XY oder höchster E-Vorschub, f / v |
|---|---:|---:|---:|---:|---:|---:|
| X und Y, alle | 16 | 76,19 | 0,0131251 | 11 428 | 149,9934 | 571 / 7,49442 |
| X und Y, alle | 32 | 152,38 | 0,00656254 | 22 857 | 150,0000 | 1 142 / 7,49442 |
| X und Y, alle | 64 | 304,76 | 0,00328127 | 31 250 | 102,5397 | 1 562 / 5,12534 |
| Z, alle | 16 fest | 1 280 | 0,00078125 | 11 527 | 9,00547 | unverändert |
| E, außer v2 | 16 | 140 | 0,00714286 | 3 472 | 24,8000 | 13 900 / 99,2857 |
| E, außer v2 | 32 | 280 | 0,00357143 | 6 947 | 24,8107 | 27 826 / 99,3786 |
| E, außer v2 | 64 | 560 | 0,00178571 | 13 900 | 24,8214 | 31 250 / 55,8036 |
| E, v2 | 16 | 128 | 0,00781250 | 3 164 | 24,7188 | 12 509 / 97,7266 |
| E, v2 | 32 | 256 | 0,00390625 | 6 252 | 24,4219 | 25 039 / 97,8086 |
| E, v2 | 64 | 512 | 0,00195313 | 12 509 | 24,4316 | 31 250 / 61,0352 |

Bei einer gemischten Bewegung ist N die größte ganzzahlige Achsschrittzahl nach der Mengenkorrektur. Jeder Achsenanteil liegt im Betrag höchstens bei N. Der reale XYZ-Weg je Primärschritt ist daher höchstens √(2/5² + 1/12,3999996²) mm, der E-Anteil höchstens 1/2 mm. Bei der nominalen Untergrenze ergeben sich geometrisch maximal 0,294116 mm/s in XYZ und 0,5 mm/s einschließlich E. Mit Werkskalibrierung über alle Modi sind es höchstens 0,018579 mm/s. Eine Sekundärachse kann wesentlich langsamer sein.

## Kalibrierung an den zulässigen Grenzen

XY teilen Auflösung und Modus. E teilt den Modus, jedes Werkzeug hat eigene Werte. Beide Gruppen starten bei 32. Die Werte unten gelten bei den Werksfahrwegen für **jeden** Modus der jeweiligen Gruppe. Bei geänderten Fahrwegen muss die Geometrie erneut passen. Ein Moduswechsel skaliert den bestehenden Wert und kann deshalb abgelehnt werden. A und B stehen für die kleinste und größte zulässige Auflösung. Zahlen mit Schrägstrich gehören jeweils zu A und B. Die Vorschübe sind 150, 9 und 25 mm/s.

| Achse | S bei A / B | mm/s bei 1 Schritt/s | f bei A / B | v bei A / B | Timer1-Vergleiche je Schritt bei f |
|---|---|---|---|---|---|
| X und Y | 5 / 170 666,65625 | 0,2 / 0,00000585938 | 750 / 31 250 | 150 / 0,183105 | 1 / 1 |
| Z RF1000 | 12,3999996 / 65 535,9961 | 0,0806452 / 0,0000152588 | 111 / 31 250 | 8,95161 / 0,476837 | 4 / 1 |
| Z RF2000 inkl. X44 | 12,3999996 / 50 412,3047 | 0,0806452 / 0,0000198364 | 111 / 31 250 | 8,95161 / 0,619888 | 4 / 1 |
| Z RF2000v2 | 12,3999996 / 21 845,3320 | 0,0806452 / 0,0000457764 | 111 / 31 250 | 8,95161 / 1,43051 | 4 / 1 |
| E alle | 2 / 262 141,984375 | 0,5 / 0,00000381473 | 49 / 31 250 | 24,5 / 0,119210 | 9 / 1 |

Bei XY ergeben 5 % an A und B die Ziele 37 und 1 562 Schritte/s bzw. 7,4 und 0,00915234 mm/s mit 13 und 1 Timer1-Vergleichen. Bei E und höchstem speicherbarem Vorschub ergeben sich 199 und 31 250 Schritte/s bzw. 99,5 und 0,119210 mm/s mit 2 und 1 Vergleichen. Bei allen Werkswerten der ersten Tabelle genügt im Rechenmodell ein Vergleich je Schritt am jeweiligen Maximum.

Druck- und Fahrbeschleunigung sind in XY 100 bis 6 000 und in Z 5 bis 100 mm/s². Der jeweilige Ruck liegt zwischen 1 und 33,3 bzw. 0,05 und 2 mm/s. E verlangt gleichzeitig eine Beschleunigung a größer 0 bis 10 000 und ein gerundetes Produkt S·a ab 62 bis unter 1 024 000 000. Bei A sind 31 bis 10 000 möglich, bei B rund 0,000236513 bis 3 906,27979 mm/s². Bei a = 6 000 endet E schon bei 170 666,65625 Schritten/mm. Für die drei geprüften Auflösungen je Modus gibt der Prüfer die möglichen Fahrwege bzw. E-Beschleunigungen aus. Die eingestellten Start- und Homingvorschübe müssen positiv und höchstens so groß wie der zugehörige Vorschub sein.

## Rundung und Leistung

**Die höchste nominelle Geschwindigkeit liegt zwischen den Kalibriergrenzen.** Das Abschneiden des Achsenintervalls vor der ganzzahligen Division kann die gespeicherte Rate über den eingestellten Vorschub heben. Die folgenden Beispiele isolieren diesen Effekt vor Rampe und Bedienung. N ist die Schrittzahl eines Zeugen im Rechenmodell.

| Achse | Vorschub | S | N | vMax / S in mm/s |
|---|---:|---:|---:|---:|
| XY | 150 | 207,927231 | 7 | 150,292965 |
| Z | 9 | 3 465,45361 | 9 | 9,017579 |
| E | 25 | 1 111,11157 | 5 | 25,043390 |
| E | 99,9999924 | 277,777893 | 5 | 100,173558 |

Für das Achsenintervall T kürzt sich der gerundete Primärzähler N in (N·mmJeSchritt)·(16 MHz/N)/V heraus. Bei vorgegebenem gerundetem mmJeSchritt bleiben vier normale binary32-Rundungen mit je höchstens 2⁻²⁴ relativem Fehler. Falls das Intervall einen entscheidenden Takt schneidet, prüft das Programm alle 2²³ normierten Mantissen. Skalieren von N um Zweierpotenzen skaliert die beiden Faktoren gegensinnig und exakt. Einschließlich Kehrwert liegt das Verhältnis zur eingestellten Geschwindigkeit bei T ≥ 513 unter (514/513)/(1−6·2⁻²⁴). Für XY und Z genügt daher die kleinste Dichte für T = 512. Bei E begrenzt das separate Intervall I den Vorschub zusätzlich. I ≤ 8 verlangt mindestens 31 250 Schritte/s aus S·V, I ≥ 10 liefert T ≥ 639. Den höchsten Quotienten ergibt I = 9 mit T = 575. Der Prüfer sucht jeweils vom konservativen unteren Rand bis zum ersten bestätigten Zeugen. Alle Werte betreffen die gespeicherte Rate. Ein nur fünf Schritte langer Zug kann den Spitzenwert aus dem Stillstand verfehlen.

M220 wirkt mit 25 bis 500 % vor der Nennuntergrenze. M221 wirkt mit 33 bis 300 % vor der Achswahl auf die E-Menge. DigitFlow lässt 30 bis 100 % Menge und 5 bis 100 % Geschwindigkeit zu. Von 6 816 ganzzahligen Paaren hebt die Kopplung 294 auf mindestens ceil(500/Mengenprozent) Geschwindigkeitsprozent an. Bei 30 % Menge bleiben mindestens 17 % Geschwindigkeit, bei 5 % Geschwindigkeit volle Menge. Die 5 % betreffen das stationäre Soll vor Schrittrundung und ohne M221. Eine zusätzliche Neutralzone für kleine Geschwindigkeiten wird hier nicht eingeführt. Sie würde den Druckeingriff verändern und bräuchte einen eigenen Nachweis.

Timer1 führt je erfolgreichem Warteschlangenschritt eine Primärfortschreibung aus. Bei XY-Primärbewegungen ist das stärkste Reduktionsziel floor(f/20). Unter 20 Schritten/s wird das Ziel null. Ein isoliertes Dreieck bei f = 1 benötigt nominell 32 Millionen Takte bzw. 640 Millionen bei voller Reduktion, also 0,5/S bzw. 0,025/S mm/s im Mittel. Die Endgeschwindigkeit kann null sein. Das Durchfahren mit 1 Schritt/s sowie die beiden Dreiecke ergeben idealisiert 488, 976 und 19 530 Vergleiche. Dabei sind Startphase, Korrekturfristen, verspätete Programmierung und Wiederholungen ausgeklammert. Diese Zählung ist keine IRQ-Obergrenze. Timer0 zerlegt I zusätzlich in Teile bis 254. Bei E mit S = 2 und 25 mm/s sind es 20 Teile für I = 5 001. Die separate physische Grenze beträgt höchstens 16 MHz/(64I+1) steigende Flanken/s. Die Frage nach tragfähigen Gruppen unter gleichzeitiger Last bleibt offen.

## Getrennte Freigabe der E-Uhr

**Gegenbeispiel in #2946.** Start- und Maximalvorschub 0,00002 mm/s, a = 6 000, 4 Schritte/mm und 32 Mikroschritte ergeben I = 3 125 000 704. Nach einem Wechsel auf 16 Mikroschritte sind 2 Schritte/mm und der Vorschub separat gültig. Der gemeinsame Wert passt nicht in 32 Bit. Die alte Firmware kann die Änderung speichern, bevor die Anwendung das Intervall 0 erkennt und anhält. Bei einem inaktiven E1 zeigt sich der Fehler erst beim Werkzeugwechsel. Bei 2 Schritten/mm ergibt der kleinste zulässige Vorschub der Uhr `0x37f42403` das Intervall 4 294 967 040. Der direkte Vorgänger scheitert. Ein gewöhnlicher reiner E-Schritt bei N = 1 erfordert im selben Modell mindestens 0,500000119 mm/s als konfigurierte Obergrenze. Diese drei Prüfungen müssen getrennt bleiben. [PR #301](https://github.com/Nibbels/Repetier-Firmware/pull/301) überprüft die Kombinationen aller Werkzeuge im Betrieb, im Speicher und vor der Freigabe beim Start. Hier wurden ausschließlich die Zahlen auf dem ursprünglichen Stand bestimmt.
