# Task0032 · RF2000 Solo · Zwischenstand am 27. Dezember 2026

**Nachtrag.** [Die wiederhergestellten Tests und der automatisch verknüpfte Entwicklungsstand](Task0032-solo-entry.md) lösen den folgenden historischen Zwischenstand ab. H2 bleibt offen. Kein Flash.

**Vor der Integration.** Im AVR-Modell behebt eine zweite frühe Interruptauswahl den [dokumentierten Byteverlust von #2992](Task0032-joint-solo.md). In einem anderen Druckabschnitt verliert auch dieser Versuch ein Byte. Eine dritte Auswahl hat beide konkreten Fälle im lokalen Vergleich entschärft. Zum Zeitpunkt dieser Messung enthielt das Standardprogramm keine dieser Änderungen.

**Stand der Nachweise.** Die Ergebnisse ab dem 8-mm-Fall sind aus den Ausgaben der lokalen Diagnoseläufe festgehalten. Nach dem Wechsel der Arbeitsumgebung fehlen deren noch nicht eingecheckte Skripte und Rohspuren. Dieser Bericht hält die Eingaben, die beobachteten Grenzen und den Wiederholungsbedarf fest. Er ist keine Abnahme. Die frühere Referenz und die [Prüfer für #2992 und den ersten Versuch](https://github.com/Nibbels/Repetier-Firmware/blob/2408ecbe6b074a68c2ca298e519645047330ef60/research/task0032-ports/README.md#joint-rf2000-solo-clocks) sind weiterhin versioniert.

## Entscheidung für den nächsten Lauf

1. Den 8-mm-Fall als wiederholbaren Test vor jeder Übernahme sichern. Beide bekannten Verluste zunächst am jeweils betroffenen Programm nachstellen. Messfehler durch ausgelassene Bytes, einen verfälschten DOR-Status oder eine fehlende Startlage müssen den Prüfer scheitern lassen.
2. Die dritte frühe Auswahl am automatisch verknüpften RF2000-Solo-Programm prüfen. Die Lage der Interruptfunktionen unterscheidet sich vom Vergleich mit festgehaltener Anordnung. Adressen und Zeitgrenzen neu aus dem jeweiligen ELF bestimmen. Die separate E-Nachprüfung erhalten.
3. Beide kritischen Pakete, die unverschobenen Druckfolgen, Extruder und Advance, Stopppfad, ADC, PWM, Timer und Kaltstart mit genau diesem Stand erneut prüfen. Erst dann über die Übernahme und das reguläre Standardimage entscheiden. H1 bis H4 bleiben offen. Weitere Modelle und Dual sind zurückgestellt.

## Zweiter Verlust bei 8 mm

Der Versuch verwendet RF2000-X44, einen Extruder, X44 Auto, 98 mm/s, die ursprüngliche F5880-Folge mit 256 V2-Paketen zu je 22 Bytes, 1-ms-Abholung der Bestätigungen, q = 14.528, m = 0, Kompensationsphase 0 und Mesh-Stützstellen bei 8, 10 und 12 mm. Der einzige Firmwareeingriff für den ersten Versuch ist das zusätzliche NOP zwischen SEI und CLI nach dem vorläufigen OCR1A-Wert 61.000. Die Peripherie hat im Modell bei Zeitgleichheit Vorrang.

Das Paket mit Index 91 trägt N106. Die für den Kredit benötigte Bestätigung ist bei Takt 11.134.016 vollständig auf der Leitung. Der Host holt sie bei 11.136.000 ab. Er darf ab 11.136.001 senden. Das Modell belegt einschließlich N106 110 der 127 zugelassenen Bytes.

- Zunächst wurde der Paketbeginn um 20.064 + d Takte verzögert, d von 0 bis 639. Alle 640 Zweige mit je 22 Lesungen blieben innerhalb der Frist. Die geringste Reserve betrug 246 Takte. Das Verschieben verändert bereits die vorherige Bedienung des Extruders.
- Für jede der 21 späteren Bytepositionen i von 1 bis 21 wurde danach die Verzögerung 20.064 − 640 × i + r geprüft, mit r von 63 bis 639 in Schritten zu 64. Von 210 gezielten Fällen verfehlten 16 die strenge Frist. Zehn verloren tatsächlich ein Byte. Zwei weitere hielten ein Byte kurz im Schieberegister. In vier Fällen am Paketende fehlten weitere Bytes für einen Überlauf.
- Für i = 11 wurde der Start in allen 640 Lagen nachgerechnet. Das zwölfte Byte ist dann bei 11.156.681 + d vollständig. Die folgenden Grenzen gelten für die Verzögerung 13.024 + d ab dem frühesten zulässigen Start. Zehn Fälle sind in beiden Reihen enthalten. Das Kriterium ist eine abgeschlossene UDR-Lesung strikt vor 1.280 Takten. Die Anzahlen sind keine Fehlerquoten im Druckbetrieb.

| d | Anzahl | Ergebnis |
|---:|---:|---|
| 0–443 | 444 | Rechtzeitig. Bei 443 endet die Lesung des zwölften Bytes bei 11.157.157. |
| 444–493 | 50 | Jeweils Byte 14 verloren. Byte 15 trägt DOR. Die Firmware setzt die Verlustflags auf 0x08. Das höchste Alter des zwölften Bytes beträgt 1.353 Takte. |
| 494–516 | 23 | Wartezeit von 23 bis 1 Takt im Schieberegister ohne Verlust. |
| 517 | 1 | Exakt 1.280 Takte ohne Verlust. Die strenge Grenze ist verfehlt. |
| 518–639 | 122 | Wieder innerhalb der Grenze. |

Bei d = 447 endet der Timer1 mit dem Z-Schritt bei 11.157.613 und Z-Alter −680. Der Extruderdienst läuft von 11.157.615 bis 11.157.760. Der nächste Timer1 beginnt bei 11.157.762. PWM belegt die erste Öffnung von 11.157.927 bis 11.158.191, der Timer0-Überlauf die zweite von 11.158.192 bis 11.158.272. Das vierzehnte Byte geht bei 11.158.432 verloren. Die Lesung des zwölften endet bei 11.158.478, also 46 Takte später. Das DOR-Statusbit wird bei 11.159.192 gelesen. Diese Versuche beobachten die kritische Paketstrecke ab der vorbereiteten Druckfolge bis zu einem Zeitpunkt im Hauptprogramm ab 11.161.300. Der Nachweis des anschließenden Stopps auf #2992 gilt nur für den dort geprüften Stand.

## Vergleich der drei frühen Öffnungen

Beim zweiten Versuch kommt ein weiteres NOP in dieselbe Eintrittsfolge. Für den Vergleich wurde die bisherige Speicheranordnung festgehalten. Zur Vermeidung geänderter Vorgeschichten wurde jeweils nur der kritische Timer1-Aufruf mit den alternativen Instruktionen ausgeführt. Die laufenden Register, SRAM, FIFO und Peripheriezustände blieben erhalten. Diese Prüfung endet an der Rückkehr aus dem Interrupt.

| Vergleich | Beobachtung |
|---|---|
| 8 mm, 88 unterschiedliche kritische Eingangszustände aus 16 + 74 Fällen mit zwei Überschneidungen | Die erste betroffene UDR-Lesung kommt jeweils 172 Takte früher. Höchstes Alter 1.181, kleinste Reserve 99 Takte. |
| 8 mm, N106 ab vorbereiteter Druckfolge mit drei Öffnungen, 13.024 + d | 640 von 640 Paketstarts mit Z-Flanke innerhalb des Empfangs. Alle 14.080 Lesungen innerhalb der Frist. Kleinste Reserve 418 Takte. |
| 19 mm, ursprünglicher Eintritt von #2992, Versätze 283–343 | 61 von 61 Vergleichen mit intaktem Empfang im beobachteten Interrupt. Maximal 1.167 Takte, Reserve 113 Takte. |

Im automatischen lokalen Link verschob sich der Timer1-Eintritt von 0x290bc nach 0x9376. Die erste Öffnung lag bei 0x955c statt 0x292a2. Deshalb gelten die Zahlen der Tabelle ausschließlich für den isolierten Vergleich. Ein gleicher Gesamtumfang von 247.952 Flash-Bytes genügt nicht zur Übertragung. Die abschließende Prüfung am automatisch verknüpften Programm wurde nicht beendet.

## Weitere Beobachtungen mit zwei Öffnungen

Die 14 unverschobenen Verläufe aus der [bisherigen Messreihe](Task0032-joint-solo.md#14-vollständige-bewegungsfolgen-mit-z-korrekturen) verarbeiteten 78.848 Bytes. Gezählt wurden 205.614 Timer1-Aufrufe, 252 steigende Z-Flanken, 161.331 ADC-Lesungen, 5.040 abgeschlossene Messblöcke und 29 Timer3-Überläufe. Das höchste beobachtete Bytealter lag bei 1.068 Takten. Jeder Lauf endete mit 896 Netto-E-Schritten ohne Restschuld oder verbliebenen Vorhalt. Erst am Schluss war die Queue leer. Diese unverschobenen Verläufe allein ließen den Verlust in N106 unentdeckt.

Bei der Kompensationsphase 91 endete die Spur 21 Takte vor der nächsten ADC-Startflanke. Alle 11.524 fälligen Messwerte wurden gelesen. Beim Wiederaufbau des Prüfers den bereits geschriebenen Startauftrag, das Steuerwort, die exakte nächste Prescaler-Flanke und die vorige vollständige Lesung prüfen. Die noch ausstehende Startflanke darf nicht als ausgeführte Messung zählen.

Bei 19 mm verlängerte sich das Intervall zwischen erster und letzter X-Flanke von N17 bis N269 um 327.844 Takte. Die Periodenvorgaben änderten sich um +328.791, der Rest um −947 Takte. Bereits bei N37 ergaben dieselben 213 Schritte ein Messintervall von 30 statt 31 ms. Bei N156 sank die Queue während der Vorbereitung auf 31 statt 32 Plätze. Elf von 36 Messungen lagen auf verschiedenen Seiten der Filtergrenze. Die Zeitänderung lag über alle Fälle zwischen −4,32 und +4,53 Prozent. Die Nachschubregel blieb unverändert.

Der modellierte Kaltstart speicherte X44 Auto mit dem identischen EEPROM-Inhalt wie #2992. Ohne PID-Daten wurde die Heizanforderung abgewiesen. Mit synthetischen PID-Daten kam der Abschaltbefehl in 640 Startlagen an. Bis X4 Low vergingen ab vollständigem Zeilenende maximal 7.399 Takte. Das beschreibt den simulierten Ausgang. Aufheizverhalten, Lüfter und Mechanik am echten Drucker sind ungeprüft.

## Identitäten für die Wiederholung

| Messung | SHA-256 des HEX |
|---|---|
| #2992 | `da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1` |
| Zwei Öffnungen | `16caa850afba6c17298eb3c77d9856b0dd7f21fce35cc1afecc1aaee5b778723` |
| Drei Öffnungen, festgehaltene Speicheranordnung | `900b114915438a4cbdc589a23e4e2431c6177fba0a23e710f7d75874202d3446` |
| Drei Öffnungen, automatische Speicheranordnung | `5a25f2718aba1af13332631dfacff84f99f252e9fd69be314e0c3531b43861c1` |

Keine der lokalen Dateien ist als Firmware für den Drucker bereitgestellt. Referenzquellen, Arduino-Archiv und Leitungseingaben stehen im [ursprünglichen Protokoll](Task0032-joint-solo.md#stand-und-reproduktion).
