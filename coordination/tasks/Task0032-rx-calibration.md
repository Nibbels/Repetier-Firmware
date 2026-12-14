# Task0032 · Empfang und Temperaturumrechnung

**Auf dem Entwicklungszweig integriert und geprüft.** Im Vergleich zu [#280](Task0032-mesh-transport.md) beendet der RF2000 bei 20.000 Kommentarbytes/s 62 statt 54 von 66 Läufen. Alle bisherigen Erfolge bleiben erhalten. Mit Advance bestehen jetzt auch 42 und 44 mm/s bei allen vier Startversätzen. Die vier Verluste bei 60 und 75 mm/s und der langsamere Bildschirmaufbau unter Last bleiben offen.

Die Firmware legt fünf häufig benutzte Felder vor den 96-Byte-Inhalt von `ReceiveFrame`. Bei der Sensorauswertung berechnet sie das ganzzahlige Produkt im Zähler der linearen Interpolation in 32 Bit und wandelt es einmal in `float` um. Division und Addition bleiben in der bisherigen Reihenfolge. Sechs konstante Steigungen für die Korrektur belegen auf kalibrierten Boards zusammen 24 Bytes im Programmspeicher. Sie sind in der Nettoänderung enthalten.

Die Reihenfolge der Dienste bleibt erhalten. Kein zusätzliches Parsen und keine neue Antwort vor einer fälligen Temperaturregelung. Der [frühere Versuch mit derselben Erfolgszahl](Task0032-rx-layout.md) konnte dort auf den Sender warten. Ringkapazität und Leselimit bleiben jeweils bei 127 Bytes, beide Schutzfristen bei 200 ms.

## Empfang am RF2000

Verglichen werden dieselben sechs binären Bewegungen mit 108 Bytes und anschließend 10.000 Kommentarbytes bei 16 MHz. Die Tabelle zeigt den höchsten Rückstand zwischen UART-Lesen und Übernahme durch die Firmware in Bytes. Das Tempo ist die Vorgabe. Advance ist auf 20 ms eingestellt. Alle acht Fälle endeten zuvor mit Verlust.

| Solltempo | 0 Takte | 640 Takte | 4.096 Takte | 16.000 Takte |
|---|---:|---:|---:|---:|
| 42 mm/s | 115 | 115 | 109 | 111 |
| 44 mm/s | 122 | 121 | 123 | 123 |

Bei 44 mm/s ohne Versatz treffen im maßgeblichen Belegungsfenster 250 Bytes ein, 128 werden abgeholt. Die längste Pause außerhalb des Lesers dauert 86.852 Takte. In dieser Pause wächst der Rückstand von 1 auf 109. Für den Temperaturdienst fallen 22.136 eigene Takte an.

### Die vier Verluste

Jeweils ohne Startversatz. Zeit bis zum ersten Verlust ab Beginn der Kommentarfolge in CPU-Takten. Die letzten drei Spalten beziehen sich nur auf das zusammenhängende Belegungsfenster, das zum Verlust führt.

| mm/s | Advance | #280 | #281 | Eingänge | Abgeholt | Vordergrundtakte pro Eingang |
|---|---|---:|---:|---:|---:|---:|
| 60 | aus | 968.351 | 4.558.751 | 128 | 0 | 191,9 |
| 60 | an | 203.809 | 203.811 | 255 | 127 | 116,6 |
| 75 | aus | 248.991 | 289.952 | 361 | 233 | 127,4 |
| 75 | an | 203.551 | 203.551 | 255 | 127 | 106,3 |

**60 ohne Advance.** Die Ursache im letzten Fenster ändert sich. Bei #280 wurden noch 381 von 509 Bytes während des Rückstands übernommen. Jetzt ist der Puffer vor der Pause leer. Von 101.780 Takten belegt Timer1 71.540. Von den verbleibenden 24.559 Vordergrundtakten gehen 22.123 an die Temperaturregelung. Der Verlust tritt 224,4 ms später ein. Hier lohnt sich eine weitere Verkürzung des zusammenhängenden Temperaturdienstes. Eine zusätzliche Aufforderung zum Lesen unmittelbar davor würde beim leeren Ring nichts abholen.

**Die übrigen drei Fälle.** Im letzten Fenster läuft kein Temperaturdienst. Selbst der gesamte gemessene Vordergrund geteilt durch die Eingänge liegt unter dem kürzesten beobachteten Abstand von 137 eigenen Takten zwischen zwei Kommentarbytes innerhalb eines Leseaufrufs. Das erklärt den wachsenden Rückstand in diesen Verläufen. Es ist keine allgemeine Untergrenze für künftige Implementierungen. Hier zuerst Timer1-Anteil und Kosten pro Byte gemeinsam prüfen. Ein größeres Leselimit allein hat im [Vorversuch](Task0032-rx-layout.md) die Verluste bei 44 mm/s ebenfalls nicht verhindert.

**UART.** In allen 108 Hauptläufen und 36 Zusatzphasen bleibt der Abstand vom Ende einer Registerlesung bis zum übernächsten tatsächlich abgeschlossenen Zeichen positiv. Das Minimum sinkt von 183 auf 119 Takte im Verlustpräfix bei 60 mm/s ohne Advance. Unter den vollständigen Läufen sind es 183 → 185 Takte. Die vier beobachteten Verluste betreffen den Softwarepuffer. Hinter dem ersten Verlust endet der Nachweis des jeweiligen Präfixes.

### Zusätzliche Startphasen bei 60 und 75 mm/s

Die weiteren zwölf Fälle pro Programm bleiben außerhalb der festgelegten 66er-Serie. Sie verschieben nur die sechs G1 gegenüber der festen Kommentarfolge und dem regulären Dienst. Alle zwölf scheitern unter beiden Ständen. In der Tabelle steht die Nummer des ersten verlorenen Kommentarbytes, gezählt ab 1.

| Solltempo | Advance | +640 Takte | +4.096 Takte | +16.000 Takte |
|---|---|---:|---:|---:|
| 60 | aus | 1.147 → 5.724 | 1.286 → 5.720 | 1.203 → 5.724 |
| 60 | an | 255 → 255 | 255 → 1.017 | 255 → 255 |
| 75 | aus | 298 → 358 | 285 → 322 | 313 → 377 |
| 75 | an | 255 → 255 | 255 → 259 | 255 → 255 |

- Bei 60 ohne Advance treffen in allen drei Zusatzphasen wieder 128 Bytes ohne Übernahme ein. Der vorher leere Ring läuft während des Temperaturdienstes voll. Dieser belegt hier 20.406 bis 20.443 eigene Takte.
- Bei 60 mit Advance und +4.096 Takten reichen die gesamten Vordergrundtakte rechnerisch für mehr als 137 Takte je Eingang. Von 177.699 Takten entfallen aber 44.614 auf andere Aufgaben. Sieben Aufrufe übernehmen jeweils 127 Bytes, dann fehlen 128. Die einfache Erklärung über die gesamte verfügbare Rechenzeit gilt hier nur eingeschränkt. Diesen Fall bei einer Änderung der Arbeitsteilung getrennt prüfen.
- Bei 75 mit Advance und +640 bzw. +16.000 Takten setzt die Verlustmeldung 121 bzw. 2 Takte früher ein. Beide Male ist das erste verlorene Kommentarbyte weiterhin Nummer 255. Der Abschluss dieses Bytes auf der Leitung liegt unverändert. Bei den übrigen zehn Zusatzfällen setzt die Meldung später ein.

## Temperaturwerte und Kosten

Der Hosttest vergleicht zwei eingefrorene Prüfsummen für jeweils 256 Sensor-IDs × 4.096 ADC-Werte je Lesepfad. Die Tabellenprüfung erfasst auch die Extrapolation unterhalb des ersten Stützpunkts. Differenzen passen in die vorzeichenbehafteten 16-Bit-Zwischenwerte des AVR, die erreichbaren Produkte sind exakt mit der 24-Bit-Signifikanz von binary32 darstellbar. Die 609 Reglerfälle bestehen.

Zusätzlich wurden die Funktionen beider AVR-Programme jeweils über ihre tatsächlichen Einsprungadressen mit identischen Eingaben ausgeführt. Alle zwölf Kennlinien × 4.096 Rohwerte × vier Boards (196.608 Paare) liefern bitgleiche Werte vor und nach der Korrektur. Für die beiden linearen Sensorvarianten kommen je kalibriertem Board 8.192 exakt darstellbare Eingangswerte an der Korrekturfunktion hinzu. An jedem der sechs Kalibrierpunkte stimmen auch der unmittelbar kleinere und größere darstellbare Wert sowie der Punkt selbst überein. Beim RF1000 entfällt die Korrekturfunktion. Die beiden linearen Reihen sind dort nur Identitätskontrollen.

| Funktionsumfang | Höchster gemessener Aufwand #280 → #281 | Ersparnis je Eingabe |
|---|---:|---:|
| RF1000, Kennlinie | 1.568 → 1.408 | 9–203 Takte |
| RF2000, v2 und X44, Kennlinie und Korrektur | 3.562 → 2.783 | 33–839 Takte |
| Dieselben drei, nur Korrektur bei linearen Eingängen | 1.990 → 1.414 | 24–644 Takte |

Gemessen einschließlich Rückkehr aus dem jeweiligen Helfer. Aufruf von außen, ADC-Zugriff, Regler und Interrupts sind davon getrennt. Der Vergleich legt keine allgemeine Obergrenze für die Regelung fest.

Die [zusätzlichen Hosttests](https://github.com/Nibbels/Repetier-Firmware/commit/b32490559fef0e48cd0899996af71090fe1fa478) prüfen alle 832 Kombinationen von Antwort und TX-Belegung sowie 28 Fälle an der Übergabe zur Temperaturregelung. Eine anstehende thermische Störung behält Vorrang. Blockierende Antworten bei angehaltenem Sender bleiben als Gegenfälle erhalten. Das Ergebnis gilt für die bestehende Dienstreihenfolge.

## Bewegung, Anzeige und echter Befehlsdurchsatz

108 Hauptläufe ergeben 104 vollständige Verläufe, vier RX-Verluste und keinen regulären Fortschrittsabbruch. Vergleichbar abgeschlossen sind 102 Paare. Auf deren 257.760 Schritten stimmen die Perioden 249.898-mal überein. In acht Kurzbefehlsläufen ändert sich die Planung mit dem Nachschub. In 40 weiteren Verläufen wird die Skalierung an anderen Schritten wirksam. Geometrie, Nettoschritte, Zwischenstopps, E-Rückpulse und größter offener E-Betrag je Paar stimmen überein. Bei je einem Kurzbefehlslauf auf RF1000 und RF2000v2 steigt die Queue-Spitze von 18 auf 19.

- **RF2000 mit Advance, 150 mm/s Vorgabe.** 12/12 Startphasen vollständig, je 3.072 X- und 384 E-Nettoschritte ohne Zwischenstopp. Im mittleren Abschnitt ändert sich die X-Rate je Phase um −0,018 bis +0,022 %. Die kleinste beobachtete Fortschrittsreserve steigt von 49,290 auf 50,727 ms. Die geringste Reserve der Heizfreigabe sinkt von 4.670 auf 4.625 Timer-Ticks zu 16 µs.
- **Erzwungener Stillstand.** Alle acht Fälle bei 75 und 150 mm/s schalten ab. LOW folgt der Fortschrittsfrist um bis zu 32,637 ms. Beim RF1000 mit 75 mm/s sind es diesmal 32,621 statt 0,365 ms. Unter 150 mm/s sind es auf diesem Board 0,109 statt 32,589 ms. Diese Phasenabhängigkeit bleibt Gegenstand der Sicherheitsabnahme.
- **LCD.** Beim ersten vollständigen Aufbau auf dem RF2000 mit Advance und 64 kurzen G1 vergehen ab Simulationsbeginn 269,087 → 266,229 ms. Das 100-ms-Ziel bleibt verfehlt. In vier von 102 Paaren kommt die erste Seite später, maximal um 24,5 µs. Pro Besuch wird weiterhin höchstens ein Byte übertragen. Die Controllerwerte bei ADC 2.048 stimmen in allen Paaren überein. Die höchste gemessene Eigenzeit der Temperaturregelung sinkt von 24.687 auf 22.233 Takte.
- **64 kurze G1 im Kreditverfahren.** In allen acht Paaren auf vier Boards steigen die bis zur letzten Bestätigung gemessenen Byteraten um 0,47–1,18 %, die Raten bis zur Befehlsverarbeitung um 0,50–1,21 %. Die mittlere X-Rate über den gesamten Bewegungsverlauf ändert sich um −0,03 bis +0,60 %. Beim RF2000 mit Advance sind es 4.483,33 → 4.536,15 bestätigte Bytes/s und 4.434,89 → 4.488,35 verarbeitete Bytes/s. Zwischen zwei Kommentarbytes desselben Leseaufrufs sinkt der beobachtete Eigenaufwand in den langen Kontrollläufen von 155–182 auf 137–159 Takte.
- **Aufwand für Befehle.** Allein die Ausführung der 64 G1 benötigt 2.039.276 bis 2.085.473 eigene Takte. Für 1.152 Bytes bei 20.000 Bytes/s wären insgesamt 921.600 Takte verfügbar. Beim RF2000 mit Advance entfallen im gemessenen Ausführungsprofil 596.736 Takte auf den Planer und 474.554 auf die Aktualisierung. Die beiden Anteile sind exklusiv erfasst. Eine Verbesserung des reinen Empfangs reicht für dieses Befehlsprofil nicht aus.
- **Advance.** Im Kurzbefehlslauf auf RF2000v2 und X44 wächst der größte kurzzeitige Vorlauf von 10 auf 11 Schritte. In den 16 getrennten Mischfällen mit unterschiedlichen E-Anteilen und gebündelter Ankunft bestätigen beide Stände je 128 Befehle mit 2.304 Bytes und 288 E-Nettoschritten. Die Rückpulse bleiben bei 64 ohne und 116 mit Advance. Am Ende sind kein Schritt und kein Vorlauf offen. Das ACK-Zeitfenster verändert sich je nach Fall um −9.152 bis +5.440 Takte. Je Lauf wurden 24 Negativkontrollen erkannt.

## Transport und Abschaltung

Alle Zeitangaben hier sind Messungen an den gelinkten AVR-Programmen bei 16 MHz. Bei FE beginnt die Messung mit dem bleibend gesetzten UART-Fehlerflag und endet an der Fehlersperre. Bei M112 zählt der Abstand vom vollständigen Befehl auf der Leitung bis zur Übernahme. Beim Überkredit beginnt die Messung mit der Registrierung des Software-Ringverlusts.

| Board | FE ohne Heizlast | FE unter Heizlast | M112 ohne Heizlast | M112 unter Heizlast | Überkredit |
|---|---:|---:|---:|---:|---:|
| RF1000 | 42.018 → 42.182 | 3.042 → 3.022 | 7.051 → 6.403 | 6.310 → 6.192 | 2.907 → 1.868 |
| RF2000 | 60.639 → 60.633 | 2.640 → 2.628 | 27.559 → 21.170 | 5.984 → 5.823 | 917 → 5.047 |
| RF2000v2 | 60.552 → 41.245 | 2.191 → 2.575 | 27.151 → 22.597 | 6.124 → 5.749 | 3.618 → 692 |
| RF2000-X44 | 42.202 → 42.198 | 3.114 → 3.062 | 15.466 → 11.563 | 6.001 → 5.937 | 1.603 → 1.521 |

**RF2000v2 unter Heizlast.** Das fehlerhafte Byte endet beide Male bei 1.712.616. Das Flag wird bei 1.713.062 → 1.712.869 gesetzt. Die Sperre folgt bei 1.715.253 → 1.715.444, LOW am Hotend 0 jeweils 230 Takte darauf. Das ergibt ab Flag 2.421 → 2.805 Takte (+24 µs), ab Drahtende 2.867 → 3.058 Takte (+11,94 µs). Zwischen Flag und Sperre bleibt es bei einer steigenden X-Flanke. Eine steigende E0-Flanke kommt hinzu. Die erste Timer1-Rückkehr liegt bei 1.716.768 → 1.716.719. Im neuen Lauf waren der letzte STOP bei 1.706.535 und sein Softwareabschluss bei 1.710.995. Der Bus ist frei, die interne Programmierung bis 1.750.723 offen. Keine Veröffentlichung im RAM. Die Möglichkeit eines nach einem Neustart bereits geänderten Werts bleibt bestehen.

**Bewusster Verstoß gegen den Host-Kredit.** Die Spalte mit den Flanken zählt steigende STEP-Signale vor der Sperre. Der Endpunkt des Tests ist die erste Timer1-Rückkehr danach. Auf allen Boards bleibt der Empfang nach Verlust gesperrt, und von der Fehlersperre bis zu diesem Endpunkt gibt es keine weitere STEP-Flanke.

| Board | Erste Zeile über Kredit | Erste verlorene Byte-ID | X/E0 vor Sperre | Takte von Verlust bis Timer1-Rückkehr |
|---|---:|---:|---:|---:|
| RF1000 | 21 → 21 | 217 → 217 | 1/1 → 0/1 | 4.801 → 2.645 |
| RF2000 | 16 → 17 | 166 → 167 | 0/0 → 1/2 | 1.826 → 6.110 |
| RF2000v2 | 21 → 21 | 207 → 217 | 1/1 → 0/0 | 5.288 → 1.888 |
| RF2000-X44 | 21 → 18 | 217 → 178 | 0/1 → 0/0 | 2.377 → 2.295 |

Der frühere Verlust auf dem X44 bleibt ein Nachteil. Beim RF2000 verschiebt sich der Verlust um 15 Takte nach hinten, die Übernahme ab Verlust dauert 4.130 Takte länger. Davon entfallen 3.720 zusätzliche Takte auf Interrupts und 410 auf den Vordergrund. Der Hauptcode setzt jetzt in der PID-Prüfung fort, vorher im Empfang. Die Schutzreaktion für andere Ankunftsphasen bleibt offen. Beide Änderungen betreffen den Überlastversuch außerhalb des erlaubten Kredits. In den acht regulären Kurzbefehlsläufen bleibt der höchste Rückstand bei 126 Bytes.

**EEPROM.** 32 positive Dienstverläufe und sechs Kontrollen ohne überlappenden Empfang. Der höchste gemessene Ringstand ist nach oben durch 120 Bytes begrenzt. Nach dem beobachteten Dienst verbleiben mindestens 1.067.774 Takte Bewegungsreserve. Alle positiven Fälle prüfen abgeschlossene Programmierung und identisches Zurücklesen vor Veröffentlichung. Im Kontrollfall des RF2000 (Takt 1.592.925) und X44 (1.602.459) sind beide Lesereihenfolgen für TWCR belegt. Die früheren Kombinationen mit der Sendereihenfolge bleiben im Prüfstand zu #280 erhalten.

## Ressourcen

| Board | Flash in B | Änderung | zusätzliche Reserve | statisches SRAM | bedingt frei |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246.312 | −164 | 7.384 | 5.460 | 921 |
| RF2000 | 253.230 | −202 | 466 | 5.594 | 772 |
| RF2000v2 | 253.190 | −202 | 506 | 5.614 | 752 |
| RF2000-X44 | 248.158 | −200 | 5.538 | 5.460 | 908 |

Die Reserve berücksichtigt Recovery-Bereich und Projektpuffer. Der statische SRAM-Bedarf, die Vordergrund-Stackdiagnose (1.668 / 1.682 / 1.682 / 1.680 Bytes) und die bedingte Timer1-Stackgrenze einschließlich Rücksprungadresse (103 Bytes) bleiben gleich. Die bedingten Obergrenzen in Tabellenreihenfolge bleiben für Timer1 einschließlich Eintritt bei 12.850 / 13.172 / 13.172 / 12.802 Takten und für die Reaktion der Heizfreigabe ab Compare-Gleichheit bei 22.940 / 23.796 / 23.796 / 23.183 Takten. RX und UDRE bleiben bei 83 und 84 Takten. Dafür gelten die Voraussetzungen der jeweiligen Analyse.

## Nachweis

- [PR #281](https://github.com/Nibbels/Repetier-Firmware/pull/281) auf Basis `a9ed3e820a4bb6a399c98b88be83cd470248fdf5`, Quelländerung [cb4eda5d](https://github.com/Nibbels/Repetier-Firmware/commit/cb4eda5d422599e467b3c7082459901ce847a36a), Head `9b553d15ad60411698f3b0d6040d42a442872b81`, Testmerge `a3012ab655563d7c92277cc458c73c30e3c80c88`.
- [Canonical #2893](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49361247841), [Native #1329](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49361247854) und [Simulation #1849](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49361247830) bestanden. Der erste Canonical-Job brach nach dem Shutdown des Runners vor dem Upload ab. Der Wiederholungslauf auf demselben Testmerge lieferte das geprüfte ZIP `16801976824`, 84.846.086 Bytes, SHA-256 `54da00f7698f0f23506a95504cdf0783e326df00a93cf33a93280785891382ab`.
- [Main nach Merge](https://github.com/Nibbels/Repetier-Firmware/commit/d91c697258a19e1a65d42b09d6f1f2a670a8447c) mit exakt demselben Git-Baum wie der Testmerge. Push-Prüfungen [#2894](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49385081026), [#1330](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49385081035) und [#1850](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49385081090) bestanden auf `d91c697258a19e1a65d42b09d6f1f2a670a8447c`. ZIP `16810497487`, 84.846.354 Bytes, SHA-256 `f0e952d598e98e59b366ef3b6464e2a01000ae260b882583c44943982b8c2a95`. Der Vergleich mit #2893 bestätigt 20 von 20 identischen Firmwaredateien (ELF, HEX, EEP, BIN und HEX mit Bootloader je Board) und 148 von 148 identischen Quelldateien. Die Messungen oben stammen aus dem Testmerge. Nach dem geprüften Merge wurden nur Koordinationsdateien in Markdown geändert.
- Für die offenen RX-Vergleiche bei 60 und 75 mm/s liegt das Originalarchiv aus `Nibbels/Repetier-Firmware`, Canonical #2893, unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr281-2893-a3012ab6-artifact-16801976824.zip`. [Upload und vollständiges Zurücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49405683296/job/152067109048) bestätigen die oben angegebene Länge und SHA-256 von Artefakt `16801976824`. Die identischen Firmwaredateien aus #2894 benötigen keine zweite Kopie.
- Referenz ist der [geprüfte Testmerge #280](Task0032-mesh-transport.md#nachweis) mit Canonical #2891, ZIP `16783812674`. Die Firmware von #280 ist zum zugehörigen Main bytegleich belegt.

### Wiederholung

Python-Assertions aktivieren, AVR-Werkzeuge im Suchpfad belassen und für jeden Lauf ein eigenes Ausgabeverzeichnis außerhalb des Quellbaums angeben.

1. Am [Vergleichsstand](https://github.com/Nibbels/Repetier-Firmware/tree/bd941b0609cc392bb42cc3a8d4c2c1a0fc00a882/tools/task0032) erhält `sensor_curve_pair.py` beide Originalarchive, zuerst #2891, dann #2893, gefolgt von Testmerge-SHA, ZIP-SHA-256 des Kandidaten und Board. Je Board einmal ausführen.
2. Die [Anleitung zu #280](Task0032-mesh-transport.md#nachweis) liefert die Referenz mit dem [Prüfstand zu #2891](https://github.com/Nibbels/Repetier-Firmware/tree/e1de09c10f1f19d21209aab3db52e3b2f85cf910/tools/task0032). Für #2893 am neuen Vergleichsstand `g1_combined_matrix.py`, `g1_rx_phases.py` und `g1_ratio_matrix.py` je mit `--archive` und eigenem `--work` ausführen. `g1_rx_window.py` erhält das Hauptverzeichnis als `--work` und das Archiv. Der erste Durchgang der Mischfälle stoppte an der älteren lokalen Empfangsdatei. Der abgeglichene Quellbaum prüft alle 13 vom Leser gebundenen Eingaben je Board und alle Rohdaten erneut.
3. `g1_service_pair.py`, `g1_lcd_pair.py` und `g1_rx_cost.py` verwenden die Hauptverzeichnisse als `--reference` und `--current`. `g1_rx_compare.py` und `g1_rx_uart.py` erhalten zusätzlich die Phasenverzeichnisse über `--reference-extra` und `--current-extra`. `g1_rx_ratios.py` erhält die Verzeichnisse der Mischfälle.
4. Für die Zusatzphasen `g1_rx_high.py` vom neuen Vergleichsstand je einmal mit `--bench` (Stammverzeichnis des zur jeweiligen Version gehörenden Prüfstands), `--archive` und getrenntem `--work` starten. `g1_rx_high_pair.py` erhält die beiden Arbeitsverzeichnisse in der Reihenfolge #280, #281. Alle 24 Präfixe wurden unabhängig bis zur Verlustmeldung nachgespielt. Die Prüfer wiesen 96 veränderte Präfixe und 72 veränderte Fenster ab.
5. Am [Transportprüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/552105b4b2159838fb28f94f5b1f1cbc5932f753/tests) erhält `task0032-mesh-admissions.py` beide Archive in derselben Reihenfolge. Mit `task0032-transport-cut.py` beide Archive je Board mit `--case overcredit` und auf RF2000v2 zusätzlich mit `--case powered` prüfen. Weitere Parameter sind `--board`, `--archive`, `--tested-sha`, `--sha256` und `--out`. `task0032-transport-pair.py` erhält die vier RF2000v2-Verzeichnisse in der Reihenfolge Überkredit alt/neu und beheizter FE alt/neu. `task0032-board-credit.py` erhält für jedes weitere Board den Namen und beide Überkreditverzeichnisse. Alle 74 veränderten Kontrollbefunde wurden abgewiesen.

Die Nachweise gelten für die beschriebenen simulierten Eingaben. Offen bleiben weitere Ankunftsphasen, das gemeinsame Dauerlastziel, die allgemeine Fehlerreaktionszeit, die physische Abnahme und die Gesamtfreigabe.
