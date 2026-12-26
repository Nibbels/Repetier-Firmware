# Task0032 · Nachschub, Flanken und Timer bei 98 mm/s

Stand 26. Dezember 2026. **Drei verbleibende Einträge reichten in beiden untersuchten Ablaufvarianten für einen flüssigen Anschluss. Bei zwei Einträgen wurde bereits auf null geplant, obwohl die Queue durchgehend belegt blieb.** Ein empfangenes `ok` garantiert weder einen flüssigen Übergang noch die rechtzeitige Veröffentlichung des neuen Eintrags. 98 mm/s bleibt der angeforderte Prüfpunkt. Die untersuchte Fahrt erreicht diesen Wert nicht.

## Vollständige Folgen

Das gemeinsame RF2000-Einzelprofil läuft mit X19 On oder X44 Auto, jeweils mit X45 Auto. Ausgangspunkt sind die [beiden engsten Paketphasen bei 98 mm/s](Task0032-98.md), 250.000 Baud, fünf offene Binary-V2-Befehle zu je 22 Byte und 127 Byte Kredit. Die Firmware läuft im AVR-Modell mit Heizlast. Auf die zusätzliche Hostabfrage und die Verschiebung um 316 Takte bei Paket 214 bzw. 222 folgt eine Pause vor N230 bzw. N238. Diese Befehle zählen bereits zum Sendefenster. Zum frühesten möglichen Sendebeginn waren noch 32 Einträge belegt. Es folgen vier weitere Pausen von 4, 8, 20 und 15 ms sowie zusätzliche Hostabfragen mit wechselnder Phase.

Die Zahlenpaare bedeuten **X19 / X44**. Die Pause in der zweiten Spalte beginnt an der frühesten zulässigen Sendezeit. Bei den ersten fünf Fällen startet das neue Paket einen CPU-Takt nach dem Erreichen der jeweiligen Belegung. Ein inneres Nullziel liegt vor, wenn der Planer eine Fahrt vor der letzten mit Endrate null abschließt. Der Abstand misst die letzte X-Flanke der alten und die erste der neuen Fahrt. Die beabsichtigte letzte Entleerung bei N270 ist aus den beiden Zählern ausgenommen.

| Fall | Pause in ms | Innere Nullziele | Zwischendurch leer in Takten | X-Abstand in Takten |
|---|---:|---:|---:|---:|
| Vier Plätze | 204,08 / 209,35 | 0 / 0 | 0 / 0 | 5.942 / 5.941 |
| Drei Plätze | 210,89 / 216,60 | 0 / 0 | 0 / 0 | 6.990 / 7.134 |
| Zwei Plätze | 217,56 / 223,62 | 2 / 2 | 0 / 0 | 48.879 / 48.879 |
| Ein Platz | 225,93 / 231,98 | 3 / 2 | 0 / 0 | 48.961 / 48.961 |
| Null Plätze | 243,46 / 249,53 | 3 / 3 | 49.594 / 49.887 | 100.048 / 100.048 |
| 43.500 Takte Vorlauf | 240,74 / 246,81 | 3 / 3 | 0 / 0 | 48.961 / 48.961 |
| 43.000 Takte Vorlauf | 240,77 / 246,84 | 3 / 3 | 5.361 / 4.508 | 55.033 / 54.959 |
| Neue Warteeinträge | 275,00 / 275,00 | 1 / 1 | 552.261 / 456.085 | 1.001.146 / 905.089 |

Bei vier Einträgen betragen die beiden geplanten Anschlussraten 3.036 und 3.037 Primärschritte/s, bei drei Einträgen 2.532 und 2.533. Die Raten an den 30- und 31-Schritt-Fahrten werden [getrennt quantisiert](../../Repetier/MotionPlanner.cpp). Bei einem Nullübergang sind beide exakt null. Weder ein solches Nullziel noch ein Abstand zwischen simulierten Pinflanken ist eine mechanische Messung.

**Alle 16 Läufe** bestätigen je 256 Aufträge, führen N15 bis N270 genau einmal aus und erreichen 9.606 X-Anstiege einschließlich Anfahrt sowie 896 E-Nettoschritte. Vorhalt und Saldo enden bei null. Es gab 8 bis 20 E-Rückpulse je Lauf, höchstens drei offene E-Schritte und keine X-Flanke vor ihrer programmierten Periode. N17 bis N269 ergeben im Mittel 28,78 bis 30,25 mm/s. Die schnellste Folgeperiode entspricht 37,55 mm/s. Die geringsten beobachteten UART-Reserven bleiben 61 / 59 Takte. Overflow wurde spätestens nach 1.027, PWM nach 596 Takten bedient. Die längste zusätzliche X-Verzögerung einschließlich Wiederanlauf beträgt 59.613 µs. Bei den 8.918 inneren X-Abständen je Lauf liegen mindestens 593 Takte über der programmierten Periode.

**Korrektur am Beobachter.** Nach 275 ms setzt die Firmware vier Warteeinträge vor die nächste Bewegung. Das V2-Modell muss diese Reservierung abseits des Schreibzeigers erkennen. Bei X19 werden danach alle vier bereits abgearbeiteten Plätze für N267 bis N270 erneut benutzt. [Der Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/low_supply.py) beendet die Sonderbehandlung pro Platz mit dessen Ausscheiden und prüft Folgebelegungen wieder vollständig. Bei X44 endet die Folge vor der Wiederverwendung. Zwischen erster geschützter Abfrage und Veröffentlichung sinkt dort die Belegung von vier auf drei. Die normale Prüfung auf vorzeitige Leerläufe bleibt aktiv. Nur die drei ausdrücklich provozierten Leerläufe pro Port fordern genau eine frühere Entleerung bei N229 bzw. N237.

