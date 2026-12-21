# Task0032 · Wiederanlauf, Empfang und Stack

21. und 22. Dezember 2026. **Entwicklungsstand, keine Freigabe.** Die Prüfer und Messungen ändern weder die Firmware noch die EEPROM-Werte. Die vier Standardprogramme behalten ihre bisherigen Anwendungsbytes. Der zusätzliche [RF2000 mit einem Hotend](Task0032-rf2000-single.md) hat keine eigene P0-Abnahme.

## Ergebnis für den Solo-Drucker

Die kleinste gemessene Reserve beim Wiederanlauf beträgt 21 CPU-Takte oder 1,3125 µs bei 16 MHz. Bereits 100 Takte frühere Ankunft des ersten Bytes von Befehl 33 verringern den Abstand von 121 auf 21 Takte. Das Programm liest das Byte in beiden Fällen bei Takt 6.423.441. Es gibt keinen Überlauf. Eine geringere mittlere Last garantiert keine größere Reserve für eine einzelne Kollision. Die [Vorschubprüfpunkte](Task0032-rf2000-single.md#vorschub-und-empfang) bleiben unverändert. Eine allgemeine sichere Geschwindigkeitsgrenze folgt daraus nicht.

### Empfang nach der Pause

Das Modell nutzt 250.000 Baud, 640 Takte je Byte, 18 Byte je Binary-V2-Befehl, 127 Byte Kredit und maximal 126 belegte Byte. Der Host bietet frühestens alle 14.400 Takte einen weiteren Befehl an. Die ersten drei vorbereiteten Bewegungen haben je 144 X-Schritte. Danach folgen je Befehl acht X-Schritte und im Mittel 3,5 E-Schritte. Aktiv sind der belastete Heizpfad, der höhenabhängige Ausgleich, ECMP und Advance.

Drei getrennte Prüfungen ergänzen einander.

- Nach 32 Befehlen ermittelt der Prüfer im Lauf ohne Folgebefehl jede mögliche erste RX-Auswahl. Er betrachtet das erste abgeschlossene Zeichen ab freiem Kredit und unter Einhaltung des Mindestabstands. Der FIFO ist anfangs leer. Vor der ersten zulässigen Auswahl ändert das neue Zeichen im Modell den CPU-Pfad nicht. Die UDR-Lesung folgt 33 Takte nach Auswahl. Der kleinste Abstand zum Abschluss des dritten Zeichens ist das Minimum von 1.280 Takten abzüglich Wartezeit und Leselatenz. Die Rechnung endet an der letzten beobachteten Auswahlstelle.
- Für den Abschluss des ersten Zeichens von Takt 6.421.962 bis 6.422.601 wird der vollständige Empfang von Befehl 33 nachgespielt. Nur dessen noch ungesendete Bytes verschieben sich. Der zweite Nachlaufbefehl bleibt bei Takt 8.000.000. Alle 1.920 Teilversuche lesen 18 Byte ohne Verlust. Für die ersten 16 Byte liegen jeweils zwei Folgezeichen im selben Befehl. Solo hat zwei zulässige TX-Reihenfolgen, X44 eine.
- Die kleinsten gefundenen Abstände werden mit simulierten Bestätigungen der Firmware bis zum Bewegungsende und zum Ausgleich der Extrusion nachgespielt. Bei X44 liegt das Minimum des langen Fensters außerhalb des kurzen Versuchs. In diesem Fall folgt Befehl 34 nach dem regulären Mindestabstand.

| Profil | Erster bis letzter möglicher Zeichenabschluss | Kleinster Abstand im langen Fenster | Kleinster Abstand bei 640 Verschiebungen |
|---|---:|---:|---:|
| RF2000-Single, beide TX-Reihenfolgen | 2.822.697 bis 10.401.009 | 21 bei 6.422.182 | 21 bei 6.422.182 |
| RF2000-X44 | 2.823.785 bis 10.400.167 | 291 bei 8.388.554 | 374 bei 6.422.528 |

Alle Angaben in CPU-Takten. Die 7.578.313 bzw. 7.576.383 möglichen Zeitpunkte sind eine Rechnung für das erste Byte auf je einem festgelegten Vorlauf. Die späteren Bytes sind nur für die nachgespielten Phasen erfasst. Der frühere [Test mit 22 Byte](Task0032-rf2000-single.md) verwendet andere Befehle und einen anderen Bewegungsverlauf.

| Vom Zeichenabschluss bis UDR | Hauptprogramm | Timer1 exklusiv | Timer0 COMPB | Timer0 OVF | RX | Summe |
|---|---:|---:|---:|---:|---:|---:|
| Solo bei 6.422.182 | 365 | 227 | 554 | 80 | 33 | 1.259 |
| X44 bei 6.422.528 | 1 | 226 | 566 | 80 | 33 | 906 |
| X44 bei 8.388.554 | 6 | 302 | 568 | 80 | 33 | 989 |

Bei Solo steht bei Takt 6.422.181 das CLI in [HAL::setHeaterDuty](../../Repetier/HAL.cpp) an Adresse `0x110b8`. Das Zeichen wird einen Takt später vollständig. Bis einschließlich der Wiederherstellung von SREG bei `0x110d4` bleiben die Interrupts gesperrt. Die 365 Takte enthalten 185 Takte in der Funktion selbst und 180 in den aufgerufenen Prüfungen. Danach werden Timer1 und darin COMPB, OVF und RX bedient. Verschachtelte Zeiten zählen nur einmal. Die Heizfreigabe bleibt unverändert. Ein geänderter Sperrbereich benötigt einen eigenen Nachweis gegen veraltete Freigaben.

### Extrusionsbilanz

19 vollständige Fälle ergeben 28 Ausführungen über die TX-Reihenfolgen. Alle 34 bzw. 38 Befehle je Lauf sind bestätigt. Jede Bewegungsnummer hat ihre acht X-Flanken. Die Endsumme beträgt 119 bzw. 133 nominelle E-Schritte zuzüglich vier ECMP-Schritten, also **123 bzw. 137 Nettoschritte**. Der Vorlauf und der offene Saldo sind am Ende null. Zusätzlich zu der Endsumme kontrolliert der Prüfer jede Richtungswahl, Buchung und Pulsflanke.

Bei regulärer Ankunft von Befehl 33 stehen vor dem Wiederanlauf 119 gebuchten Schritten 119 ausgegebene gegenüber. Bei späterer Ankunft sind bereits 120 ausgegeben. Durch Rücknahme des letzten Vorlaufs bleibt ein Saldo von −1 bei positiver Richtung. Compare A ist aus. Die nächste positive Basisbuchung tilgt genau diese Einheit noch vor dem ersten X-Schritt von Befehl 34. Das Verschieben seiner Freigabe von 500 auf 800 ms verlängert diese Wartedauer. Es entsteht kein zusätzlicher Rückpuls zum Ausgleich der einzelnen Einheit.

| Profil | Fälle | Abschnitte mit mindestens zwei offenen Einheiten gleichen Vorzeichens | Längster Abschnitt in Takten | Längste Wartezeit des einzelnen Gegenschritts in Takten |
|---|---:|---:|---:|---:|
| Solo | 9 | 112 | 13.785 | 6.135.191 |
| X44 | 10 | 124 | 13.724 | 6.138.191 |

Gezählt wird je Eingabefall einmal. Der offene Betrag erreicht höchstens sechs. In keinem der 236 Abschnitte kommt eine weitere X-Flanke hinzu. Die beobachteten Maxima sind keine Obergrenzen für andere Bewegungsprofile, Vorlaufwerte oder Kalibrierungen. Die [Bedingungen für den E-Dienst](Task0032-service-checks.md) gelten weiter.

### Einfluss kleiner Tempoabstriche

Die 18-Byte-Befehle enthalten kein eigenes Vorschubfeld. Der Drucker übernimmt den aktuellen Vorschub. Für diesen Vergleich wird im simulierten Ausgangszustand nur `Printer::feedrate` geändert. Der Multiplikator bleibt 100. Die drei schon vorbereiteten Fahrten, die Baudrate, der Mindestabstand der Befehle und die Bytefolgen bleiben gleich. Die beiden Prüfsummen für 32 und 34 Befehle sowie der unveränderte modale Wert am Ende werden kontrolliert.

| Abzug | Soll in mm/s | Solo, Takte Reserve | Solo, Zeitpunkt | X44, Takte Reserve | X44, Zeitpunkt |
|---|---:|---:|---:|---:|---:|
| 0 % | 10,0 | 21 | 6.422.182 | 291 | 8.388.554 |
| 1 % | 9,9 | 109 | 2.883.460 | 206 | 2.883.575 |
| 2 % | 9,8 | 214 | 5.504.861 | 202 | 5.504.878 |
| 10 % | 9,0 | 109 | 3.014.419 | 97 | 3.014.392 |

Zeitpunkt bezeichnet hier den Abschluss des ersten Zeichens von Befehl 33 in CPU-Takten. Pro Variante variiert das zulässige Zeitfenster mit der Freigabe des Kredits und dem letzten beobachteten Auswahlpunkt. Jede Zeile verwendet wieder alle Stellen dieses Fensters für das erste Zeichen. Für die sechs reduzierten Vorgaben wird der knappste Zeitpunkt anschließend mit zwei Befehlen bis zum Ende nachgespielt. Je 612 gelesene Byte, 34 bestätigte Befehle, 123 Nettoschritte am Extruder und kein offener Saldo. Befehl 34 folgt frühestens nach dem regulären Mindestabstand. Diese sechs Fälle zählen zusätzlich zu den 19 Bilanzfällen.

Bei Solo schneidet in dieser kleinen Auswahl der Abzug von 2 % am besten ab. Bei X44 gewinnt der ursprüngliche Sollwert. Bei 10 % Abzug fällt der niedrigste Abstand beider Geräte auf eine andere Stelle des Programms als beim Ausgangswert. Die Werte hängen vom zeitlichen Zusammentreffen der Aufgaben ab. Sie begründen weder einen globalen Abschlag noch eine Übertragung auf den separaten Versuch mit 100 mm/s.

### Kontinuierlicher Nachschub mit 0,20-mm-Segmenten

Der zweite Vergleich verwendet die [22-Byte-Befehle mit eigenem Vorschub](Task0032-rf2000-single.md#vorschub-und-empfang). Acht Kombinationen aus Profil und Sollwert, neun vollständige Abläufe einschließlich der beiden TX-Reihenfolgen bei Solo mit 90 mm/s. In jedem Lauf liest die Firmware alle 5.632 Byte und bestätigt alle 256 Befehle. Die Queue erreicht 40 Plätze und wird vor dem Auslauf nie leer. Der Extruder liefert stets 896 Nettoschritte. Die letzte Spalte zählt die darin bereits berücksichtigten Rückpulse.

X-Tempo, Streuung über acht Befehle und längster Abstand zwischen X-Flanken gelten für N17 bis N269. Die UART-Spalten und der Versatz sind in CPU-Takten angegeben. „UART im Lauf“ ist der kleinste Abstand zwischen beendetem Lesen und dem Ende des übernächsten Zeichens im gesamten unveränderten Lauf. Für genau den in dieser Zeile ausgewiesenen Befehl variiert anschließend sein Sendebeginn bei freiem Hostkredit um 0 bis 639 Takte. Das ist eine Teilprüfung des jeweiligen Vorlaufs.

| Profil | Soll mm/s | X gemessen mm/s | Streuung | Längster Abstand µs | UART im Lauf | Befehl | UART bei 640 Phasen | Versatz | E rückwärts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Solo | 100 | 31,860 | 4,301 % | 413,69 | 301 | 34 | 296 | 517 | 7 |
| Solo | 99 | 30,845 | 3,931 % | 419,06 | 409 | 62 | 373 | 25 | 7 |
| Solo | 98 | 32,059 | 3,802 % | 439,94 | 316 | 82 | 273 | 597 | 7 |
| Solo | 90 | 30,449 | 7,692 % | 418,81 | 334 | 76 | 293 | 599 | 7 |
| X44 | 100 | 31,793 | 3,830 % | 413,75 | 307 | 64 | 260 | 595 | 8 |
| X44 | 99 | 30,473 | 3,716 % | 420,06 | 371 | 238 | 371 | 0 | 8 |
| X44 | 98 | 31,314 | 6,122 % | 417,44 | 95 | 167 | 78 | 615 | 7 |
| X44 | 90 | 30,271 | 8,282 % | 415,25 | 395 | 86 | 336 | 582 | 7 |

**Wartezeit und Reserve**

Im Solo-Lauf mit 99 mm/s benötigt das letzte Byte von Befehl 92 mit 931 Takten am längsten bis zum Lesen. Das übernächste Zeichen wird wegen der Sendepause erst 99.547 Takte nach dem Lesen fertig. Der kleinste Abstand im Lauf gehört zu Befehl 62, Byte 6. Die Lesung dauert dort 871 Takte bei 1.280 Takten bis zum übernächsten Zeichen. Der frühere Ergebnisdruck kombinierte den richtigen Minimalabstand mit der Befehlsnummer der längsten Lesung. Bei den älteren veröffentlichten Zahlen liegen beide am selben Befehl.

Die [neue Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/8ac048776255df98a43c326925cf1ca01049180a/tools/task0032-single-check.py) ermittelt die Befehlsnummer über die minimale FIFO-Reserve und kontrolliert deren Byte-IDs, Lese- und Ankunftszeiten. [Lauf #8](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50914748590/job/157168231179) bestätigt den getrennten Befund für 99 mm/s und verwirft drei manipulierte Ergebnisse. Der [erweiterte Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/8ac048776255df98a43c326925cf1ca01049180a/tools/task0032-single-replay.py) folgt auch den ersten beiden Zeichen des nächsten Befehls. Damit werden die Fristen aller 22 Zeichen des ausgewählten Befehls geprüft.

Die acht Phasenreihen der Tabelle und die Gegenprobe an Befehl 92 bei Solo mit 99 mm/s wurden lokal auf dem festen Bildpaar ausgeführt. Die Prüfer verwenden das oben angegebene Modell, den Fall `v2-100`, die Sollwerte in mm/min und die jeweiligen Befehlsnummern. Der Modus `--follow` protokolliert die beiden Folgezeichen und `margins` wertet die acht ausgewählten Befehle aus. Alle 5.760 Teilversuche schließen ohne Verlust ab. Es gab keinen Rückgriff auf das Schieberegister als zusätzlichen Puffer. Die früheren Teilversuche bis zum 22. Zeichen überlappen diese Prüfung und werden nicht addiert.

**Nächster Prüfpunkt**

Für weitere 0,20-mm-Versuche mit gleichmäßigem Datenangebot ist 99 mm/s ein sinnvoller zusätzlicher Sollwert. Unter den vier getesteten Vorgaben hat er in beiden Profilen die größte beobachtete Reserve beim Verschieben des ausgewählten Befehls. Bei Solo sinkt die Streuung von 4,30 auf 3,93 %, das mittlere X-Tempo von 31,860 auf 30,845 mm/s. Das entspricht einem Rückgang um rund 3,2 %. Der längste X-Abstand steigt um 5,375 µs. Bei 98 mm/s erreicht Solo ein höheres X-Tempo, aber auch den längsten einzelnen Abstand. Bei X44 bleiben bei 98 mm/s nur 78 Takte. Der Vergleichswert von 100 mm/s bleibt erhalten. Der Versuch mit 18-Byte-Befehlen hat einen anderen Vorlauf und liefert eine andere Rangfolge.

## Stack der vier Standardprogramme

Der [zweite Stackprüfer](../../tools/task0034/linked_stack.py) bindet das Ergebnis an Quellfingerabdruck, ELF, Symboltabelle und die vollständige Disassemblierung ab der dritten Zeile. Nur der temporäre Pfad im Dateikopf ist variabel. Er prüft die zusammenhängenden schreibbaren ELF-Sektionen, die Stackspitze und das Fehlen von Heap-Symbolen. Der Aufrufgraph behält Kosten jedes Aufruforts und den LCD-Endsprung. Die topologische Auswertung muss alle erreichbaren Zustände abarbeiten. Sie schließt beim Homing keine Scan- oder Bedienpfade aus.

| Standardprogramm | Statisches SRAM | Bisheriger Vordergrund | Weiter gefasster Vordergrund | IRQ einschließlich Schachtelung | Rechnerischer Rest |
|---|---:|---:|---:|---:|---:|
| RF1000 | 5.590 | 1.672 | 1.722 | 143 | 737 |
| RF2000 | 5.722 | 1.686 | 1.741 | 144 | 585 |
| RF2000v2 | 5.742 | 1.686 | 1.741 | 144 | 565 |
| RF2000-X44 | 5.590 | 1.684 | 1.734 | 144 | 724 |

Alle Werte in Byte. Der Rest ergibt sich aus 8.192 minus statischem SRAM, weiter gefasstem Vordergrund und IRQ. Die frühere Spalte `conditionalFreeBytes` bleibt zum Vergleich erhalten. Für die neue P0-Bedingung ist zusätzlich `conservativeStack.remainingBytes` maßgeblich. Eine alte Ergebnisdatei ohne diese zweite Auswertung erhält keine zusätzlichen positiven Bewertungen.

Sechs geschützte Aufrufe je Programm betreffen Scan, Druckfunktionen, Pausenbewegung und drei UI-Aktionen. Der Prüfer verfolgt die Setz- und Löschpfade und die einmalige rekursive LCD-Erweiterung an den AVR-Befehlen. Er setzt intakte Objekte und ABI, die Zuständigkeit für die Sperrflags sowie die geprüfte Timer1-Selbstsperre voraus. Ein verschachtelter anderer Interrupt ist mit seinem größten Stack enthalten. Der manuelle Extruderpfad darf die Sperre einer laufenden Pausenbewegung nicht löschen. Seine Freigabe setzt bei aktiver Pause eine abgeschlossene Pausenphase voraus. Der IRQ nimmt eine neue Pausenanforderung nur aus dem Ruhezustand an. Die bestehende Freigabeprüfung für die Heizung bleibt davon getrennt.

## Indirekte Speicherzugriffe

Die ergänzende Analyse führt Registerbereiche über die erreichbaren Befehle zusammen. Sie berücksichtigt Übertrag, Überlauf, Vor- und Nachinkrement sowie über Aufrufe hinweg erhaltene Register. Für jede Kante muss der Folgezustand alle möglichen Eingänge enthalten. Unbekannte Zieladressen bleiben offen. Die Anzahl der Stellen ist keine Häufigkeit zur Laufzeit.

| Programm | ST/STD laut Listing | Vordergrund im Stackrahmen | Sonstiger SRAM-Bereich | Feste I/O-Adresse | Im Vordergrund offen | Aus IRQ erreichbar |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 4.780 | 3.206 | 186 | 23 | 1.252 | 65 |
| RF2000 | 4.895 | 3.271 | 160 | 27 | 1.341 | 68 |
| RF2000v2 | 4.895 | 3.271 | 160 | 27 | 1.341 | 68 |
| RF2000-Single | 4.791 | 3.217 | 175 | 26 | 1.271 | 64 |
| RF2000-X44 | 4.789 | 3.224 | 174 | 26 | 1.271 | 64 |

Vordergrund und IRQ überschneiden sich an 20 bis 22 Stellen. Die Listingzahl enthält auch Startcode, Sprungtabellendaten und einen Sinuskoeffizienten bei `0xf8`. Bei Solo und X44 sind im IRQ 31 Ziele auf SRAM eingegrenzt. Acht weitere betreffen lokale Variablen. 23 liegen relativ zum übergebenen `PrintLine` und eines bei Offset 64 des aktiven Queue-Eintrags. Eine Stelle bedient den bewachten STEP-Ausgang. Die Standard-Dualvarianten haben zusätzlich drei SRAM-Stellen und einen Zugriff zum Löschen von PH6, der RF1000 einen zum Löschen von PH5. Eine Zuordnung zum SRAM allein belegt weder das konkrete Objekt noch einen gültigen Index. Die Gültigkeit der 24 Bewegungszugriffe und die offenen Vordergrundzeiger bleiben Teil der Gesamtprüfung.

## Übernommene Regressionen

Die zuvor [separat untersuchten Fälle](Task0039-distribution.md#welche-zusätzlichen-regressionen-auf-den-heutigen-stand-passen) ergänzen die regulären Hosttests. In isolierten lokalen Kopien habe ich den bisherigen und den erweiterten Prüfer jeweils mit demselben gezielt fehlerhaften Eingang oder Programm ausgeführt. Sechs Fehler passieren den alten Test. Die neuen Prüfungen verwerfen alle sechs am vorgesehenen Vergleich. Alle Fehler stammen aus Testkopien.

| Test | Zusätzliche Abdeckung | Gezielte Abweichung |
|---|---|---|
| [Rampen](../../tests/task0032-ramp.inc) mit [#290](https://github.com/Nibbels/Repetier-Firmware/pull/290) und [#293](https://github.com/Nibbels/Repetier-Firmware/pull/293) | Insgesamt 24 Pfade, 26.186 Slots, 63 Übergänge und neun Wiederanläufe. 18 erzwungene Bremsintervalle, genau ein Treffer am Zielwert 8² und 28 Null-zu-Null-Intervalle im neuen langsamen Fall. | Bei zwei gleichen Wurzeln 1.000 den Energiewert einfrieren. Im zweiten Versuch beim Profil mit Maximum 10 für einen Schritt aus dem Stillstand den Skalierungsfaktor ignorieren. |
| [Segmentübergänge](../../tests/task0032-queue-junction.py) mit [#291](https://github.com/Nibbels/Repetier-Firmware/pull/291) | 1.440 gemeinsame Projektionen und fünf Grenzfälle zusätzlich zu 20.000 Paaren, 320 Unterbrechungen und drei Negativkontrollen. | Beim Übergang von 32 auf 31 Schritte mit Maximum 8.000 das niederwertigste Bit der Eintrittsrate invertieren. |
| [Heizfreigabe](../../tests/heater-lease-integrated.py) mit [#292](https://github.com/Nibbels/Repetier-Firmware/pull/292) | Je 32 Fälle mit zwei und drei Heizkanälen unmittelbar nach dem Verbrauch der reservierten ADC-Probe. Ein zweiter Zugriff darf die Freigabe nicht ändern. | Beim Verbrauch das Bit für die Übereinstimmung der Probe stehen lassen. Die spätere Freigabe des Objekts verdeckte den Fehler. |
| [TWI](../../tests/task0032-twi-peripheral.py) mit [#294](https://github.com/Nibbels/Repetier-Firmware/pull/294) | Ende der Wandlung 43, 51 oder 146 Takte nach Beginn des ADS-Statusbits. Beide möglichen Antworten erhalten die alten Datenbytes. Im gestaffelten 63-Byte-Fall ergeben sich zwei TX-Reihenfolgen bei „beschäftigt“ und eine bei „bereit“. | In zwei getrennten Versuchen die Antwort bei Versatz 51 bzw. 146 trotz vorgegebener Belegung des Statusbits auf „bereit“ festsetzen. |

Diese Übernahme prüft die beobachtbaren Ergebnisse am heutigen Code. Die experimentellen Optimierungen, das Einfrieren des Skalierungscaches aus #293 und die alternativen Interruptphasen aus #294 wurden nicht übernommen. Die TWI-Probe behandelt die Statusabfrage und die bedingte TX-Kollision auf Modellebene. Sie deckt nicht die ganze damalige Mesh-Veröffentlichung ab. Der verknüpfte RF1000-Langlauf mit 1.000 Diagonalen und Advance 30 ergibt 529 Vorwärts- und 17 Rückpulse bei 512 netto, wie auf #1416. Die [frühere Siebenerkontrolle](Task0039-distribution.md) ist heute nicht erfüllt. Die bestehende Obergrenze von 18 bleibt unverändert. Kein älterer Prüfer wird ausgemustert.

## Reproduktion und CI

### Solo und X44

[Prüfung #5](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50901205854/job/157121850183) bestätigt die ersten 16 Fälle und 24 TX-Verläufe auf [9337e14b](https://github.com/Nibbels/Repetier-Firmware/commit/9337e14b29506b3888c78628300c8361d66be5af). [Prüfung #6](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50905705257/job/157137233903) auf [26e37c47](https://github.com/Nibbels/Repetier-Firmware/commit/26e37c4702fa02f8b0248dc517abebe65f0169d7) bestätigt alle 19 Fälle mit 28 TX-Verläufen und 32 Negativkontrollen. Die 19 Ergebniszeilen stimmen mit der unabhängigen lokalen Ausführung überein. Alle vier HEX-Prüfsummen stimmen mit den [getrennt protokollierten Werten für Arduino und Native](Task0032-rf2000-single.md#herkunft-und-wiederholung) überein. Zwischen beiden Bauwegen sind 629 bzw. 602 Byte verschieden. Der Vergleich ordnet alle Unterschiede zu und prüft je 13 Sprungtabellen.

Der [Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/26e37c4702fa02f8b0248dc517abebe65f0169d7/.github/workflows/task0032-single.yml) bindet das [Modell](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools) und NetworkX 3.4.2 ein. Der Firmwarebaum `Repetier` von [78c4bc44](https://github.com/Nibbels/Repetier-Firmware/commit/78c4bc44597ed8ea0174f674d6e748c8dc36bdff) hat auf beiden Zweigen die ID `00dea210577717792a7f58148a0b890bec3867f5`. Der Diagnosezweig enthält [Wiederanlauf](https://github.com/Nibbels/Repetier-Firmware/blob/26e37c4702fa02f8b0248dc517abebe65f0169d7/tools/task0032-single-resume.py), [Phasenvariation](https://github.com/Nibbels/Repetier-Firmware/blob/26e37c4702fa02f8b0248dc517abebe65f0169d7/tools/task0032-single-pause-phase.py), [Pulsbilanz](https://github.com/Nibbels/Repetier-Firmware/blob/26e37c4702fa02f8b0248dc517abebe65f0169d7/tools/task0032-single-balance.py) und [Schreibzielanalyse](https://github.com/Nibbels/Repetier-Firmware/blob/26e37c4702fa02f8b0248dc517abebe65f0169d7/tools/task0032-single-stores.py). Letztere prüft zusätzlich lokal die vier Standardprogramme anhand des jeweiligen kanonischen ZIPs.

[Prüfung #7](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50911366917/job/157156628444) auf [48829317](https://github.com/Nibbels/Repetier-Firmware/commit/488293173ef0808ee4dd0a084a382f45e2d0af48) wiederholt diese Prüfungen und ergänzt [die drei reduzierten Vorschübe je Board](https://github.com/Nibbels/Repetier-Firmware/blob/488293173ef0808ee4dd0a084a382f45e2d0af48/tools/task0032-single-resume.py). Der [Workflow](https://github.com/Nibbels/Repetier-Firmware/blob/488293173ef0808ee4dd0a084a382f45e2d0af48/.github/workflows/task0032-single.yml) führt jeweils den 32er-Vorlauf und den vollständigen 34er-Lauf getrennt aus.

Bei [#8](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50914748590/job/157168231179) bestand der neue Test für Befehl 62 und 92. Der gesamte Job endete am 45-Minuten-Limit, als 14 der 19 Fälle zur Extrusionsbilanz protokolliert waren. Er zählt nicht als vollständiger Durchlauf.

Der [wiederholte Lauf #9](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50923124929) auf [d4422039](https://github.com/Nibbels/Repetier-Firmware/commit/d44220396c4d63f68c05cc2132ce4744801aa6fe) verteilt dieselben Prüfungen auf drei [parallele Jobs](https://github.com/Nibbels/Repetier-Firmware/blob/d44220396c4d63f68c05cc2132ce4744801aa6fe/.github/workflows/task0032-single.yml). Die Zeitgrenze bleibt je Job 45 Minuten. Alle drei bauen und prüfen das gleiche Paar mit festgelegten HEX-Prüfsummen. [Gelinkte Programme und Vergleich](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50923124929/job/157196527755), [Zeitfenster und Vorschub](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50923124929/job/157196528586) und [Extrusionsbilanz](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50923124929/job/157196528283) bestanden. Alle 19 Bilanzzeilen sowie die zwölf Zeit- und Vorschubzeilen stimmen mit der lokalen Ausführung überein.

### Vier Standardprogramme

| Stand | Firmware | Native AVR und CMake | Zusatzprüfungen |
|---|---|---|---|
| [58b4c355](https://github.com/Nibbels/Repetier-Firmware/commit/58b4c35514c18e29de2e0c009f327077062c87bf), konservative Stackrechnung | [#2981](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50900643771/job/157119956710) | [#1417](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50900643735/job/157119957132) | [#1937](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50900643772) |
| [5ee1040a](https://github.com/Nibbels/Repetier-Firmware/commit/5ee1040a82042bfe6055db38f67df21f415bed05), erweiterte Regressionen | [#2982](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50910429793) | [#1418](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50910429729) | [#1938](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50910429832) |

Alle sechs Läufe waren erfolgreich. Für #1937 und #1938 sind jeweils die zwei aktiven Jobs gewertet. Git-Bäume `a95af1c5f9924cdbeab1e3c70b32d361a1766983` und `7f79461a12b466d05da3983f1fcaa1c86649b0fd`. Die folgenden Prüfsummen gehören zu den heruntergeladenen ZIPs. Die [16 Einzelprüfsummen für ELF und HEX](Task0032-irq-pacing.md#prüfstände-und-gesicherte-eingaben) gelten auch hier. Gleiche Firmwaredateien zwischen den Ständen wurden je Bauweg direkt mit #2980 und #1416 verglichen.

| Archiv | Byte | SHA-256 |
|---|---:|---|
| [#2981 · 17484649117](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50900643771/artifacts/17484649117) | 92.171.610 | `c6f903eb0ad2845e2b787789e3addfc93498b11cf9da6ca134e1f09981741286` |
| [#1417 · 17485835087](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50900643735/artifacts/17485835087) | 31.412.815 | `0a5e7066ffa85ce111926cf169190a36a249678aa73d86acba283dbe43f633cc` |
| [#2982 · 17487601420](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50910429793/artifacts/17487601420) | 92.172.140 | `c5bf8cb7b902b7dec368d5c88254a432d5fc874411fe2a347dfc3464dbedf6c9` |
| [#1418 · 17485709674](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50910429729/artifacts/17485709674) | 31.412.747 | `4b3681ffb565f00b3bdb36e60bfb9eccb7e91ff7a7830235a1b500604fb61f95` |

Je Stand wurden 200 kanonische Quelldateien pro Board ohne die vorangestellte Pfadzeile, 253 Python-Prüfer im Hostbestand mit insgesamt 259 Protokolldateien und je 36 Recovery-Fälle pro Board und Bauweg kontrolliert. Der [Vergleich beider Archive](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-inputs.py) umfasst 512 Abhängigkeitsdateien, 74 oder 75 Bibliotheksmitglieder je Board und sechs Negativkontrollen. Alle 473, 593, 631 und 602 unterschiedlichen Anwendungsbytes zwischen den Bauwegen sind den überprüften Zielen zugeordnet. Die 14 nativen Bewegungsprotokolle stimmen ab der zweiten Zeile mit #1416 überein.

Die lokale Neuberechnung von [A73](../../tools/task0034/global-a73-evidence.py) auf dem vollständigen ZIP stimmt bis auf die SHA-256 des jeweiligen Eingabearchivs mit der CI überein. Die CI prüft vorher ein Zwischenarchiv. Der [P0-Prüfer](../../tools/task0034/p0-release-gate.py) weist **36 von 48** Bedingungen nach, vier gemeinsam und acht von elf je Standardprogramm. 137 Negativkontrollen bestehen. `releaseProof=false`, `physicalAcceptance=false`.

Die [bedingte Antwortzeit](../../tools/task0034/lease_response_bound.py) ab Erreichen des Timer3-Vergleichswerts beträgt 22.149, 22.994, 22.994 bzw. 22.406 Takte. Das liegt unter den früheren Werten von 22.509, 23.329, 23.329 bzw. 22.740 Takten. Die Prüfung erwartet exakte Übereinstimmung mit einem geprüften Programm. Die kleineren Zahlen allein reichen dafür nicht. Die Annahmen zu Timerzuständen, möglichen Registerzugriffen und nicht unterbrochenem Prozessortakt sind separat zu prüfen.

## Offene Bedingungen

- **H1** erfordert noch Grenzen für den dynamischen E-Rückstand und die Auswahl der Pulsgruppen über die zulässigen Profile. Die exakten Bilanzen hier betreffen nur die genannten Verläufe.
- **H2** verlangt den gemeinsamen Zeitnachweis unter Bewegung und bei Datenpausen einschließlich ADC, Hauptprogramm, Übertragungszustand und verschachtelten Interrupts. Ein pauschaler Geschwindigkeitsabschlag liefert ihn nicht.
- **H3** hat drei offene Bedingungen je Board. Die geprüfte Zuordnung von Quellen, ELF und Registerzugriffen fehlt noch. Der Fortschrittscheck bis zur positiven Heizfreigabe bleibt deshalb diagnostisch. Die zusammengesetzte Antwort bis zum letzten abgeschalteten Ausgang benötigt zusätzlich eine neue Prüfung der Timerbedingungen und des exakten Referenzwerts. Die [Einzelmessungen](Task0032-irq-pacing.md#abschaltung-und-speicher) ersetzen die Prüfung der Schreibziele nicht. Die unabhängige Kontrolle steht aus.
- **H4** umfasst weiterhin die übrigen historischen Werkzeuge, den vollständigen Mesh-Vergleich, die abschließende Dokumentation und die gemeinsame Abnahme mit [Task0039](Task0039.md). Die übertragenen Fälle geben weder Altzweige zur Löschung noch Firmware zum Hardwaretest frei.

[Gemeinsame Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) · [Punkt 5](Task0032-point5.md)
