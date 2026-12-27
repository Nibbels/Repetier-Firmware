# Task0032 · Nachschub, Extruder und Timer im Solo-Druck

**Stand 27. Dezember 2026.** Für RF2000-X44 mit einem Vulcano und X44 Auto ist die erste Empfangsfrist bei einer Sendepause vor N238 zwischen 0 und 500 ms jetzt für jeden CPU-Takt geprüft. Der Extruder kann bereits bei zwei belegten Plätzen die Richtung wechseln. Die vier untersuchten Änderungen des Anlaufs erzeugen zusätzliche Leerläufe und bleiben verworfen. [Task0032 und Task0039](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) sind weiter in Arbeit. Kein Druckerversuch.

Alle Messungen verwenden den AVR-Simulator oder ein ausdrücklich genanntes Hostmodell. Die verknüpften Analysen verwenden [Arduino #2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778279) auf `1b16d0320fe91624862b47eaf07987b5c74c0f00`. Die [Prüfsummen und Wiederholungsanweisungen](Task0032-m400.md#task0039-und-reproduzierbare-eingaben) gelten weiter. Die 32 verglichenen Anwendungen und Wiederherstellungsdateien von Arduino #2996 und nativ #1432 sind bytegleich mit den archivierten Vorgängern. Die [Softwareprüfung P0](Task0032-m400.md#bestätigung-des-prüferstands) bleibt bei 48/48 mit 366 Gegenproben. Diese Ergänzung ändert weder die Firmware noch die CI.

## Sendepause und Empfang

Die [neue Zeitprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/31a2c985c070338ed062b77d2f1ab73b3d39c4c1/research/task0032-ports/solo_rx_windows.md) wiederholt die [Druckfahrt ab Bootloader](Task0032-m400.md#durchgehende-druckfahrt) mit 256 binären G1 zu je 0,2 mm bei angeforderten 98 mm/s. Bei 250.000 Baud kann ein Byte alle 640 CPU-Takte eintreffen. Der Sender hält höchstens fünf Pakete offen. Die erste Ankunft darf sich nach einem unveränderten Anfang verschieben. Danach beginnt jede Probe wieder am unveränderten Verlauf.

Für die erste Übertragung von N238 reichen die erlaubten zusätzlichen Verzögerungen von null bis 8.000.000 Takten. Die Rechnung wertet jede Stelle aus, an der der Prozessor RX auswählen kann. Einschließlich der übrigen G1 und nach Zusammenfassung gleicher Anfänge bleiben 8.336.116 verschiedene Kombinationen aus bereits empfangenen Bytes mit ihren Zeiten und der nächsten Ankunft. Der größte Abstand vom Byteende bis zum Lesen von UDR0 beträgt 1.054 Takte oder 65,875 µs. Bis zur Grenze von 1.280 Takten bleiben 226 Takte oder 14,125 µs. Bereits belegte Empfangsplätze sind berücksichtigt.

| Zusatzpause vor N238 | Höchstes Alter eines Bytes | Zeitlagen mit ganzem N238 | Letzter Z-Anstieg vor M114 | Letzter E-Anstieg vor M114 |
|---|---:|---:|---:|---:|
| 124,13025 ms | 983 | 951 | 749.452 | 20.683 |
| 230,6261875 ms | 1.054 | 1.022 | 863.556 | 20.148 |

Alle Zeiten außer den Pausen sind CPU-Takte bei nominal 16 MHz. Die zwei neuen vollständigen Fahrten erreichen die vorhergesagten Wartezeiten exakt. In beiden stimmen 5.734 empfangene Bytes, alle 259 binären Bestätigungen, die Befehlspositionen und die letzte Bilanz mit X 7.802, Y 0, Z 254 und E netto 896. Zusätzlich wurden 1.973 Lagen von N238 bis zur letzten Lesung des Pakets nachgespielt. Das sind 43.406 geprüfte Bytes. Die beiden vollständigen Fahrten enthalten jeweils die erste dieser Lagen.

In [22.628 verschiedenen Zeitlagen](https://github.com/Nibbels/Repetier-Firmware/blob/31a2c985c070338ed062b77d2f1ab73b3d39c4c1/research/task0032-ports/solo_rx_windows.md#übernahme-des-folgebytes) kann das zweite Byte bereits beim Austritt aus dem ersten Empfangsdienst vorliegen. Davon betreffen 20.419 den Beginn von N238. Das zweite Byte bleibt im selben Paket, wird spätestens nach 498 Takten gelesen und sein Dienst endet nach höchstens 547 Takten. Damit bleiben mindestens 93 Takte bis zum frühestmöglichen dritten Byte. Die vier Referenzverläufe stimmen nach jedem Prüfdurchlauf bytegenau mit den ursprünglichen Spuren überein. Alle 15 veränderten Kontrollen werden abgewiesen.

Das [Senden innerhalb von Timer1](https://github.com/Nibbels/Repetier-Firmware/blob/31a2c985c070338ed062b77d2f1ab73b3d39c4c1/research/task0032-ports/solo_rx_windows.md#senden-innerhalb-von-timer1) wurde an 1.128 verschiedenen TX-Eintritten mit 80.450 Verschiebungen untersucht. Nur 1.008 davon passen zur Sendeberechtigung des nächsten G1-Bytes. Alle 20.789 Lesungen bis zum jeweiligen Paketende bleiben bei höchstens 608 Takten. Keine dieser 1.008 Lagen trifft die sechs Adressen, die zusätzlich eine Bedingung für COMPA benötigen. Die [256 offenen Rückkehradressen](Task0032-m400.md#gleichzeitiges-senden-und-empfangen) bleiben deshalb für andere Eingangsgeschichten gesondert zu prüfen.

## Timer0 mit laufendem Vorgänger

Die [neue Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/d14fcf48f388094cef1ee4312d7cee923601b293/research/task0032-ports/solo_timer_carry.md) berücksichtigt angeschnittene Interrupts, bereits laufendes COMPB, erneute Freigaben von COMPA, den Vordergrund mit EEPROM-Zugriffen und die Abstände der ADC-Veröffentlichungen. Die Grenzen gelten für eine fortlaufende Ereignisfolge unter den angegebenen Bedingungen. Die frühere Auswertung einzelner Ereignisklassen bleibt als Vergleich erhalten.

| Abstand der E-Schritte in Timer0-Ticks | COMPB bis OCR0B ohne laufendes COMPB | Mit laufendem COMPB | Überlauf bis Quittung |
|---|---:|---:|---:|
| 36 | 3.760 | 3.965 | 15.615 |
| Wechsel zwischen 31 und 254 | 3.760 | 3.965 | 15.879 |
| Strikte Grenze in CPU-Takten | 4.032 | 4.032 | 16.384 |

Vorausgesetzt sind insbesondere der reguläre Timer1-Eintritt mit erster Freigabe bei `0xe7a0`, gültige Registerzugriffe und ein ununterbrochener Timer0-Betrieb ohne geerbten kurzen E-Rest. Bei Mindestintervall 30 reicht diese Abschätzung nicht. Daraus folgt kein gemessener Fehler.

Die [Prüfung der Timer1-Eintritte](https://github.com/Nibbels/Repetier-Firmware/blob/f8fcb9e26e3898d21ff383755630c2779324a734/research/task0032-ports/solo_timer_entries.md) trennt Eigenzeit und eingeschobene Dienste. Auf den 13 bisherigen vollständigen Fahrten bleiben bei 194.634 Aufrufen nach Abzug von 78.806 Diensten mindestens 540 Takte. Ein vorzeitiger Rückweg vor der ersten Freigabe kann höchstens 306 benötigen. Die zwei neuen Fahrten ergänzen 37.816 Aufrufe mit mindestens 550 Takten. Damit gilt die Eintrittsbedingung auf allen 15 vollständigen Fahrten. Die folgenden Grenzen für vorzeitige Rückwege sind davon unabhängig.

### Notverriegelung und mechanische Sperre

Die [Erweiterung für frühe Rückwege](https://github.com/Nibbels/Repetier-Firmware/blob/313cee7ecd7d58ba4d2d69445c9951e599a3810a/research/task0032-ports/solo_timer_bypass.md) trennt im verknüpften Programm die letzte Notverriegelung mit abgeschaltetem Timer1 von der mechanischen Sperre mit weiter aktivem Timer1. Die letzte Notverriegelung ist zulässig, solange Timer1 gesperrt bleibt und Timer0 bis zum Fristende weiterläuft. Ohne mechanische Rückwege liegen die engeren Obergrenzen bei I = 36 bei 3.708 Takten bis zum Schreiben von OCR0B und 15.220 Takten bis zur Überlaufquittung.

Mit höchstens einem mechanischen Rückweg in jedem gleitenden Fenster von 4.032 Takten und höchstens drei in 16.384 Takten bei I = 36 ergeben sich 4.016 bzw. 16.348 Takte. Für wechselnde Intervalle zwischen 31 und 254 genügen höchstens zwei in 16.384 Takten bei derselben kurzen Grenze. Dann sind es 4.016 bzw. 16.278 Takte. Bereits begonnene Aufrufe zählen mit. **Diese Häufigkeit ist noch nachzuweisen.** OCR1A = 3.000 allein reicht dafür nicht. Bei einer höheren Zahl reichen die verwendeten Schranken nicht mehr aus. Ein Fristfehler wurde damit nicht beobachtet. Die Abschaltung vor einem Reset bleibt getrennt.

## Extruder und erste Richtung

Die [E-Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/957b181b5c6bb7a198b5eb1f4d6bce7896151ed1/research/task0032-ports/solo_e_levels.md) rekonstruiert für die vier bisherigen V2-Fahrten alle 896 Basisbuchungen und die tatsächlichen simulierten DIR- und STEP-Flanken. Zwölf veränderte Spuren werden abgewiesen. Die erste einzelne Forderung wird bei noch unbekannter Richtung bis zur zweiten gehalten. Erst nach 68,334 ms und 353 X-Anstiegen, rund 2,32 mm auf der Anfahrt, kommt der erste E-Puls. Spätere Forderungen überspannen höchstens sieben X-Anstiege. Das Alter einer später eingelösten Forderung erreicht 39.293 Takte.

| Zusätzliche Sendepause | Minimum belegter Plätze bis N238 | E-Verhalten an der Grenze von N237 zu N238 |
|---|---:|---|
| 0 ms | 39 | Vorhalt bleibt bei 14 Schritten. |
| 200 ms | 14 | Die nächste Basisbuchung hebt genau einen gehaltenen Rückwärtsschritt auf. |
| 275 ms | 2 | Zwei Rückpulse gleichen den Vorhalt vollständig aus. Erneuter Richtungswechsel trotz belegter Plätze. |
| 500 ms | 0 | Ebenfalls zwei Rückpulse. Danach bleibt die Bilanz mehr als 3,6 Millionen Takte ausgeglichen. |

Bei allen drei Pausen ist beim ersten `drain()` während M400 noch ein Rückpuls offen. Er erfolgt 815, 414 bzw. 1.239 Takte später. M114 folgt erst nach dem Abschluss. Bei den vier festen Zeitfolgen ergibt die bedingte Rechnung höchstens 25.196 Takte vom Entleerungsaufruf bis zum letzten E-Puls. Sie setzt unter anderem I = 36, die festgehaltenen Zieländerungen und den unveränderten Motorbesitz voraus. Eine allgemeine Frist für den absichtlich gehaltenen ersten Einzelschritt fehlt.

## Anlauf bei null oder einem Platz

Die [Untersuchung der Startreserve](https://github.com/Nibbels/Repetier-Firmware/blob/c3ff9c0f4175df719684f0c272faed7d3b437f0e/research/task0032-ports/solo_reserve.md) vergleicht im Hostmodell vier Änderungen und die Referenz in 5.760 Fahrten. Alle vier Änderungen beseitigen die Vorschubumkehr in der betrachteten Funktion. In 170, 41, 52 bzw. 18 der 936 Rasterfälle entstehen zusätzliche Leerläufe. Bei 16 Schritten, F5880, 4 ms Zulieferabstand und 80 ms zusätzlich nach je zwei Zeilen verschiebt selbst die letzte Variante die erste wirksame Schätzung vom dritten auf den zehnten Aufruf. Die Zahl der Leerläufe steigt von eins auf fünf. Keine Variante wird übernommen.

Bleiben langsamere Bewegungen und die Regel ab zwei Plätzen gleich, erzwingt die geforderte Monotonie in Dauer und Belegung beim untersuchten Ansatz eine Mindestdauer von 250.000 Takten. Mit unveränderter Nachschubschätzung ergibt das beim 98-mm/s-Anker einen zusätzlichen Leerlauf. Eine weitere Änderung muss deshalb auch den Zeitpunkt der Schätzung und den tatsächlichen Restweg einbeziehen.

## Offen für den Abschluss

Der [Folgestand mit vollständigen Rampen](Task0032-solo-profile.md) löst die Zählbedingung der mechanischen Rückwege unter den dort genannten Voraussetzungen ab. Er ergänzt die Entscheidung zum ersten E-Schritt, den erneuten Hostverkehr und die gemeinsame Prüfung mit Task0039. Die folgenden Punkte beschreiben den Ausgangsstand.

- **H1** erfordert die Grenzen der E-Bedienung bei anderen Zielzeiten, Wechseln und aktiver Druckkorrektur, die Entscheidung zur ersten Einzelforderung, Gruppierung, logischem Takt und zum Anlauf mit wenig Nachschub.
- **H2** erfordert die verbleibenden Timer- und Rückkehrfälle, längste gemeinsame Sperrzeiten, Folgezustände bei wiederholt verschobenen Bytes, beschädigter Eingabe und einem über den Neustart hinweg weitersendenden Host. Die hier geprüften Taktlagen dürfen nicht als allgemeine Zusage für einen Dauerstrom verwendet werden.
- **H3 und H4** erfordern weiterhin die gemeinsame Abnahme mit Task0039 auf dem endgültigen Programm, die unabhängige Prüfung der verbleibenden Zeit- und Stackannahmen und die Sicherung der noch verwendeten Nachweise. Hardware und Task0036 bleiben getrennt.
