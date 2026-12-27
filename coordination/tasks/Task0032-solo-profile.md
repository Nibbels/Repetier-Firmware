# Task0032 · Solo-Druckkern mit E-Wartezeiten und Hostverkehr

**Stand 27. Dezember 2026.** Der RF2000-X44 erreicht bei 98 mm/s Sollvorschub im konstanten Teil der simulierten 20-mm-Fahrt mit Extrusion 58,45 mm/s. Die Timer0-Fristen sind für die unten genannten Betriebszustände ab einem E-Schrittintervall von 30 Ticks belegt. Für die sechs beobachteten V2-Druckfahrten schließt der Hostverlauf alle offenen Überschneidungen des nächsten Bytes mit einem in Timer1 laufenden TX aus. Die [gemeinsame Abnahme](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) bleibt offen.

Die [Eingaben und Prüfsummen](Task0032-m400.md#task0039-und-reproduzierbare-eingaben) gelten weiter. Die AVR-Modellfahrten verwenden das unveränderte RF2000-X44-Abbild aus Arduino #2995 auf `1b16d032`, einen Vulcano und X44 Auto. Die Anwendungen und die Wiederherstellung aus #2996 und nativ #1432 sind jeweils bytegleich mit ihren Vorgängern. Die verlinkten Prüfer liegen auf fest benannten Forschungsständen. Die Befehle in den zugehörigen Notizen können mit einem gemeinsamen Checkout des jüngsten dort verwendeten Standes ausgeführt werden. Keine Übertragung der Zeitgrenzen auf andere Boards, kein Druckerversuch.

## Vollständige Beschleunigung und Bremsung

Der [Profilvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/88a2a79783fbaa51706e2b9563d1dbecafdce0be/research/task0032-ports/solo_ramp.md) verwendet drei Fahrten über 20 mm von X9,4 bis X29,4 bei F5880. Alle 3.048 X-Anstiege, die fünf negativen Z-Korrekturschritte und die geplanten Perioden stimmen in den drei Fällen überein. Das Sollprofil enthält 489 Intervalle zum Beschleunigen, 2.070 mit unveränderter Rate und 489 zum Bremsen. Die mittlere Geschwindigkeit in der Tabelle gilt ausschließlich für die 2.070 mittleren Intervalle. Die Zeitwerte sind CPU-Takte.

| Fall | Geplante Dauer der Konstantfahrt | Gemessene Dauer im Modell | Geschwindigkeit | Timer1-Eigenzeit bei 2.070 Aufrufen |
|---|---:|---:|---:|---:|
| Ein G1 ohne E | 2.219.040 | 3.376.231 | 64,38 mm/s | 2.114.853 |
| Ein G1 mit E0,8 | 2.219.040 | 3.718.457 | 58,45 mm/s | 2.565.477 |
| Zwei G1 mit insgesamt E0,8 | 2.219.040 | 3.719.295 | 58,44 mm/s | 2.577.513 |

**Einzelschritte im heutigen Timer1 reichen für den angeforderten Vorschub nicht aus.** Die X-Zeiten laufen von Flanke zu Flanke. Für die Eigenzeit zählt der Prüfer vollständige Aufrufe zwischen den zugehörigen Interruptauswahlen und zieht verschachtelte Dienste ab. Mit Extrusion übersteigt schon die Eigenzeit die Sollsumme um 346.437 bzw. 358.473 Takte. In der einteiligen E-Fahrt entfallen zwischen Interruptauswahl und X-Anstieg 1.241.494 eigene und 138.299 eingeschobene Takte auf den Vorlauf. Die übrigen 119.624 Takte über Soll liegen vor der Auswahl. Die [kürzesten Pfade](https://github.com/Nibbels/Repetier-Firmware/blob/88a2a79783fbaa51706e2b9563d1dbecafdce0be/research/task0032-ports/solo_ramp_floor.py) bis zum X-Befehl brauchen mindestens 338 Takte vor dem Setzen des Pins. Auch ohne E liegen die mindestens notwendigen COMPB-Dienste und die Kosten bei Beibehaltung der kleinsten beobachteten Timer1-Eigenzeit zusammen über dem Soll.

Die beiden E-Fahrten haben 224 Basisbuchungen und 21 Schritte maximalen Vorhalt. Je 229 positive und fünf negative Pulse ergeben netto 224 Schritte. Der gemessene offene Saldo bleibt zwischen −2 und +2. Die bedingte Rechnung aus den Zielzeitpunkten ergibt −2 bis +3. Der letzte E-Anstieg kommt 963 bzw. 962 Takte nach dem letzten X-Anstieg und 17.295 bzw. 19.424 Takte vor M114. Auch die letzte COMPA-Bedienung ist vor M114 beendet. Die Ergebnisse enthalten keine Altersgarantie für andere Vorhalte, wechselnde Druckkorrektur oder eine andere Taktung.

Der [Rechenvergleich auf Arduino #2995 und nativ #1431](https://github.com/Nibbels/Repetier-Firmware/blob/15cb27d98ef14d6af0df009e4d3003f222a84d4c/research/task0032-ports/solo_math_pair.md) deckt je Bild alle 65.536 Teiler und alle 2.147.483.648 nichtnegativen int32-Wurzeleingaben ab. Die fünf Helfer und drei Tabellen sind bytegleich. Für gültige Summen ohne Übertrag und eine positive neu berechnete Wurzel kosten die untersuchten verknüpften Aufrufausschnitte einschließlich CALL und Zwischenbefehlen höchstens 990 Takte aufwärts, 987 abwärts und 975 im Restdreieck. In jeder der drei Fahrten wurden 976 verbundene Wurzel- und Periodenberechnungen gemessen. Keine brauchte ohne verschachtelte Dienste mehr als 456 Takte.

Auf dem gleichförmigen Abschnitt berechnet die Firmware die Periode nur einmal bzw. bei der Teilung zweimal neu. Selbst der vollständige Wegfall dieser Aufrufe würde die Lücke bei E nicht schließen. Die genaue Ganzzahlarithmetik bleibt erhalten. Der heutige Einzelschrittpfad scheidet als Nachweis für 98 mm/s aus. Eine hinreichende Gruppierung, ein anderer Vorlauf oder ein freigegebener Geschwindigkeitswert lassen sich daraus nicht ableiten.

## Timer0 und die gesperrten Timer1-Wege

Die frühere [Annahme über die Zahl mechanischer Rückwege](Task0032-solo-windows.md#notverriegelung-und-mechanische-sperre) entfällt im angegebenen Betrieb. Die [neue Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/1d0c09ff68b0c97bc48374f44c47c9e575b493ba/research/task0032-ports/solo_timer_fences.md) verfolgt die Veröffentlichung einer mechanischen oder Einstellungssperre bis zum Abschalten von COMPA. In dieser Zeit bleiben Interrupts gesperrt. Ab dann kann ein weiterer Timer1 während des ununterbrochenen Wartens nur noch durch COMPB über alle drei ersten Öffnungen gelangen. Drei solche COMPB passen zeitlich nicht hinein. Die Zahl der möglichen frühen Rückwege folgt damit aus der verbleibenden Arbeit und dem Timer1-Zähler.

Die [Erweiterung auf geteilte Intervalle](https://github.com/Nibbels/Repetier-Firmware/blob/48ad2983914352225a4ac84218731db1e0da3ef0/research/task0032-ports/solo_timer_chunks.md) berücksichtigt auch einen einzelnen verbleibenden Tick. Vor einem so kurzen Schlussstück musste ein volles Stück von 254 Ticks ablaufen. Das begrenzt die enge Folge COMPA, COMPB, COMPA am Timer1-Eintritt auf höchstens einen Durchgang je untersuchtem Fenster. Im normalen Vergleichsraster hat der letzte COMPB vor dem Überlauf sein nächstes Ziel schon geschrieben. Er darf dabei noch laufen.

| Nachweis in CPU-Takten | OCR0B ohne laufenden Vorgänger | OCR0B mit laufendem Vorgänger | Überlauf bis Quittung |
|---|---:|---:|---:|
| I = 36, beliebige relative Phase | 3.838 | 3.436 | 15.301 |
| I von 31 bis 254, beliebige relative Phase | 3.838 | 3.436 | 15.539 |
| I ab 30, einschließlich Teilstücken, normales Raster | 3.946 | 3.817 | 14.779 |
| Strikte Frist | 4.032 | 4.032 | 16.384 |

Die Grenzen gelten mit den in den Prüfungen benannten Voraussetzungen zu Registerzugriffen, Interrupts, Stack, durchgehend laufenden Uhren und gültiger Vorgeschichte. Für die erste und zweite Zeile sind keine kurzen übernommenen Reste erlaubt. Die dritte Zeile umfasst die Richtungswartezeit und Intervallwechsel des regulären Eigentümers. Für I unter 30 folgt daraus weder eine Zusage noch eine tatsächliche Überschreitung.

## Senden während Timer1

Die [verknüpfte PWM-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/43a6457af4d39b85f70f995df1f8523d9f983893/research/task0032-ports/solo_tx_grid.md) verbindet den Heizrahmen, die Tastenabfrage und die Lage des Überlaufs. In dem für beide Timer0-Ereignisse gemeinsamen Fenster kostet COMPB unter den TX-Bedingungen höchstens 724 Takte. Das ergibt 31 weitere in allen Phasen bestandene Rückkehrstellen. Von 4.038 potenziellen Stellen reichen die Bedingungen an 3.813 für alle 16.384 Zeitlagen. Bei 219 ist die Phase maßgeblich, bei sechs zusätzlich der erste COMPA-Termin. Hier gelten engere Betriebsbedingungen als für die obere Timer0-Tabelle.

Die [Rekonstruktion des Sendeguthabens](https://github.com/Nibbels/Repetier-Firmware/blob/348ed8158e0c341ec90e0d6e2a15b8691d112f23/research/task0032-ports/solo_tx_credit.md) verwendet die vier [Pausenfahrten und zwei N238-Spitzen](Task0032-solo-windows.md#sendepause-und-empfang). Nach Zusammenfassung gleicher Anfänge bleiben 1.349 unterscheidbare verschachtelte TX-Zeitpunkte. Bei 116 genügt die Phasenschranke allein nicht. Der bisherige Sendeverlauf schließt bei allen 116 einen Abschluss des nächsten Bytes während TX aus.

- 96-mal sind bereits fünf Pakete offen.
- Viermal fehlt noch der Mindestabstand zum vorigen Byte.
- Dreimal fehlt noch der Abschluss des Vorlaufs.
- 13-mal ist die Eingabe beendet.

Alle acht tatsächlich beobachteten Überschneidungen der sechs Fahrten liegen an abgedeckten Stellen. Die Bedingungen anderer Eingangsfolgen bleiben zu prüfen. Ein zusätzlicher sechster Paketplatz würde bei denselben Anfängen 6.870 mögliche Zeitlagen eröffnen. Die Gegenrechnung misst keinen Byteverlust.

## Neustart nach N169

Bei [N169 mit gesetztem DOR](https://github.com/Nibbels/Repetier-Firmware/blob/69ff676f90a0acba86222d91bc69bf0fb6faff72/research/task0032-ports/solo_restart_tail.md) sind beim Abbruch 155 Pakete gesendet und 150 bestätigt. Alle 3.410 Bytes sind gelesen, 91 stehen noch im Ring. Für das nächste Paket fehlen dem ursprünglichen Sender fünf Bytes Guthaben. Separate Gegenproben spielen zusätzlich Kopien alter Pakete und frische Daten ein.

Der erste Neustart mit erhaltener Heizmarkierung wurde für 111 Restlängen, 640 Zeitlagen, drei frühe Umschaltungen, vier längere Folgen und einen weitersendenden Host geprüft. In allen Fällen bleiben Befehlsausführung, Schritt- und Heizimpulse sowie EEPROM-Schreibvorgänge aus. Bei 105 der 111 kurzen Folgen ist der Ring am Messende leer, obwohl noch ein unvollständiger Rahmen im Parser steht.

**Ein nummeriertes `ok` allein belegt keine Ausführung.** Im fortgesetzten Strom folgen 257 nummerierte Bestätigungen jeweils auf eine thermische Fehlermeldung. Zwischen `RequestStop:` und `// action:cancel` liegen 57 dieser Paare. Beide Abbruchzeilen müssen einzeln erkannt werden. Die Versuche lassen den Bootloader ohne Hostverkehr laufen. Ein weiterer Neustart nach Löschen der Markierung setzt eine frische Sitzung voraus. Reale USB-Puffer, Zeichen über den Baudwechsel, weitere Timer1-Umschaltlagen und beliebige Resetzeitpunkte bleiben offen.

## Erster E-Schritt

Die [fünf neuen Simulatorfahrten und 262.144 Hostfälle](https://github.com/Nibbels/Repetier-Firmware/blob/bb502d83040bb3ac98c33459da396e8c4a60a465/research/task0032-ports/solo_first.md) sprechen dafür, die bestehende Advance-Schwelle auch bei anfangs unbekannter Richtung beizubehalten. Bei 31 absoluten Zielen abwechselnd +1 und −1 erreicht die Firmware den Endstand +1 mit einem Puls beim Entleeren. Die im Hostmodell getestete sofortige Erstfreigabe kostet 61 Pulse. Das Spiegelbild bestätigt den Befund für −1. Mit der Zahl der Wechsel kann die Zusatzarbeit ohne feste Grenze wachsen.

Die 353 X-Anstiege bis zum ersten E-Puls auf N15 entsprechen 2,317 mm X-Weg. Das ungerundete E-Ziel beträgt dort erst 0,88124 Schritte, das anteilige ganzzahlige Linienziel 1,00713. Die Entleerung gleicht den gehaltenen Schritt aus. Aus dem X-Weg folgt keine Aussage über die Länge einer möglichen sichtbaren Drucklücke. Die Alternative zur Erstfreigabe ist verworfen. Die verbleibende Zeit- und Wegabweichung bei anderen Zielverläufen muss weiterhin eingegrenzt werden.

## Gemeinsamer Stand mit Task0039

Der [Abgleich der vier vollständigen Archive](https://github.com/Nibbels/Repetier-Firmware/blob/0852b82056e5dcab533c7c19aff200b5c493b136/research/task0032-ports/solo_consumer_pair.md) bindet 852 Dateien und prüft je Paar 512 Abhängigkeitsdateien. Für die 51 gemeinsamen Solo-Übersetzungseinheiten sind alle 3.669 lokalen Zuordnungen zu 196 Dateien gleich. Von 262 Dateien der Arduino-Hostprüfungen stimmen 252 bytegenau überein. Alle zehn übrigen Differenzen sind einzeln erklärt. Zwei Aufrufe ohne eigene CI-Ausgabe wurden mit 34 Übersetzungen lokal nachgeprüft.

Beide neuen Bauwege liefern bei 3.437 Dezimaleingaben identische Ergebnisse, Taktzahlen und Stapelwerte. Alle 191 historischen Ganzzahleingaben sind weiterhin aktiv. Die [P0-Prüfung mit 48 von 48 und 366 Gegenproben](Task0032-m400.md#bestätigung-des-prüferstands) gilt unverändert. Benutzte Vergleichsprogramme und Test-Header bleiben erhalten.

## Was bis zum Abschluss bleibt

- **H1** erfordert einen tragfähigen Ausführungsweg für die Schritte mit eigenständigem Profiltakt. Die zeitliche Last des gesamten Aufrufs, die E-Bedienung bei wechselnder Last und Druckkorrektur sowie die [Vorschubumkehr bei null oder einem Platz](Task0032-solo-windows.md#anlauf-bei-null-oder-einem-platz) bleiben maßgeblich. Eine Änderung muss den Vergleich der drei identischen Sollprofile einschließlich der M400- und E-Bilanzen bestehen.
- **H2** erfordert gemeinsame Zeitgrenzen für weitere Paketfolgen, veränderte Vorgeschichten, volle Puffer, beschädigte Eingaben, tatsächliche Neustartübergänge und die Nebenaufgaben. Die Ansätze für Timer0, die PWM-Phasen und die sechs Sendefolgen haben unterschiedliche Voraussetzungen. Sie ergeben keinen gemeinsamen Dauerlastnachweis.
- **H3 und H4** erfordern die unabhängige Prüfung und Erhaltung der Nachweise für das endgültige Abbild zusammen mit Task0039. Jede Änderung des Maschinenprogramms braucht eine erneute Zuordnung und Prüfung. Die aktiven historischen Eingaben bleiben erhalten. Die Freigabe am Drucker und Task0036 bleiben getrennt.