## Zwei verschiedene Zeitfenster

[Die Teilversuche](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/supply_window.py) übernehmen den Zustand vor dem ersten neuen Byte. Alle fünf offenen Aufträge sind bereits gebucht, der Empfang ist leer. Verschoben werden die geplanten Leitungsereignisse aller fünf noch nicht begonnenen Pakete. Jeder Versuch endet nach dem logischen Abschluss des ersten neuen G1 im Vordergrund. [Die Gegenprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/refill_check.py) gleicht pro Port vier gewählte Verläufe mit unabhängigen vollständigen Ausführungen ab.

**Entleerung.** Referenz ist der Zeitpunkt ohne neuen Befehl, X19 bei 27.703.312 und X44 bei 28.600.478 Takten. Je Port wurden 193 Paketstarts von 0 bis 96.000 Takten davor in 500er-Schritten untersucht. Je 87 Verläufe erreichen zwischenzeitlich null, je 106 vermeiden dies. In 47 bzw. 49 Fällen lag die ACK-Veröffentlichung der Firmware vor der Entleerung. Die kleinste UART-Reserve allein im neuen Paket betrug 395 / 584 Takte.

Bei 43.500 Takten Vorlauf wurde die Bewegung noch 2.918 / 2.192 Takte vor dem tatsächlichen Ausscheiden des Vorgängers veröffentlicht. Bei 43.000 fehlten 5.361 / 4.508 Takte. In beiden Fällen sah der Host die Antwort **11.314 / 16.477 Takte vor dem Ausscheiden**, je Port exakt gleich früh. Die gleiche sichtbare Antwortzeit lässt offen, wann der Planer die Bewegung übernimmt. Diese zwei Punkte begrenzen das beobachtete Raster. Sie liefern keine universelle Mindestvorlaufzeit.

**Schutz der ersten beiden Einträge.** Der [Planer](../../Repetier/MotionPlanner.cpp) prüft die Belegung zuerst bei der Auswahl des Vorgängers und danach unter Interruptsperre beim Eintragen der Übergangsraten. Er darf den laufenden Eintrag und den möglicherweise schon reservierten Nachfolger nicht ändern. Die zweite Versuchsreihe verschiebt den Paketstart um dasselbe Raster vor dem Übergang von drei auf zwei Einträge. Zwei zusätzliche Kontrollpunkte pro Port treffen die vollständigen Läufe bei drei und zwei Einträgen.

| Geschützte Abfragen | X19 | X44 | Eintrittsrate der neuen Fahrt |
|---|---:|---:|---:|
| Schon bei der Auswahl zwei, kein zweiter Zugriff | 154 | 167 | 0 |
| Zuerst drei, bei der zweiten Prüfung zwei | 31 | 21 | 0 |
| Beide Male drei | 10 | 7 | 2.533 Schritte/s |

In allen 52 Fällen mit zwischenzeitlichem Wechsel blieb der geschützte Vorgänger unangetastet. Ein flüssiger Anschluss gelang im Raster zuerst mit 92.000 / 93.500 Takten Vorlauf vor dem Wechsel auf zwei, also 5,75 / 5,84 ms. Die UART-Reserve im untersuchten Paket betrug mindestens 440 / 326 Takte. **Diese Zeiten gelten für den jeweiligen Befehl und die konkrete Phase.** Weder drei belegte Plätze beim Senden noch eine einzelne Rückmeldung des Druckers garantieren einen Anschluss. Insgesamt wurden 776 Teilverläufe und 108 absichtlich fehlerhafte Auswertedaten geprüft.

## Mindestabstand der Primärflanken

Für eine durchgehend geplante XY-Fahrt mit E, ohne Z, kommen innerhalb derselben Fahrt **mindestens 496 Takte zur angeforderten Schrittperiode hinzu**. Der Nachweis nutzt die tatsächlichen Timer1-Aufrufgraphen aller vier ELF-Dateien. Er gilt für den ungekürzten Anker der Queue. Er erlaubt keinen Vorabzug bei der Planung.

| Kürzester Weg im AVR-Modell | X | Y |
|---|---:|---:|
| Timer1-Rumpf bis Ende des STEP-Setzens, ohne Richtungsbedingung | 381 | 386 |
| Dasselbe mit E-Bit und ohne Z-Bit | 469 | 474 |
| Ende des STEP-Setzens bis zum frühesten Beginn des TCNT1-Lesens | 27 | 25 |
| Zusatz für den untersuchten XY/E-Fall | 496 | 499 |

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/edge_floor.py) hält beim Durchlaufen des Graphen Rücksprungkontext und Interruptzustand auseinander. Er berechnet den kürzesten Weg mit den Kosten der jeweiligen Verzweigung und Übersprunglänge. Der unmittelbar gesperrte Zugriff auf das Richtungsbyte erzwingt im XY/E-Fall die Aktualisierung des E-Phasenstands auch vor einem Schritt ohne E-Buchung. Ohne Ladestelle, E-Test oder Phasenspeicherung ist die Flanke unter diesen Bedingungen unerreichbar. Lässt man die E-Bedingung weg, bleibt der kürzere Weg selbst ohne die Speicherung möglich.

