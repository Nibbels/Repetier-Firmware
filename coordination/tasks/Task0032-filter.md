# Task0032 · Nachschub bei fast voller Queue

Stand 21. Dezember 2026. Referenz ist [#2976 und #1412](Task0032-ci-runtime.md). Die neue Firmware liegt auf [f3eb2e0e](https://github.com/Nibbels/Repetier-Firmware/commit/f3eb2e0e0b90f65de5eb040e3f81317a1f583374). Dieser Vergleich betrifft die Entwicklung. H1 bis H4 bleiben offen.

## Eingriff und Annahmen

Ein kurzer Schub vom Host kann die Queue füllen und die geschätzte Nachschubrate weit über den folgenden Dauerwert heben. Die schnelleren Fahrten bleiben gespeichert, während der Host bereits wieder pausiert. Das erklärt den Abstand zwischen der Änderung einer Schätzung und den betroffenen X-Flanken. Der Drucker soll die nutzbare Geschwindigkeit mit geordnetem Hostprotokoll und möglichst gleichmäßiger Bewegung erreichen. 250.000 Baud erlauben kurze Schübe. Es gibt keine Vorgabe für einen stetigen Byte-Durchsatz.

[Die Änderung am Planer](https://github.com/Nibbels/Repetier-Firmware/commit/f51fae3cfac6642d99d3d172b60571acbffad012) begrenzt ausschließlich den **Anstieg der geschätzten Nachschubrate**. Für geeignete aufeinanderfolgende XY-Fahrten mit 2 bis 64 Primärschritten misst der Vordergrund die Schritte pro Sekunde aus tatsächlich angenommenen Bewegungen. Die nächste Schätzung steigt gewöhnlich um ein Achtel der positiven Differenz. Bei acht gemessenen Intervallen und mindestens 32 von 40 belegten Plätzen darf der Zuwachs höchstens `max(1, floor(3 × bisherige Rate / 16))` betragen. Das greift vor allem bei einem neuen Messwert über dem 2,5-Fachen der bisherigen Rate. Die Umsetzung `(rate + rate/2)/8` bleibt bis 31.250 Schritte/s in 16 Bit. Bei Null gelten die bisherigen Startregeln.

Eine neue Schätzung wirkt frühestens auf den folgenden G1. Der Zuschlag von einem Achtel bei hoher Belegung bleibt erhalten. Kürzere Fenster, fallende Schätzungen, die Bremsregeln, der Schutz der ersten beiden Plätze und die Timer-Implementierung bleiben unverändert. Kein neuer Schalter. [Zeitmodell](../../docs/motion-timing.md) und [Prüfung der Grenzen](../../tests/task0044-grid.cpp) einschließlich der Tiefen 31, 32 und 39.

Ein Platz kann zwei passende Bewegungen aufnehmen. Die Belegung allein beschreibt die Fahrzeit unzureichend. Die einzelnen Fahrten werden weiterhin anhand ihrer angeforderten Zeit, Schrittzahl und Achslimits geplant. Die [Versuche mit langem Vorlauf](Task0032-horizon.md) und die Gegenprobe unten zeigen die Grenze einer pauschalen Freigabe über Restschritte. Die Queue belegt einschließlich Verwaltung 2.605 Byte. Acht weitere Plätze würden 520 Byte statisches SRAM kosten. Die frühere Funktion `remainingMotion()` ist bereits entfernt.

## Warum der erste Vorschlag ausschied

Im [früheren Raster](Task0032-step-times.md) sah Variante 3 günstig aus. Sie begrenzt den Anstieg bei hoher Belegung je nach Messwert auf 1/16 oder 1/4 der vorherigen Schätzung. Die genauere [Flankenanalyse](https://github.com/Nibbels/Repetier-Firmware/blob/4a84761cccbff0a89cc40c07e312c1c2ddf1d53b/tools/task0032-rise-pulses.py) erfasst auch Nullziele bei gefüllter Queue. Bei 150 ms Zusatzpause kommt G1 225 im Blockprofil erst bei zwei belegten Plätzen an. Dadurch bleibt bei X-Schritt 6.156 eine Null anstelle von 675 Schritten/s bestehen, obwohl nach dem Schritt wieder acht Plätze belegt sind. Der folgende Abstand wächst von 23.704 auf 63.500 Takte, die E-Rückpulse von 28 auf 31. Die [Pausengrenze](https://github.com/Nibbels/Repetier-Firmware/blob/4a84761cccbff0a89cc40c07e312c1c2ddf1d53b/tools/task0032-rise-boundary.py) rückt von 150.452/150.453 auf 146.587/146.588 µs.

## Vergleich im idealisierten Host

[2.240 Angebote je Regel](https://github.com/Nibbels/Repetier-Firmware/blob/8326c052a81648463d0fd7b3da04f5f93b680ced/tools/task0032-rise-stops.py) mit 10 mm Anfahrt und 255 weiteren X-Befehlen bei F6000, 17,5 nominalen E-Schritten je mm X und Advance 0 oder 20. Zeitabstände beginnen nach der letzten Annahme. Der Hosttest benutzt die echte Planungslogik, Timer ohne CPU-Kosten und keine serielle Übertragung. Die ersten 192 Angebote sind das alte Raster, danach kommen je 1.024 mit den Zufallsstarts 320044 und 441932. Der zweite Block dient der Gegenprobe. Vier Wiederholungen durch wirkungslose Pausenversätze ergeben 2.236 unterschiedliche Eingaben. Alle Auswertungen zählen Läufe.

Die Tabelle zählt gegenüber #2976 jeweils Läufe mit kleinerem / größerem Wert. Ein Nullziel ist die beim X-Schritt gemeldete Rate null nach der ersten Fahrt und vor dem letzten Schritt. Daraus allein folgt kein mechanischer Stillstand. Ein Leerlauf ist eine vorzeitig leere Queue. Die größte X-Lücke beginnt frühestens am letzten Schritt der Anfahrt. Die beiden Sprungmaße vergleichen mittlere Geschwindigkeiten über acht G1 im mittleren Bereich mit einem oder acht G1 Versatz.

| Messwert | Variante 3 | Neue 3/16-Grenze | Davon Gegenprobe mit 1.024 Läufen |
|---|---:|---:|---:|
| Vorzeitige Leerläufe | 26 / 6 | 6 / 0 | 3 / 0 |
| Nullziele | 107 / 51 | 24 / 6 | 10 / 6 |
| E-Rückpulse | 79 / 26 | 30 / 5 | 11 / 2 |
| Größte X-Lücke | 474 / 65 | 106 / 31 | 57 / 13 |
| Sprung bei einem G1 Versatz | 830 / 135 | 210 / 26 | 100 / 13 |
| Sprung bei acht G1 Versatz | 874 / 114 | 216 / 28 | 104 / 13 |
| Änderung der summierten Fahrzeit | +0,171 % | +0,089 % | +0,115 % |

Die neue Grenze greift in 264 Läufen. Das Modell stimmt in allen 2.240 Fällen mit dem direkt kompilierten neuen Planer überein. Alle X-Schrittzahlen und E-Endsalden bleiben gleich. Die Summen für Leerläufe, Nullziele und Rückpulse gehen von 3.793, 8.306 und 29.680 auf 3.787, 8.283 und 29.628 zurück. In der Gegenprobe ist die Summe der Nullziele unverändert. Ein allgemeiner Gewinn ist damit nicht belegt.

**Gegenbeispiele.** Die sechs Fälle mit zusätzlichen Nullzielen liegen bei 0,05 oder 0,08 mm, nach 9 oder 10 ms Anfangsabstand und mit 120 oder 150 ms Zusatzpause. In jedem dieser sechs Läufe sinkt zugleich die größte X-Lücke. Bei 0,05 mm, 8 ms Anfangsabstand, anschließend 1,4 ms und 90 ms Zusatzpause mit Versatz 6 wächst die größte Lücke von 292.527 auf 742.338 Takte. Der größte Zeitverlust von 17,31 % liegt bei 0,08 mm, 9 ms Anfangsabstand, danach 0,9 ms ohne Pause. Der Hosttest kann so schnell nachliefern, dass der AVR mit echter G1-Verarbeitung ein anderes Lastprofil sieht.

[Die drei regulären Profile](../../research/task0044-lookahead/mixed_refill.py) prüfen gemischte Längen, Blockwechsel und 0,0625 mm mit Pausen. Beim letzten Profil sinken die Nullziele von fünf auf drei, die E-Rückpulse von 29 auf 27 und die Fahrzeit von 21.221.473 auf 20.876.431 Takte. Das alte Verfahren verfehlt dieses Profil, Variante 3 das Wechselprofil. Der vorhandene Advance-Test erkennt eine vollständig abgeschaltete Vorlaufberechnung. In 6.891 weiteren Nachschubfällen, 612 Start- und 8.400 Schubfällen bleiben Leerläufe, Nullziele, E-Rückpulse und Bewegungszeit gegenüber der Referenz identisch.

## RF1000 mit AVR-Befehlszeiten

[Der native Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/f4c068161ef2264b8ac806b51c4b0520f738e5b8/tools/task0032-rise-avr.py) arbeitet auf #1412 und #1413 mit derselben Geometrie, 256 vollständigen Binary-V2-Frames pro Lauf, F6000, Advance 20 und bereits bereiten Motoren. Der AVR führt Parser, Planung und Schrittausgabe mit konkurrierenden Timerereignissen aus. Neue Frames liegen frühestens im vorgegebenen Abstand zur letzten Veröffentlichung vor. Die UART-Leitung, reale TX-Entleerung, Heizung, Anzeige und DMS sind in diesem Versuch ausgeklammert. Nur `raw` und `full` sind hier gemessene Firmwarestände. Die frühere Variante 3 wurde auf dem alten Bild außerdem durch Überschreiben des Schätzwerts nach der Annahme modelliert. Diese Projektion ohne zusätzliche Instruktionskosten verlängerte fünf Folgen zusammen um 1,62 % und vergrößerte alle fünf maximalen X-Abstände im Mittelteil.

**Zwölf direkte Vergleiche.** Alle erreichen 40 Plätze. Kein vorzeitiger Leerlauf. Auf beiden Ständen liegen Nullziele genau am Ende von N1, N2 und der letzten Fahrt. Alle Frame- und Geometrieprüfsummen, X-Schrittzahlen, E-Endsalden und die X-Positionen aller 186 E-Rückpulse stimmen paarweise überein. Das Maximum der X-Abstände ab der letzten Flanke der Anfahrt bleibt je Folge identisch. Ab dem ersten Schritt von N3 sinkt es einmal um 38 Takte. Im Mittelabschnitt allein steigt es fünfmal, höchstens um 203 Takte oder 12,69 µs. Die Summe aller Fahrzeiten steigt um 0,121 %. Der größte Sprung der Acht-G1-Geschwindigkeiten bei acht Befehlen Versatz im Mittelbereich wird achtmal kleiner und viermal größer.

Die Begrenzung greift insgesamt dreimal. Bei `fast` trifft das Messfenster an N42 auf 32 belegte Plätze. Der Schätzwert steigt von 1.514 auf 1.797 statt 1.829 Primärschritte/s. Das Limit von N43 beträgt 2.021 statt 2.057. Zwischen Veröffentlichung und erster X-Flanke von N43 liegen in der neuen Fassung rund 484 ms. Bei `burst` und `restart` betrifft der erste Eingriff N59. Eine reine Vorhersage auf dem alten Bild erfasst `restart` nicht. Dort wechselt der Messwert durch das andere Timing von 3.129 auf 3.233 Schritte/s. Die beiden Firmwarebilder passen jeweils zum unabhängig aus der gemessenen Belegung, Schrittzahl und Zeit berechneten Filter.

**Langsamer Nachschub.** Der [getrennte Versuch](https://github.com/Nibbels/Repetier-Firmware/blob/05b0c1fb5000ae9e779aaf888f87953374b54006/tools/task0032-refill-trace.py) mit festen Angebotszeiten reproduziert bei 50 ms Abstand, Vierergruppen und Zweiergruppen jeweils die bisherigen 1, 2 und 5 vorzeitigen Leerläufe. Maximale X-Lücken, E-Rückpulse und Gesamtdauer bleiben je Verlauf gleich. Die [sechs E-Einzelfälle](https://github.com/Nibbels/Repetier-Firmware/blob/05b0c1fb5000ae9e779aaf888f87953374b54006/tools/task0032-e-distance.py) reproduzieren fünf vollständige Ergebniszeilen. Ohne Advance wird ein Befehl zwei Takte früher veröffentlicht. In allen sechs Läufen stimmen die E-Flankenpositionen und die Dauer der Einzelaufträge überein. Der lange Gegenrichtungsfall hält einen einzelnen positiven E-Auftrag bis zur Verrechnung 1.540 X-Schritte beziehungsweise 281,076 ms offen. H1 bleibt offen.
### Was an den betroffenen X-Flanken ankommt

[Die lokale Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/f3b41c20840612d8cb487c0b74981e1ecabd6988/tools/task0032-rise-window.py) vergleicht die mittlere X-Geschwindigkeit der acht G1 vor dem betroffenen G1 mit den acht ab diesem G1. Die Geschwindigkeit folgt ausschließlich aus den Flankenzeiten. Die hier gemessene Differenz ist kein mechanischer Jerk-Wert.

| Profil und Abschnitt | Anstieg vorher | Anstieg jetzt | Zeit für die gesamte Fahrt vorher / jetzt |
|---|---:|---:|---:|
| 0,08 mm, N43, ohne Pause | 2,8315 mm/s | 2,6365 mm/s | 1.982,88 / 1.997,38 ms |
| 0,05 mm, N59, 150 ms Zusatzpause | 1,3957 mm/s | 1,2467 mm/s | 2.067,31 / 2.079,50 ms |
| 0,08 mm, N59, 120 ms Zusatzpause | 2,0132 mm/s | 2,0095 mm/s | 2.349,33 / 2.356,21 ms |

Jeweils 0,5 ms weniger oder mehr Anfangsabstand ergibt sechs weitere Vergleiche. Nur einer davon erreicht die Begrenzung auf dem neuen Bild. Bei `burst` mit 10,5 ms Anfangsabstand, danach 0,95 ms und 150 ms Zusatzpause mit Versatz 25, sinkt der Anstieg von 1,5020 auf 1,3198 mm/s. **Die E-Rückpulse steigen von zwölf auf dreizehn.** Zuvor lagen die letzten drei nach X-Schritt 3.466. Jetzt liegen je zwei nach 3.465 und 3.466. Der E-Saldo bleibt bei 398. Die größte X-Lücke im mittleren Bereich wächst von 17.485 auf 17.833 Takte.

Die [Gegenprobe](https://github.com/Nibbels/Repetier-Firmware/blob/f3b41c20840612d8cb487c0b74981e1ecabd6988/tools/task0032-rise-avr.py) ersetzt im Simulator nur den gespeicherten Schätzwert nach der Annahme. Der alte Code mit eingesetzter Begrenzung ergibt ebenfalls 13 Rückpulse und der neue Code mit herausgerechneter Begrenzung wieder 12. Beide normalen Bildläufe wurden unverändert reproduziert. Das erklärt den zusätzlichen Puls im Modell. Die Projektion übernimmt die Ausführungszeit des jeweils geladenen Bildes und ersetzt keinen Firmwarelauf. Der Effekt muss bei der weiteren Arbeit am E-Ende mitgeprüft werden.

## Die ersten beiden Fahrten

[Der Test am zweiten Platz](https://github.com/Nibbels/Repetier-Firmware/blob/2766c28c95d32bf9cc91118b93d8704f4035c7b5/tools/task0032-second-exit.py) trennt einen Sonderfall von der Erholung bei hoher Belegung. Wird N3 mit zwei veröffentlichten Einträgen vorbereitet, schließt [updateLookahead](../../Repetier/MotionPlanner.cpp) die erste Fahrt und ihren möglichen reservierten Nachfolger aus. N2 endet bei null. Eine später gut gefüllte Queue öffnet diesen Übergang nicht erneut. In der Simulation mit bereits bereiten Motoren müssen daher der Start, die laufende Fahrt und das reguläre Ende getrennt gemessen werden.

Versuchsweise durfte ein gewöhnliches XY-Segment an zweiter Stelle bei ruhendem Eintritt und ohne Grid oder Repeat mit der nächsten Fahrt verbunden werden. Die Gegenprobe verlangte zusätzlich mindestens 256 Restschritte in der aktiven ersten Fahrt. Das ideale Modell lässt während der Planung keine Timerunterbrechung zu. Keiner der Versuche qualifiziert eine Änderung der reservierten Plätze im Drucker.

| Variante gegenüber f3eb2e0e | Weniger / mehr Nullziele | Weniger / mehr Leerläufe | Kürzere / längere größte X-Lücke | Weniger / mehr E-Rückpulse |
|---|---:|---:|---:|---:|
| Zweiten Platz verbinden | 2.213 / 2 | 11 / 48 | 381 / 482 | 517 / 56 |
| Dazu mindestens 256 Restschritte | 2.148 / 19 | 11 / 31 | 379 / 451 | 487 / 60 |

Die erste Variante verschlechtert die Leerläufe außerdem in 292 der 6.891 Nachschubfälle, in 35 der 612 Startfälle und in 868 der 8.400 Schubfälle. Die 256-Schritt-Grenze lässt diese drei Gruppen unverändert, verfehlt aber das Ziel in den langen Anfahrten. Die geschützte Grenze bleibt bestehen.
## Start mit abgelaufener Ruhezeit

[Der getrennte Startversuch](https://github.com/Nibbels/Repetier-Firmware/blob/a87316bbd8a856b6dfabae0452fbde948d4a84b0/tools/task0032-rise-warmup.py) verwendet eine leere Queue, bereits bereite Motoren und die vier regulären Warteeinträge. Jede der fünf Anordnungen reserviert im idealen Hostmodell insgesamt 400.000 Takte. Beim Rennen um einen Zeitstempel hat Timer1 Vorrang. Schon nach 300.000 Takten ist der vierte Warteeintrag entnommen, obwohl bis zur ersten Bewegung noch 100.000 Takte vergehen.

Bei zwei gleichen Startabständen von 9.374 µs wird N3 noch mit drei belegten Plätzen geplant. Bei 9.375 µs bleiben nur zwei. Im [Wechselprofil](https://github.com/Nibbels/Repetier-Firmware/blob/a87316bbd8a856b6dfabae0452fbde948d4a84b0/tools/task0032-rise-warmup-boundary.py) fällt die Rate an N2 von 591 auf null, obwohl dort inzwischen 36 Plätze belegt sind. Diese Mikrosekundengrenze gilt für das Modell ohne CPU-, Timerprogrammierungs- und Interruptkosten.

Vier neue Verteilungen vermeiden die Null an N2 in allen 272 Fällen mit 10 ms Anfangsabstand. Bei 100.000, 100.000, 125.000 und 75.000 Takten sinken über alle 2.240 Angebote die Nullziele von 6.454 auf 6.222 und die E-Rückpulse von 24.154 auf 23.847. Zugleich steigen die Leerläufe von 3.812 auf 3.819. In 360 Fällen wächst die längste X-Lücke, im Extrem um 32,01 ms. Auch die übrigen drei Verteilungen erzeugen in Summe mehr Leerläufe. Der Ablauf im Drucker bleibt unverändert.

## Leitungsbetrieb mit Heizlast auf vier Boards

Der [AVR-Versuch mit echter Befehlsausführung im Simulator](https://github.com/Nibbels/Repetier-Firmware/blob/05b0c1fb5000ae9e779aaf888f87953374b54006/tools/task0032-periods.py) verwendet pro Board drei Folgen aus je 256 nummerierten XEF-Befehlen mit Binary V2. Die Segmentlängen betragen 0,0625 mm bei 75 mm/s sowie 0,11 und 0,20 mm bei 100 mm/s Sollgeschwindigkeit. Der Host sendet bei ausreichendem Guthaben mit 250.000 Baud. Das Fenster erlaubt 127 ausstehende Byte, bei 22 Byte pro Frame sind es höchstens 110. Die historische Bezeichnung `v2-20k` steht hier für die Geometrie mit 0,11 mm.

Alle zwölf Fahrten füllen die Queue, keine leert sie vorzeitig. Auf jedem Firmwarestand werden über die zwölf Fahrten 67.584 Byte verarbeitet und 3.072 Befehle in Reihenfolge bestätigt. Die kleinste beobachtete Reserve vom Datenregisterlesen bis zum übernächsten Byte steigt von 137 auf 169 CPU-Takte. Das ist eine Stichprobe. Beliebige Ankunftsphasen und eine allgemeine ISR-Laufzeitgrenze bleiben offen. Die [Gegenprüfung der E-Perioden](https://github.com/Nibbels/Repetier-Firmware/blob/05b0c1fb5000ae9e779aaf888f87953374b54006/tools/task0032-point5/queue_e_mixed.py) findet auf dem neuen Stand in beiden geprüften Bereichen keine Überschreitung der untersuchten Segmentbedingungen.

[Die Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/05b0c1fb5000ae9e779aaf888f87953374b54006/tools/task0032-compare-flow.py) gewichtet alle zwölf Verläufe gleich. Die Streuung ist der Variationskoeffizient der gleitenden Geschwindigkeit über acht G1. Jede Tabellenzelle zeigt vorher / jetzt. Bei einem zeitgleichen Sendeabschluss und Registerzugriff auf dem vorherigen RF2000-X44 mit 0,20 mm wurden beide Reihenfolgen geprüft. Der Vergleich verwendet den Abschluss zuerst. Die Gegenreihenfolge ergibt dieselbe mittlere Geschwindigkeit und maximale X-Lücke. Die Streuung für N17 bis N269 ändert sich von 3,98877 % auf 3,98899 %.

| X-Bereich | Geschwindigkeit in mm/s | Streuung in % | Läufe mit geringerer Streuung | Mittel der größten X-Lücken in µs |
|---|---:|---:|---:|---:|
| N16 bis N270 einschließlich der Ränder | 22,016 / 21,990 | 5,888 / 5,857 | 8 | 3.001,18 / 2.998,16 |
| N17 bis N269 | 22,281 / 22,254 | 5,105 / 5,074 | 9 | 712,04 / 710,24 |
| N79 bis N206 | 22,705 / 22,673 | 0,899 / 0,885 | 5 | 415,72 / 414,95 |

Von N17 bis N269 sinkt die mittlere Geschwindigkeit um 0,12 %. Die langsamsten Acht-G1-Fenster liegen im Mittel bei 14,564 / 14,565 mm/s. Die größte X-Lücke sinkt in sieben Läufen, wächst in drei und bleibt zweimal gleich. Die Streuung steigt am stärksten beim RF2000v2 mit 0,0625 mm von 4,654 auf 4,740 %. Alle E-Endsalden und je Fahrt die Zahl der E-Rückpulse bleiben gleich, insgesamt 75 Rückpulse je Stand. Die 128 beobachteten G1 kosten im Mittel ohne Warten auf freie Plätze 3.819.190 / 3.825.873 Takte. Das CPU-Fenster und die X-Fenster messen verschiedene Ereignisse. Diese Ergebnisse vergleichen die vollständigen Bilder und isolieren keinen einzelnen Rechenschritt des Filters.

**Entscheidung.** Die eng begrenzte Änderung bleibt auf dem Entwicklungszweig. Sie mildert große Anstiege bei schubweisem Nachschub mit geringen mittleren Zeitkosten in diesen Versuchen. Die Verluste in einzelnen Profilen und die zusätzlichen E-Rückpulse bleiben Teil der Gegenprüfung. Vorrang haben die sechs Fälle mit zusätzlichen Nullzielen, die einzelne lange X-Lücke sowie die zeitliche Zuordnung der E-Restschritte. Für eine pauschale Vergrößerung der Queue, eine frühere Freigabe des zweiten Platzes oder mehr Startverzögerung ergibt sich daraus keine Grundlage.

## Kosten und Prüfungen

Der geprüfte Push `f3eb2e0e0b90f65de5eb040e3f81317a1f583374` mit Git-Baum `8e207d8795acdc66962db3d728f7050bad8662e1` bestand [Firmware #2977](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50758934700/job/156633220584), [Native #1413](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50758934749/job/156633220225) und [Simulation #1933](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50758934635). Unter den 200 kanonischen Sketch-Eingaben je Board änderte sich gegenüber #2976 nach Entfernen der erzeugten ersten Zeile nur `MotionPlanner.cpp`. Beide Bauwege liefern dieselben Speicherwerte. Der reguläre Vergleich erklärt alle Abweichungen zwischen den Bauwegen dieses Pushs und enthält sechs Negativkontrollen. Alle 16 ELF- und HEX-Prüfsummen wurden aus den Archivmitgliedern neu berechnet.

| Board | Flash vor Auffüllung | Zunahme | Mit 256 Byte Auffüllung | Rest bis 253.952 | Statisches SRAM | Bedingter SRAM-Rest laut A73 |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 245.830 | 66 | 246.086 | 7.866 | 5.590 | 787 |
| RF2000 | 252.840 | 70 | 253.096 | 856 | 5.722 | 640 |
| RF2000v2 | 252.800 | 70 | 253.056 | 896 | 5.742 | 620 |
| RF2000-X44 | 247.632 | 66 | 247.888 | 6.064 | 5.590 | 774 |

Alle Werte in Byte. Die SRAM-Werte sind unverändert. Der bedingte Rest ist keine bestätigte Stackreserve. Bei 48 statt 40 Plätzen blieben unter denselben Annahmen im knappsten Fall rechnerisch 100 Byte übrig.

Die Hosttests bestätigen den Ablauf bei gleichzeitig voller Bewegungsqueue und vollem Befehlspuffer einschließlich Busy, geordneter Sendewiederholung, Empfangsüberlauf und M112. Dazu kommen 328 Wiederherstellungsfälle und die 144 Rückstaufälle für ASCII, V1 und V2. Der [Markerprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/a33e674b2fc38d8e7d4536d391849a02b097f583/tools/task0032-uart-marker.py) bestand auf allen acht Bildern. Der [DRV8711-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/a33e674b2fc38d8e7d4536d391849a02b097f583/tools/task0032-drv-broadcast.py) erfasst 34 indirekte Schreibstellen in der untersuchten Chipauswahl und erkennt alle 420 Mutationen. Sonstige indirekte Zugriffe bleiben offen.

Der [Vergleich der verlinkten Programme](https://github.com/Nibbels/Repetier-Firmware/blob/05b0c1fb5000ae9e779aaf888f87953374b54006/tools/task0032-filter-images.py) bestätigt je Board die 135 Quantisierungsfälle und die relative Form aller 13 Sprungtabellen mit 269 Zielen. Die 117 direkten Registerschreibstellen außerhalb des Statusregisters stimmen nach Verschiebung in Funktionsname, Position, Register, Instruktionsbytes und Zuordnung zur Laufzeit überein. Keine Umbenennung erforderlich. Die sechs gezielt veränderten Merkmale pro Board fallen auf. Diese Übereinstimmung mit #2976 ist ein relativer Vergleich unter den bisherigen Annahmen zu Speicher, Kontrollfluss und AVR-Aufrufkonvention.

**P0 bleibt bei 20 von 48.** Die vier gemeinsamen Prüfpunkte und je vier von elf pro Board sind erfüllt. Der [zusätzliche Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/a33e674b2fc38d8e7d4536d391849a02b097f583/tools/task0032-irq-events.py) benutzt den bestehenden Kontrollflussgraphen, prüft erreichte Befehlsbytes sowie Vektoren am ELF und berechnet Komponenten und Pfadkosten separat. Auf beiden Ständen bestätigt er alle 16 PWM-Kombinationen je Board. Er verwirft jeweils 48 verfälschte Berichte und 464 Änderungen am TX-Interrupt. Für den leeren TX-Puffer ergeben sich 54, für die Byteausgabe bis zu 80 Takte ohne Eintritt und verschachtelte Arbeit. Der historische Vergleich erwartet 68. Timer1 enthält je 116 zyklische Komponenten mit offener Gesamtlaufzeit gegenüber früher 25. Die Grenze bis zur nächsten Interruptfreigabe liegt im Graphen bei 1.383 Takten auf dem RF1000 und 1.378 auf den übrigen Boards. Eine Laufzeitgrenze für einen ganzen Timer1-Aufruf folgt daraus nicht. Die vorhandenen Freigabeprüfungen bleiben unverändert.

### Laufzeit auf GitHub

[Der schnellere Simulator](https://github.com/Nibbels/Repetier-Firmware/commit/cc68d88edd2ef0658ec292baf4b24929719514d1) und die Firmwareänderung teilen einen CI-Lauf. Die [vorherige Prüfung](Task0032-ci-runtime.md) des Simulators auf unveränderten Bildern bleibt die Kontrolle für identische Ergebnisse. Die 258 Hostbefehle und die Namen aller 259 Textprotokolle stimmen zwischen #2976 und #2977 überein. Alle vier Boards durchlaufen weiter je 48 Fälle der Advance-Prüfung.

| Abschnitt des Hauptjobs | #2976 | #2977 |
|---|---:|---:|
| Host bis zur Versionsabfrage | ca. 423 s | ca. 481 s |
| Host einschließlich der vier Builds | ca. 495 s | ca. 564 s |
| A73 | ca. 68 s | ca. 84 s |
| Unabhängige Interruptprüfung | ca. 131 s | ca. 175 s |
| Advance mit vier parallelen Boards | 1.211,995 s | 1.078,793 s |
| Erste bis letzte Protokollzeile | 35 min 27 s | 35 min 58 s |

Der Advance-Teil ist in dieser Stichprobe 133 s kürzer, der gesamte Job 31 s länger. Schon bis zum Beginn des letzten großen Prüfabschnitts für Bewegung und Transport vergehen rund 129 s mehr. Die ersten beiden Zeilen überschneiden sich. Die beiden Läufe verwenden unterschiedliche Runner und Firmwarebilder. Die Zahlen erlauben keine isolierte Zuschreibung. Die native Prüfung wartet auf das kanonische Archiv. Ihre Dauer wird nicht zum Hauptjob addiert.

## Gesicherte Referenzen

Die neuen Bilder werden für spätere Vergleiche der tatsächlichen Schrittabstände, der E-Einzelaufträge und der noch offenen Interruptkosten benötigt. Quelle ist `Nibbels/Repetier-Firmware` am oben angegebenen Push. ZIP-Größe und SHA-256 stimmen jeweils zwischen Actions, lokal überprüfter Datei, Upload und Rücklesung aus Nextcloud überein.

- [#2977 · 17422061286](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50758934700/artifacts/17422061286) · 92.170.821 Byte · `2ea7914b817afb25c22cbf0f65a5710eb5c69aea96fc82b444815b492f253c44` · [Rücklesung 50765095261](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/50765095261)
  `Repetier-Firmware-Archive/new-evidence/Task0032/canonical-2977-f3eb2e0e-artifact-17422061286.zip`
- [#1413 · 17421283714](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50758934749/artifacts/17421283714) · 31.412.697 Byte · `e94f10b33d11358cec06d02fe13a45e237c36357adf0405c9e8ad8ee91692b5f` · [Rücklesung 50765228214](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/50765228214)
  `Repetier-Firmware-Archive/new-evidence/Task0032/native-1413-f3eb2e0e-artifact-17421283714.zip`

| Board und Programm | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 ELF | `f8442a0179f27733faa40b3e41f40eeca027658b95d8770485e3b48e6d4806c6` | `89aa8f62f85b3d81a1d88cba3a8feefeb7ec7f3dc7a63f995efe8cc9eec76277` |
| RF1000 HEX | `c06a7f3342b0c8e009c17f47bb2435ba707031cc4496458666c7c1c5ebf2e88e` | `f83a19eec8d1ddbdcd7d41a0a894959b2928681a6cef29b9b5060535e1a269c5` |
| RF2000 ELF | `9b747dabbb1a1a77e4c5358d1945ac603065f225a08a0d4b24efc5d3480892d8` | `4ea8a6c5b09491a30357216f1cbe8bca3f6a1f5b1c9e5c909590ada2fbc25335` |
| RF2000 HEX | `36de7c163673f0f5a741bb64a7e09dbc13366a39047dc3394112cc0f65e5cdea` | `c6a8bd2cc0c17c6949dc7a908871d0275d4f0fd77267f412d218d58fafc83079` |
| RF2000v2 ELF | `f6568a72071c0f780115cc79a13505ccb191e8496e7d4a0aa6a3aa0b56e27332` | `b583c5651b31d65594f9b513012318c744e37aaf5e13a37e1875243e5fb858bd` |
| RF2000v2 HEX | `b1c9e39956c3cc4769e7e461081d110c3fb1b789bde125f637b9c03d722eb470` | `da2e26e1a54b6851565aecc2ca932f4d0234a893b2f01cc95bfe588a4a065ef0` |
| RF2000-X44 ELF | `088f555c16a59178ad529f70abd154bfa4ec75576c374e6e6129e8b557fa5f13` | `bed188c80cd6bb0f424cced1e7945ee4f8723644a58cef555a878189b9f0658f` |
| RF2000-X44 HEX | `701a8b7e20991d74791b313711dfdef3fe9c3fdb2ab21120600c26c8adfd4faa` | `6c2d3f1fb83d902ed6cd79d89d0d4fa80cb79711a968b2a2f9ba84c4d3d483ce` |