Nach der alten Flanke zählt die Zeit bis zur Ankerlesung. [StepExecutor](../../Repetier/StepExecutor.cpp) addiert die neue Periode zum Anker. Bei einer Nullprobe nimmt er den späteren Zählerstand. [Timer1](../../Repetier/HAL.cpp) begrenzt zu knappes TOP nach oben und erhält bei einem bereits anliegenden Vergleich die komplette Wartezeit. Für aufgeteilte Zeiten gilt die [Restzeitrechnung](../../Repetier/CompareDeadline.h). Vor der nächsten Flanke kommt der Eintrittspfad hinzu. Eintrittskosten vor dem Rumpf, das inklusive TOP, weitere Wartezeit und verschachtelte Dienste bringen keine zusätzliche Gutschrift. Vorausgesetzt sind korrekte Vergleichsfristen und Zählerstände ohne Überlauf oder veralteten Anker, intakte Freigabe und derselbe durchgehende Bewegungsauftrag. An Segmentgrenzen, bei Abbruch, Übernahme oder direkter Bewegung gilt diese Rechnung nicht.

## Extruderdienst bei 98 mm/s

Der [Profiltest](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/profile98.py) prüft 256 absolute E-Ziele ab null mit E = i/80 mm, Faktor 1, Startrest null, Advance L20 und der tatsächlichen Schrittübernahme von [ExtrusionPlanner](../../Repetier/ExtrusionPlanner.h). Für die 0,20-mm-Folge mit 32 XY-Mikroschritten, 30 oder 31 Primärschritten, Anfahrt mit 1.402 und 25 mm/s E-Grenze ergibt sich innen T ≥ 1.072 + 496 = 1.568 CPU-Takte. Dabei wird der im Versuch oft niedrigere Geschwindigkeitsdeckel durch den Nachschub nicht benötigt. Der volle 98-mm/s-Sollwert ist eine Rechengrenze.

| E-Mikroschritte | E-Schritte/mm | E-Basis je G1 | I | B | Kleinstes T für 10 % bei 30 Schritten | Reserve bei 1.568 | Vorhalt maximal | Offener Saldo maximal | Nachführung / Abbau in Takten |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 | 140 | 1–2 | 72 | 8.961 | 722 | 58,62 % | 17 | 22 | 199.448 / 208.409 |
| 32 | 280 | 3–4 | 36 | 6.657 | 1.072 | 38,51 % | 34 | 39 | 264.489 / 271.146 |
| 64 | 560 | 7 | 18 | 5.505 | 1.551 | 11,02 % | 69 | 75 | 420.045 / 425.550 |

Die [Dienstbedingungen und der einzelne gehaltene Umkehrschritt](Task0032-e-tracking.md) bleiben bestehen. Die Nachführung gilt bis auf einen Schritt, solange der geforderte Stand in dieser Richtung bestehen bleibt. Der vollständige Abbau setzt freigegebenen Vorhalt, angefordertes Leeren und keine Neubuchungen voraus. Die drei Rechnungen nehmen jeweils eine feste Kalibrierung an. Der vollständige beheizte AVR-Lauf benutzt 280 E-Schritte/mm. Rückdruck, Schlupf und tatsächliche Schritttreue sind nicht modelliert.

Pro Linie gilt mit U = 8.388.608, Zusatzquote r in Q23, n Primärschritten und e E-Basisschritten die hinreichende Bedingung `10 B e (U+r) ≤ 9 T (n−1) U`. Für die Tabelle gilt r ≤ 419.431 mit durchlaufendem Rest. Für [gültigen automatischen Fade](Task0032-ecmp-rounding.md) mit [gültiger Geometrie](Task0032-mesh-ownership.md) liegt die Grenze bei 419.430. Erneut geprüft sind je Bild die sieben Helferblöcke, 701 Konvertierungen und 637 Geometriepaare. Beliebige manuell gesetzte oder ungültig hergeleitete Quoten sind davon nicht erfasst. Eine achte Buchung bei 30 Schritten oder voller ECMP-Zuschlag bei sieben Buchungen verfehlen die 10-%-Bedingung für I = 18. Das ergibt für sich noch keinen Schrittverlust.

### Kurze XY-Fahrten und Diagonalen

Das [Geometrieraster](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/xy98.inc) prüft 65.959.488 Kombinationen der Rechenfunktionen auf dem Host. Es umfasst n = 2 bis 64, zweite XY-Achse 0 bis n, e = 1 bis n−1, alle sechs E-Werkskalibrierungen, drei XY-Auflösungen, Belegung 0 bis 40 und F5880 bei 100 %. Beim Gleichstand mit E würde E zur Hauptachse und der Flankennachweis entfiele. Verwendet werden die absoluten Schritte nach Rundung, die beiden Wurzelfunktionen, die tatsächliche Vorschubstreckung und die ganzzahlige Intervallbildung. Weitere Begrenzungen dürfen die vorbereitete Rate nur senken. Für 16 / 32 / 64 XY-Mikroschritte sind die kleinsten angeforderten Intervalle 2.143 / 1.071 / 535, die höchsten Raten 7.466 / 14.939 / 29.906 und die kleinsten programmierten Perioden 2.144 / 1.072 / 536.

Die Tabelle gibt die größte ganze E-Basiszahl mit mindestens 10 % Reserve für das Einzelprofil bei 32 XY-Mikroschritten und r ≤ 419.431 an. Eine Null bedeutet, dass schon eine Buchung diese hinreichende Einzelbedingung verfehlt.

| E-Mikroschritte | n = 7 | 8 | 15 | 16 | 30 | 31 | 38 | 61 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 | 0 | 1 | 2 | 2 | 4 | 4 | 5 | 8 | 9 |
| 32 | 1 | 1 | 2 | 3 | 5 | 6 | 7 | 12 | 12 |
| 64 | 1 | 1 | 3 | 3 | 7 | 7 | 9 | 14 | 15 |

Pro Bild, XY-Auflösung, E-Intervall und Quote wird für jede Länge auch die erste nicht mehr gedeckte Zahl geprüft. In 72 getrennten Familien sind das 4.536 Grenzen. Für jede Familie untersucht die [Teilfensterrechnung](Task0032-98.md#wie-viel-e-dienst-bleibt-bei-98-mms) alle gedeckten Paare aus n und e, einschließlich beliebiger Wiederholung innerhalb der Familie. Zwischen Linien wird keine Zeit gutgeschrieben. Über alle Familien liegen die Grenzen höchstens sieben Schritte über dem jeweils separat nachzuweisenden maximalen Vorhalt. Für die Kombination mit voll zulässigem ECMP reichen bei n = 30 im Einzelprofil mit 32 XY-Mikroschritten nur 2 / 3 / 3 Basisschritte. Die Werte sind keine neuen Firmwaregrenzen.

## Timer0 während Wartephasen

Die [bisherige Rechnung](Task0032-98.md#kurze-und-aufgeteilte-timerintervalle) gilt weiter. [WAIT_BOUND](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/intervals.py) lässt zusätzlich das 1.280-Takte-Warten auf den E-Rest einer aktiven Fahrt sowie passive Aufrufe über den Leerlaufpfad zu. Darunter fallen auch Warten auf weitere Befehle und die Rückgabe eines noch blockierten Eintrags, sofern die folgenden Bedingungen erfüllt sind.

Jeder betroffene Timer1-Aufruf muss als Ganzes in eine der Klassen fallen. Für passive Aufrufe fordert der Prüfer den Leerlaufpfad ohne neuen E-Timerstart und ohne verbleibenden aktiven Eintrag. Nach einem regulär beendeten Segment ohne Übernahme gibt `updateAdvanceSteps(move,0)` den Vorhalt vollständig frei. Bei anfangs null Vorhalt und unverändertem Besitzer hat die spätere Leerlauffunktion hier nichts mehr freizugeben. Ein aktiver E-Warteaufruf darf seinen Eintrag behalten. Sein Pfad enthält keinen E-Neustart.

Die Reihenfolge der Pfade ist wesentlich. Ein Leerlaufende ohne aktiven Eintrag kann unmittelbar danach nur über das Leerlauf- oder CMP-Tor beginnen. Allein Timer1 aktiviert einen Queue-Eintrag. Der Vordergrund kann zwischen den Aufrufen Einträge veröffentlichen, setzt dabei aber den aktiven Zeiger nicht. Für einen verbleibenden aktiven Eintrag bleibt das Folgestück unbeschränkt durch diese Zusatzregel. Ohne die Unterscheidung ergeben sich auf den beiden Zweifachbildern rechnerisch bis zu 4.345 Takte für eine PWM-Frist von 4.032. Die getrennte Rechnung bewahrt die Grenzwerte und das gemeinsame Budget für Interrupt-Rückkehr und Vordergrund.

| Bild | PWM bei I = 18–254 | Overflow | PWM bei I ≥ 255 | Overflow |
|---|---:|---:|---:|---:|
| RF1000 | 3.866 / 3.198 / 1.037 | 11.973 | 3.705 / 2.386 / 0 | 10.278 |
| RF2000 mit einem Hotend | 3.817 / 3.289 / 1.106 | 11.931 | 3.755 / 2.485 / 0 | 10.342 |
| RF2000 und RF2000v2 | 4.005 / 3.916 / 1.832 | 12.910 | 4.021 / 3.049 / 290 | 11.107 |

PWM nennt die Obergrenze bis zum neuen Vergleich mit null, einem oder zwei vorherigen B-Flags. Null schließt die jeweilige Überlappung aus. Alle Angaben sind CPU-Takte. Die Fristen bleiben strikt unter 4.032 und 16.384. Es gelten weiterhin die Bedingungen für Takt, EEPROM-Zugriffe, Timer-Besitzer, vorherige Fristen und festes I. Die folgende Erweiterung deckt einen bestimmten abgewiesenen Schritt ab. Eine Vorhaltfreigabe mit E-Neustart im Leerlauf, Werkzeugwechsel, Abbruch, Fehlerübernahme und der gemeinsame UART-Nachweis bleiben separat.

## Abweisung eines E-Schritts und Rückkehr

**Mit Advance.** Die [Annahmeprüfung](../../Repetier/ExtrusionOutput.h) reserviert vor einer neuen Basisbuchung Platz für zwei Schritte. Sie vergleicht den nominellen Saldo q = ausstehende Schritte − Vorhalt mit 16.382 vorwärts bzw. −32.765 rückwärts. Für normale Hostbewegungen mit vorbereitetem Gain ≤ 32.768 und Rate ≤ 31.250 kann der Vorhalt 15.625 nicht überschreiten. Bei einer Absenkung kann die Bruchteilregel höchstens den alten Wert erhalten. Startsaldo und Vorhalt sind null.

Unter der oben getrennt geprüften Ankunfts- und COMPA-Dienstbedingung gilt in jeder der 72 Familien |Saldo| ≤ 15.625 + 7. Somit liegt q zwischen −31.257 und 15.632. Für das konkrete 0,20-mm-Profil bei 64 E-Mikroschritten gilt sogar −144 bis 75. In diesem Bereich kann die Zweischrittreserve keine Buchung abweisen. Entscheidend ist der Zustand **vor** einer möglichen ersten Abweisung. Das bisherige Präfix erfüllt den Ankunftsvertrag, in einer Pause kommt keine Buchung hinzu. Die [COMPA-Zulassung](../../tools/task0032/advance_service.py) benutzt die gesondert berechneten Masken und die nächste Öffnung für den E-Dienst. Deren Randbedingungen müssen während des gesamten Zeitfensters gelten. Sie folgt nicht aus einem bereits als durchgehend angenommenen PWM-Verlauf.

Der [Quellentest](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/admission.inc) durchläuft in der deaktivierten Zeitgeberkonfiguration für jeden Vorhalt von 0 bis 15.625 sämtliche q von −32.767 bis 16.384. Alle 768.049.152 Wertepaare liefern in beiden Richtungen die erwartete Entscheidung, einschließlich der unmittelbar abgewiesenen Nachbarn. Dieser arithmetische Test allein begrenzt keine Ankünfte.

**Ohne Advance.** Schon ein einzelner offener Schritt sperrt die nächste Basisbuchung. Im Registermodell wurden je Zeitpreis 49.920 Fälle mit einem und zwei Schritten, beiden Vorzeichen, kaltem, noch laufendem und ausgelaufenem Zeitgeber, 64 Phasen, 13 Intervallen von 18 bis 509 sowie Veröffentlichungen vor, auf und nach der Flaggrenze geprüft. Die Zulassung bleibt bis zum Ausgleich in beiden Richtungen geschlossen. Danach ist sie wieder offen. Die letzte Sperrzeit bleibt für die physische Pulsfolge wirksam. Bei I = 36 lagen die längsten gemessenen Zeiten bis zur Freigabe bei 19.100 / 19.488 / 20.747 Takten für R = 4.096 / 4.225 / 4.673. Der Zeitpunkt des nächsten tatsächlich ausgeführten Timer1-Schritts ist darin nicht enthalten. Die 1.557.504 Übergaben und 527.360 Folgetests bestehen weiter.

### Timergrenzen mit Wiederholung

[RETRY_BOUND](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/intervals.py) umfasst außerdem den schnellen Rückweg bei fehlender E-Kapazität auf einem bereits aktiven Eintrag. Der [Schrittausführer](../../Repetier/StepExecutor.cpp) kehrt vor der Basisbuchung und jeder Änderung der Schrittphase mit 512 Takten zurück. Der Pfad behält den aktiven Eintrag, startet keinen E-Dienst und erreicht die kurze Vergleichsprogrammierung. Die 512 Takte sind die angeforderte Verzögerung. Sie sind keine Obergrenze für die reale Laufzeit.

1. Die Anfangs-, End- und inneren Stücke des Rückwegs passen in die bisherigen Teilgrenzen. Ein vollständiger neuer Aufruf kann aber bereits nach zwei offenen Instruktionen zurückkehren. Deshalb zählt er getrennt mit höchstens 734 eigenen Takten und zehn Eintrittstakten. Pro vollständiger Wiederholung sind mindestens zwei verschachtelte Rückkehrmöglichkeiten verbraucht. Im Vordergrund kommt eine Rückkehrmöglichkeit hinzu.
2. Bei I von 18 bis 254 passt ohne PWM höchstens eine A-Auswahl in einen neuen Timer1. Jede vollständige Wiederholung verbraucht damit mindestens einen B-Dienst. Vor der ersten Wiederholung kann kein passives Ende liegen. Die vorherige Aktivierung müsste sonst zunächst selbst vollständig zurückkehren. Dafür reichen die offenen Instruktionen nicht.
3. Bei I ab 255 erlaubt ein kurzes Schlussstück einmal ein enges A-Paar. Ein weiterer solcher Abstand verlangt ein volles 254er-Stück mit mindestens 16.422 Takten. Das passt nicht mehr ins betrachtete Fenster. Wird die Ausnahme für eine vollständige Wiederholung benötigt und sind alle B-Dienste verbraucht, bleibt höchstens eine A-Auswahl für den neuen Anfang. Für die erste PWM-Frist ohne B-Vorgänger kann dem Paar kein weiterer A-Dienst vorausgehen. Nach seiner zweiten Auswahl reichen selbst das vollständige Wiederholungsbudget, die Rückkehr zum Vordergrund und der nächste Anfang ohne zusätzliche verschachtelte Rückkehr nicht für die 2.726 Takte bis zu einem dritten A-Dienst. Die Grenzen für weitere Zeitfenster verwenden die ursprünglichen Vorgängerbedingungen.

| Bild | PWM bei I = 18–254 | Overflow | PWM bei I ≥ 255 | Overflow |
|---|---:|---:|---:|---:|
| RF1000 | 3.866 / 3.198 / 1.777 | 14.850 | 3.705 / 2.573 / 1.033 | 13.567 |
| RF2000 mit einem Hotend | 3.817 / 3.289 / 1.848 | 14.894 | 3.755 / 2.680 / 1.119 | 13.637 |
| RF2000 und RF2000v2 | 4.005 / 3.916 / 2.574 | 15.787 | 4.021 / 3.228 / 1.752 | 14.393 |

Unter diesen Bedingungen bleiben für das Einzelprofil mindestens **215 Takte bis zur PWM-Frist und 1.490 Takte bis zur Overflow-Frist**. Bei beiden Zweifachbildern sind es mindestens elf bzw. 597. Die jeweilige kleinste Differenz kann aus einer anderen Intervallklasse stammen. Eine Wiederholung wegen der physischen Z-Sperre, ein externer Neustart oder ein bisher nicht klassifizierter Übergang ist gesondert zu behandeln.

## UART während der E-Wiederholung

**Der erste Leseabschluss ist nur ein Teil der Prüfung.** Beim gemeinsamen RF2000-Bild erreicht die Rechnung für eine schnelle E-Abweisung mit einer einfachen PWM bis zur ersten UDR-Lesung 1.257 von 1.280 Takten. Die Rückkehr aus diesem RX-Interrupt kann bis Takt 1.310 dauern. Dann können schon zwei weitere Bytes angekommen sein. Deshalb prüft der [UART-Test](https://github.com/Nibbels/Repetier-Firmware/blob/c93d62068270aed8bde2d26b3b00f3a6a089693b/research/task0032-ports/rx_chain.py) zusammenhängende Folgen bis zur Rückkehr vor dem nächsten möglichen Byte. Die Ergebnisse sind Obergrenzen unter den folgenden Bedingungen. Die tatsächlich beobachteten 59 Takte im Heizlauf betreffen andere Zeitfenster.

### Welche Fälle abgedeckt sind

Bei 250.000 Baud und 8N1 liegen die Byteenden mindestens 640 CPU-Takte auseinander. Zu Beginn ist RX eingeschaltet, ohne älteres Byte und ohne früheren RX-Dienst. Das erste Byte endet an beliebiger Stelle im angegebenen Timer1-Aufruf, auch während eines eingeschobenen Interrupts. Der Test berechnet für jedes Byte die Zeit bis zur UDR-Lesung und bis zum Ende des zugehörigen RX-Interrupts. Die Lesung muss strikt vor dem übernächsten Byte fertig sein. Endet das nächste Byte genau bei der Rückkehr, zählt es noch zur Folge.

Die Bedingungen von [RETRY_BOUND](#timergrenzen-mit-wiederholung) gelten weiter. Zusätzlich muss das Hauptprogramm nach jeder Rückkehr bei anstehendem Empfang binnen sechs Takten wieder einen Interrupt zulassen. Das ist eine eigene Voraussetzung. Eine beliebige Folge gesperrter Befehle erfüllt sie nicht automatisch. Die vorliegende Rechnung setzt fehlerfreien Timerbetrieb ohne überlaufende Fristrechnung, Besitzerwechsel, direkte Bewegung, EEPROM- oder Flash-Wartezeiten voraus. Eine Schutzabschaltung hat Vorrang.

- Bei **Abweisung** können im aktiven Eintrag keine zwei E-Plätze reserviert werden. Der Aufruf gibt 512 zurück. Das ist ein Rückgabewert und kein Abstand zwischen zwei Interrupts.
- Bei **E-Rest** ist der letzte logische Schritt abgearbeitet. Ohne Advance sind noch nominelle E-Pulse offen. Die Abfrage gibt 1.280 zurück. Bei **fortgesetztem E-Rest** folgen ausschließlich weitere solche Abfragen oder CMP-Fortsetzungen.
- **Flag frei** bedeutet, dass beim Prüfen nach der ersten TOP-Änderung kein altes Vergleichsflag ansteht. Spätere Änderungen dürfen es wieder vorfinden. Der Zusatz **X/E** beschränkt alle folgenden Timer1-Aufrufe auf schnelle Abweisungen, CMP-Fortsetzungen oder die bereits erfassten Bewegungspfade mit tatsächlicher X-Flanke, gesetztem E-Bit und gelöschtem Z-Bit. Der [Flankentest](https://github.com/Nibbels/Repetier-Firmware/blob/c93d62068270aed8bde2d26b3b00f3a6a089693b/research/task0032-ports/edge_floor.py) prüft die beiden Richtungsentscheidungen am AVR-Code.
- Die Konkurrenz gilt für die **gesamte Folge**. Jede genannte Quelle tritt höchstens einmal auf. Auch ein bereits laufender Dienst zählt voll. A ist COMPA, O der Timer0-Überlauf und T ein bereits laufender TX-Dienst. Basis-PWM enthält keines der vier Zusatzereignisse. Einfache PWM erlaubt höchstens eines aus Heizrahmen, Kompensation oder Tasten. PWM ohne ADC erlaubt auch die erreichbaren Kombinationen dieser drei Ereignisse. Eine ADC-Veröffentlichung ist in diesen Tabellen ausgeschlossen.

### Ergebnisse für das gemeinsame RF2000-Bild

Alle Zeiten zählen ab Ende des ersten Bytes. Die letzte Spalte nennt die späteste RX-Rückkehr, falls die ganze angegebene Folge eintritt.

| Anfang und Bedingungen | Konkurrenz | Kosten | Obergrenzen der UDR-Lesungen in Takten | Letzte Rückkehr |
|---|---|---:|---|---:|
| Abweisung | Einfache PWM | 510 | 1.257 / 1.550 / 2.335 / 2.615 / 2.908 | 2.961 |
| Abweisung | A | 262 | 1.009 / 1.302 / 2.087 / 2.367 | 2.420 |
| Abweisung, Flag frei | PWM ohne ADC | 578 | 1.137 / 1.445 / 2.403 / 2.683 / 2.976 | 3.029 |
| Abweisung, Flag frei, X/E | A und O | 349 | 1.130 / 1.703 / 2.045 / 2.325 | 2.378 |
| Abweisung, Flag frei, X/E | Basis-PWM und O | 411 | 1.192 / 1.765 / 2.107 / 2.387 | 2.440 |
| E-Rest | PWM ohne ADC | 578 | 978 / 1.253 / 2.211 / 2.309 | 2.362 |
| Fortgesetzter E-Rest | PWM ohne ADC und O | 665 | 1.187 / 1.279 / 1.371 | 1.424 |
| Fortgesetzter E-Rest | Einfache PWM, O und T | 687 | 1.215 / 1.307 / 1.964 / 2.056 | 2.109 |

Für die erste Zeile gilt auf RF1000 eine Obergrenze von 1.256, auf RF2000 und v2 mit zwei Hotends von 1.270 Takten. Alle acht Fallgruppen bestehen auf allen vier Bildern. Die Namen der Prüffälle und die Eingaben stehen im [Diagnosezweig](https://github.com/Nibbels/Repetier-Firmware/blob/c93d62068270aed8bde2d26b3b00f3a6a089693b/research/task0032-ports/README.md#uart-chains-during-e-retries).

### Bereits belegter Empfangspuffer

Hier startet die Uhr **am Ende des zweiten Bytes**. Ein älteres Byte ist noch ungelesen. Ein eingeschobener Dienst unterbricht gerade den jeweiligen Timer1-Aufruf. Bis zum Ende der Folge gibt es außer RX und den zulässigen Timer1-Aufrufen keine weitere Konkurrenz. Das erste Byte muss vor Takt 640 und das zweite vor Takt 1.280 gelesen sein. Der laufende Dienst muss inklusive seiner Rückkehr spätestens nach den folgenden Restzeiten fertig werden.

| Unterbrochener Aufruf | Höchstens verbleibende Takte auf allen vier Bildern |
|---|---:|
| Abweisung, altes Flag möglich | 86 |
| Abweisung, Flag frei | 298 |
| E-Rest, altes Flag möglich | 278 |

Im ersten Fall belegen Timer1 und Hauptprogramm zusammen höchstens 520 Takte bis zur RX-Auswahl. Mit 86 Takten Rest und 33 Takten bis zum Lesen sind das 639. Bei einer einfachen PWM mit bis zu 510 Takten auf dem Einzelprofil genügen also 424 bereits verstrichene Takte. Es folgt daraus keine Aussage, dass die PWM beim zweiten Byte immer so weit ist. Der Test versagt an jeder berechneten Grenze mit einem zusätzlichen Takt. Das zeigt, wo die Abschätzung endet. Es belegt keinen tatsächlichen Byteverlust.

### Wie die Zeitgrenze entsteht

1. Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/c93d62068270aed8bde2d26b3b00f3a6a089693b/research/task0032-ports/intervals.py) verwendet dieselben Timer1-Graphen wie die Timer0-Rechnung. Für PWM berechnet er die Ereigniskombinationen mit einem eventuell schon gesetzten TOV3 und höchstens einem weiteren Überlauf. Die spezifische Obergrenze über alle PWM-Ereignisse einschließlich ADC beträgt im Einzelbild 1.104 Takte. Für die Timer0-Prüfung bleiben die bisherigen umfassenderen Kosten bestehen.
2. Solange RX ansteht, kann Timer1 an einer offenen Stelle nur nach einem anderen Interrupt weiterlaufen. Je Rückkehr wird eine solche Instruktion erlaubt. Am Anfang wird entweder der gesamte noch mögliche Eintritt berechnet oder eine bereits laufende beziehungsweise wiederaufgenommene Instruktion. Jede Rückkehr ins Hauptprogramm bekommt ein eigenes Zeitbudget.
3. Der geprüfte Weg nach der Timerprobe dauert höchstens 115 Takte inklusive Rückkehr. Der nächste neu gesetzte Vergleich liegt mindestens 128 Takte nach der Probe. Auch mit sechs weiteren Takten kann nur ein altes Flag sofort wieder Timer1 auswählen. Dann erzwingt die gespeicherte Restzeit eine CMP-Fortsetzung. Mit einem dazwischen ausgeführten Dienst bleiben auch reguläre Folgeaufrufe möglich. Eine vollständige neue Abweisung verbraucht mindestens zwei eingeschobene Dienste. Die übrigen erfassten neuen Aufrufe können mit bis zu sieben offenen Instruktionen nicht zurückkehren.
4. Zum längsten zulässigen Timer1- und Hauptprogrammanteil kommen die Konkurrenzkosten, je 86 Takte für frühere RX-Dienste und 33 Takte bis zur aktuellen Lesung oder 86 bis zur Rückkehr. Für die Lesungen gelten nacheinander die strikten Fristen 1.280, 1.920, 2.560 Takte und so weiter. Die Prüfung bricht ohne Nachweis ab, falls die Folge das errechnete Fenster überschreitet.

**Grenze des Ergebnisses.** Bei der schnellen Abweisung mit möglichem altem Flag reichen die 532 verfügbaren Takte für einen einfachen PWM-Dienst. Die allgemeinere Kombination ohne ADC kann 578 Takte auf dem Einzelbild beanspruchen. Auch A und O zusammen sind mit freiem Flag erst unter der zusätzlichen X/E-Bedingung in dieser Rechnung abgedeckt. Bei fortgesetztem E-Rest mit O und T darf die PWM nicht beliebig lange dauern. Die Gegenprobe mit maximaler ADC-Last schließt die Rechnung nicht.

## Was aus der Vorschubkorrektur wurde

Der [Hostvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/pace_study.py) verwendet den echten Planer und die idealisierte Timerbedienung des [bestehenden Replays](../../research/task0044-lookahead/trace_replay.py). Geändert wurden nur temporäre Testkopien. Verglichen werden der bisherige Stand, die [vorschubunabhängige Mindestdauer](Task0032-low-depth.md) mit 1.536 Takten je Primärschritt als Eingang der früheren Formel, eine zusätzliche Schätzung aus dem ersten Nachschubintervall auch bei zwei Einträgen und beides zusammen. Die Zeitschranke ist auf gewöhnliche kurze XY-Hostbewegungen ohne Z bei null oder einem Eintrag begrenzt.

Je Variante 96 gleich lange positive G1 pro Lauf, 8 / 16 / 30 / 31 / 38 / 64 X-Schritte, F600 / F3600 / F5880, E = X-Weg/16, 280 E-Schritte/mm, Advance L20. Abstände ab voriger Veröffentlichung 1,1 / 4 / 12 / 20 ms, Zusatzpausen 0 / 64 / 80 / 150 ms nach je 2 / 4 / 8 / 16 Befehlen. Der erste G1 beginnt ohne Vorfüllung. Die vier identischen Eingaben ohne Zusatzpause dienen der Wiederholungsprüfung. Damit ergeben 1.152 Läufe je Variante 936 unterschiedliche Fälle, davon 312 bei 98 mm/s. X- und E-Endstände stimmen überall überein.

Die Zahlen nennen Fälle mit Verschlechterung gegenüber dem bisherigen Stand, jeweils **alle / davon bei 98 mm/s**. Die Zeit bezieht sich auf den größten relativen Anstieg bis zum letzten Bewegungsende.

| Variante | Mehr Leerläufe | Mehr innere Nullziele | Mehr E-Rückpulse | Mehr Zeit maximal | Bestehende Mischprofile |
|---|---:|---:|---:|---:|---|
| Mindestdauer | 24 / 9 | 84 / 42 | 145 / 116 | 31,42 / 11,50 % | bestanden |
| Frühere Schätzung | 42 / 18 | 101 / 43 | 70 / 24 | 33,79 / 11,54 % | Wechselprofil verfehlt |
| Beides | 56 / 23 | 144 / 71 | 166 / 120 | 31,42 / 11,54 % | Wechselprofil verfehlt |

Bei 16 Schritten, F3600, 4 ms und 80 ms zusätzlich nach jedem zweiten Befehl reduziert die Mindestdauer die Leerläufe von fünf auf einen, verlängert die Zeit aber um 29,14 %. Bei 30 Schritten, F5880, 12 ms und 64 ms zusätzlich nach jedem 16. Befehl entsteht ein neuer Leerlauf. Beide Varianten mit früherer Schätzung erzeugen im [Wechselprofil](../../research/task0044-lookahead/mixed_refill.py) 31 statt höchstens 29 Rückpulse und überschreiten 26.200.000 Takte. **Alle drei Varianten verworfen.** Die umgekehrte Vorschubwirkung bleibt offen. Der Schutz der beiden vordersten Einträge und die Prüfgrenzen bleiben erhalten.

## Reproduktion und offene Arbeit

[Anleitung und exakte Einstellungen](https://github.com/Nibbels/Repetier-Firmware/blob/3491e33410f6ed2cfbcac7c30e6c68c7f134ffbf/research/task0032-ports/README.md#low-supply-at-98-mms) im vorhandenen Diagnosezweig. [Archiviertes Arduino-Paket aus #2988](Task0032-p0-ownership.md#gemeinsames-einzelprofil-am-26-dezember-2026) von `ce532c78757fd675aa8905cb166600bee2ee52e3`, SHA-256 `d54c0c85719cac0ee9d306e1fd1dc7a2a3d04f938aa0f8cca69046e920d152ef`. ELF-SHA-256 des Einzelprofils `4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb`. [Beobachter](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2). Die [16 ELF- und HEX-Vergleiche zu #2989](Task0032-ack-phase.md#integrationsnachweis-vom-26-dezember-2026) gelten weiter. Zusätzlich liefen die bisherigen 5.760 Paketphasen und 13 Komplettprotokolle erneut durch den Auswerter. Keine neue Firmware, keine neue Freigabe und kein neues Abnahmeartefakt.

Als Nächstes die tatsächliche Restlaufzeit des PWM-Dienstes bei belegtem FIFO mit Timer1 und den Sperrzeiten des Hauptprogramms verbinden. Insbesondere fehlen die gemeinsame ADC-Veröffentlichung und längere Vordergrundsperren. Die engsten gemessenen 59 Takte sind keine allgemeine Untergrenze. Für die gemeinsame Rechnung fehlen weiter UART und Vordergrund über beliebige zulässige Zeitfenster, Kalibrierungs- und Besitzerwechsel, die übrige Bewegungsdomäne und die abschließende unabhängige Prüfung. [H1 bis H4](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) bleiben offen.
