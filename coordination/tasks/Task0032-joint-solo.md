# Task0032 · Gemeinsame Zeitprüfung des RF2000 Solo

**H2 fehlgeschlagen. Arduino #2992 bleibt für den Druckerversuch zurückgestellt.** Das unveränderte Standardprogramm für RF2000 mit einem Extruder verliert im AVR-Modell bei einer zulässigen Paketverschiebung ein Byte. Es erkennt den Hardwareüberlauf. Die bisherigen grünen Tests bleiben auf ihre jeweiligen Eingaben beschränkt. Es gab keinen Flash, keine Verbindung zum Drucker und keinen Versuch an der realen Heizung.

## Reproduzierbarer Verlust nach einer Z-Korrektur

Für die Reproduktion genügt die vorbereitete X44-Auto-Druckfolge unten mit q = 14.528, m = 0, erster Stützstelle bei 19 mm und normaler Kompensationsphase. Der Host empfängt ACK 150 beim regulären Millisekundenabruf bei 17.280.000. Die letzte Übertragung dieses ACK war bereits bei 17.264.832 vollständig. Der Host hat einschließlich des nächsten Pakets 110 von 127 Bytes belegt. Der frühestmögliche Drahtstart für Paket 155 (Index 154, N169) ist 17.280.001. Nur der Start dieses Pakets wird um 0 bis 639 Takte verschoben. Alle Bytes liegen 640 Takte auseinander. Weder der Z-Zeitstempel noch Timer3 oder die Sperrzeiten werden im Verlauf geändert.

| Verzögerung in Takten | Anzahl | Ergebnis im Registermodell |
|---:|---:|---|
| 0 bis 282 | 283 | UDR rechtzeitig gelesen |
| 283 bis 318 | 36 | Das dritte Byte geht verloren. Das vierte meldet DOR, die Firmware setzt Bit 3. |
| 319 bis 341 | 23 | 23 bis 1 Takt im Schieberegister, kein Verlust |
| 342 | 1 | Lesung genau bei 1.280, die geforderte strikte Grenze ist verletzt |
| 343 bis 639 | 297 | UDR wieder vor der Grenze gelesen |

Die 36 Fälle sind **keine Fehlerrate**. Das Fenster wurde gezielt gesucht. Ein zweiter Durchgang mit einem zusätzlichen ACK-Abruf bei 17.279.857 verschiebt den Drahtstart um 142 Takte nach vorn. Er bestätigt für alle 498 gemeinsamen Ankünfte dieselben bis zum früheren Ende verfügbaren Lesungen und Verluste. Mit unverändertem warmem Timerursprung sind die Ergebnisse der 640 Zweige des zweiten Durchgangs identisch. Bei ausbleibendem Verlust prüft dieser Durchgang alle 22 Bytes, bei Verlust endet er an der ersten UDR-Lesung. Im regulären Millisekundenversuch werden die ersten fünf Bytepositionen einschließlich des DOR-Status geprüft. Die nachfolgende Reparatur des Datenstroms ist nicht Teil dieses kurzen Versuchs.

### Der Unterschied zwischen 282 und 283 Takten

Beim Versatz 282 endet das erste Byte bei 17.280.899. Es nutzt die letzte Öffnung nach dem Z-Schritt und wird bis 17.280.932 gelesen. Beim Versatz 283 ist es einen Takt später verfügbar. Der frühere UART-Aufruf entfällt und alle nachfolgenden Interruptentscheidungen ändern sich.

| CPU-Zeit ab Versuchsbeginn | Ausgeführter Vorgang bei Versatz 283 |
|---:|---|
| 17.280.258 bis 17.281.388 | Timer1 mit Z-Schritt und neuem Alterswert −555 |
| 17.280.900 | Erstes Byte vollständig, letzte Öffnung des Timer1 bereits vorbei |
| 17.281.389 bis 17.281.722 | Timer0 COMPB mit PWM und ADC |
| 17.281.723 | Neuer Timer1 beginnt |
| 17.281.888 bis 17.282.033 | Timer0 COMPA gewinnt die erste Öffnung für E |
| 17.282.180 | Drittes Byte vollständig, beide FIFO-Plätze noch belegt |
| 17.282.204 | Der nächste Start verdrängt Byte 2, gezählt ab null |
| 17.282.206 bis 17.282.239 | Auswahl von RX und Ende der ersten UDR-Lesung |
| 17.282.953 | Byte 3 mit DOR gelesen, Firmware meldet den Überlauf |

Das erste Byte wartet **1.339 Takte**. Zur strikten Grenze von 1.280 fehlen 60 Takte für eine rechtzeitige Lesung, zur konkreten Verlustgrenze von 1.304 fehlen 36. Bei Gleichstand verarbeitet dieses Modell das Peripherieereignis zuerst. Der ungünstigste Fall liegt 35 Takte jenseits der Verlustgrenze. Das Ergebnis hängt somit nicht allein von der Gleichstandsregel ab.

### Reaktion auf den Überlauf

**Nachprüfung vom 27.12.2026.** Der ursprüngliche Vollpaketprüfer endet am ersten Schreibzugriff des Hauptprogramms auf TIMSK0. Eine getrennte Prüfung verfolgt alle 36 Verlustfälle auf dem unveränderten #2992 bis zum Rücksprung in `serviceTransportFailure()`. Sie lässt für TIMSK0 nur das gesperrte Schreiben in `ExtrusionOutput::resetClock()` bei `0x1ec6e` zu. Die beiden direkten Nachbarn 282 und 319 lesen alle 22 Bytes und bleiben bis Takt 17.361.098 ohne Transportsperre.

**Die Firmware bricht den Druck ab.** In jedem der 36 Fälle fehlt Byte 2 und damit ein Teil des Befehls. Byte 3 meldet den Überlauf. Bei Eintritt in die Fehlerbehandlung stehen 32 Bewegungen in der Queue. Das Hotend hat einen Sollwert von 200 °C und sein Ausgang ist aktiv. Der Bettausgang ist bereits aus. Der folgende Ablauf ist ein terminaler Transportfehler, kein automatisches Wiederholen des Pakets.

| Ereignis | Größter beobachteter Abstand ab Byteverlust | Bei 16 MHz |
|---|---:|---:|
| Transportfehler 3 gespeichert | 70.775 Takte | 4,423 ms |
| Hotend-Ausgang ausgeschaltet | 71.019 Takte | 4,439 ms |
| Bettausgang erneut auf Aus gesetzt | 71.131 Takte | 4,446 ms |
| Bewegungsqueue und Timerrest gelöscht, vor Interruptfreigabe | 71.408 Takte | 4,463 ms |
| Zurück im Aufrufer, beide Sollwerte null | 72.477 Takte | 4,530 ms |

Alle Maxima liegen bei Versatz 290. Die Zeitmessung beginnt beim Verlust im Empfangsregister, 742 Takte vor dem Lesen des DOR-Status in diesem Fall. Zwischen Verlust und Stopp folgen in jedem der 36 Fälle noch 23 X-Impulse, ein Z-Korrekturschritt und zwei E-Impulse. Die erste X-Flanke liegt bereits vor der DOR-Lesung. Die Y-Achse erhält keinen Impuls. Der nächste Timer1-Aufruf während der Fehlerbehandlung dauert 149 Takte und erzeugt keine Schrittflanke.

Der Abbruch sperrt Bewegung und Extrusion. Er leert die Queue, löscht den aktiven Verweis, bricht den Direktauftrag ab und setzt beide Heizleistungen samt Freigaben auf null. Die Ausgänge für X44 und X45 bleiben bei der Rückkehr aktiv. Von den 425 ausgegebenen E-Schritten entfallen 410 auf den planmäßigen Vorschub und 15 auf Advance. Es steht kein Impuls mehr aus. Die Software verwirft den Vorhalt beim Abbruch, die 15 bereits ausgegebenen Schritte bleiben in der Bilanz.

Der zweite Durchlauf bestätigt für alle 38 Startlagen die Zeitstempel des ersten. Getrennte Gegenproben mit 29 gezielten Änderungen an den abgefragten Zuständen und 13 verfälschten oder unvollständigen Ergebnisreihen wurden sämtlich erkannt.

Die Messung endet bei der Rückkehr. Sie deckt weder die anschließende Bedienung noch einen Neustart ab und liefert keine allgemeine Reaktionsgrenze. Das Abschalten nach einem Verlust erfüllt die Anforderung an eine verlustfreie Übertragung nicht.

### Warum die erste Rechnung trotzdem 74 Takte Reserve ergab

Beim unverschobenen Paket ist die erste Auswahl bei 17.280.897. Die letzte freie Gelegenheit **davor** liegt bei 17.280.474. Byte 0 konnte bei unveränderten bisherigen Entscheidungen frühestens bei 17.280.475 fertig sein. Für Byte 1 ergibt das mindestens 17.281.115. Die beiden freien Gelegenheiten nach dem ersten RX-Dienst bei 17.280.980 und 17.280.981 heben den Leitungsabstand nicht auf. Die ursprüngliche lokale Abschätzung ließ Byte 1 bereits bei 17.280.982 zu.

Bis zur Lesung bei 17.282.321 vergehen mit fortgeschriebener Untergrenze maximal 1.206 Takte, tatsächlich 1.064. Der frühere ACK-Abruf erreicht die 1.206 genau. Zwei getrennte Rechnungen prüfen die fortgeschriebene Untergrenze. 3.929 kleine zulässige Zeitfolgen werden durch direkte Aufzählung aller Ankünfte gegengeprüft, zusätzlich die beiden Grenzwerte 1.279 und 1.280. Der bisherige Prüfer behält sein Standardverhalten, das zusätzliche Verfahren protokolliert beide Grenzen.

Die 74 Takte gelten bis einschließlich der ersten früheren Auswahl auf demselben Präfix. Eine später eintreffende Sendung kann eine bisher genutzte Auswahl **ausfallen lassen**. Genau das passiert hier bei 283. Die 1.339 aus der ursprünglichen Abschätzung erscheinen in einem anderen Verlauf für ein anderes Byte tatsächlich. Die Diagnose für H2 bleibt daher rot.

## Lokaler Korrekturversuch

Zum Vergleich wurde das unveränderte Standard-HEX aus #2992 zunächst bytegleich erstellt. Die beiden ELF-Dateien stimmen nach Entfernen der Debugdaten überein. In einer getrennten lokalen Kopie kam direkt nach dem temporären TOP 61.000 im Timer1 ein zweites NOP zwischen SEI und CLI hinzu. Die separate E-Nachprüfung bleibt bestehen. Damit kann nach einem E-Dienst ein weiterer anhängiger Interrupt eintreten. Der Unterschied im Maschinenprogramm umfasst zwei Bytes und die dadurch verschobenen Adressen. Statischer SRAM bleibt bei 5.594 Bytes.

Der lokale Durchlauf ab Beginn der vorbereiteten Druckfolge erreicht bei allen 640 Verschiebungen des Pakets 155 das letzte der 22 Bytes. Das größte Alter beträgt 382 Takte bei Versatz 279. In der vollständigen unverschobenen Folge werden alle 5.632 Bytes gelesen, höchstens 821 Takte alt. Der letzte E-Schritt wird abgearbeitet und die Queue erst am Ende leer. Die beobachteten Zeiten bis OCR0B und Timer0-Overflow-Bestätigung sind höchstens 475 bzw. 990 Takte.

**Die Vorgeschichte ändert sich.** Die früheste Übertragung beginnt jetzt bei 17.344.001, also **vier Millisekunden später**. Die Strecke N17 bis N269 beansprucht 26.040.325 statt 25.712.481 Takte. Das sind in diesem Verlauf rund 1,28 % mehr Zeit. Es treten 18 statt 16 Z-Korrekturschritte auf. Der erfolgreiche Paketvergleich allein belegt deshalb keine allgemeine Korrektur.

**Gleicher Eingangszustand am kritischen Timer1-Aufruf.** Um die Zeitverschiebung auszuschließen, läuft die Referenz für jeden Versatz 283 bis 343 bis Takt 17.281.723. Der vorherige Z-Schritt ist vollständig, die Z-Uhr steht auf −555, OCR1A auf 1.169 und beide Empfangsplätze sind belegt. Nur für diesen einen Aufruf einschließlich seiner untergeordneten Interrupts wird im Interpreter das getrennt verknüpfte Maschinenprogramm eingesetzt. SRAM, Register, empfangene Bytes und Peripheriezeiten bleiben erhalten. Die Auswertung endet vor der Fortsetzung des Hauptprogramms.

Alle 61 Varianten bedienen E bei 17.281.888 bis 17.282.033. Nach dem zusätzlichen NOP endet das Lesen des ersten Bytes bei 17.282.067. Statt 1.339 Takten beträgt das höchste Alter **1.167 Takte**, also 113 Takte Abstand zur strikten Grenze. Kein Verlust, keine Wartezeit im Schieberegister, kein Überfahren des neu gesetzten TOP. Damit ist der lokale Effekt unabhängig vom späteren Drahtstart im vollständigen Versuch nachgewiesen. Die 61 Fälle umfassen das ganze Verlustband, alle weiteren Verletzungen der Zwei-Byte-Frist und einen rechtzeitigen Nachbarfall.

Bei der Wiederholung aller 61 Vergleiche stimmen die Lesezeitpunkte und Impulse mit dem ersten Versuch überein. Der zweite Build mit dem Projektwerkzeug `build_p0_candidate` liefert dasselbe HEX. Die Prüfung des Recovery-Einstiegs bestätigt 256 Füllbytes. Vom Lesen des Zählers bis zum Schreiben des Vergleichswerts gelten Obergrenzen von 230 Takten für Timer3 und 80 für Timer5 bei 1.024 Takten Schutzabstand. In der Timer3-Grenze sind 135 Takte für `leaseLive` berücksichtigt.

Die lokal angepasste Prüfung der Timer1-Eintrittsfolge besteht alle 14 Tests. Auf dem normalen Timer1-Pfad ohne mechanische Sperre und ohne weiteren höher priorisierten Interrupt bleiben es höchstens 392 eigene Takte bis zur ersten E-Auswahl. Dafür muss der E-Vergleich bereits anhängig und freigegeben sein. Die erneute Auswahl nach einem anderen Dienst benötigt ab dem ersten CLI höchstens 11 eigene Takte. Der Timer1-Rahmen belegt einschließlich Rücksprungadresse 103 Bytes. Die bedingte Obergrenze für den eigenen Timer1-Code mit maximal einem gruppierten Schritt steigt von 12.923 auf 12.924 Takte. **Untergeordnete Interrupts sind darin nicht enthalten.**

Die lokale HEX-Prüfsumme ist `16caa850afba6c17298eb3c77d9856b0dd7f21fce35cc1afecc1aaee5b778723`. Das ist ein Versuch zur Ursachenprüfung. Er wurde weder in das Standardprogramm übernommen noch zur Nutzung am Drucker bereitgestellt. Durch die neue Öffnung kann in jedem normalen Timer1-Aufruf ein weiterer vollständiger Interrupt stattfinden. Bei einer Übernahme müssen die lokal geprüften Änderungen an `irq-mask-cfg.py` und `test-timer1-exclusion.py` mitgeführt werden. Die Kosten in `intergate.py` und die Bindungen in `joint-chain-window.py` und `slow-e-overflow.py` sind weiterhin neu zu prüfen. Aus den Adressverschiebungen folgt keine Übertragung der bisherigen Zeitnachweise.

## Anwendungsstart bis zum ersten Timer3-Überlauf

`joint_start.py` führt für Arduino #2992 ab PC 0 die gelinkte Anwendung mit den Registern der Bootloader-Übergabe aus. Nur der Vorlauf zum Speichern von X44 Auto verwendet die funktionale Bedienfeldsimulation. Zwei Eingaben prüfen dasselbe Image. Der gespeicherte Originalzustand weist die simulierte Heizanforderung wegen fehlenden PID-Abgleichs ab. Für die positive Gegenprobe erzeugt `joint_bank.cpp` ausschließlich im Arbeitsspeicher einen Datensatz mit angenommenem früherem Abgleich. Der Test lässt Firmware, Temperaturgrenzen und Ausgangsprüfungen unverändert.

| Takte ab PC 0 | Wiederanlauf ohne PID-Abgleich | Mit angenommenem PID-Abgleich |
| --- | ---: | ---: |
| Timer0 startet | 36.236 | 36.236 |
| Timer3 startet im Normalmodus | 10.330.846 | 10.331.524 |
| TCNT0 / gemeinsame Vorteilerphase bei Timer3-Start | 85 / 222 | 96 / 132 |
| Erstes nach Freigabe wirksames COMPB-Flag | 10.345.920 | 10.345.920 |
| Erster Eintritt in die Befehlsschleife | 10.942.595 | 10.945.172 |
| Erster Timer3-Überlauf | 27.107.840 | 27.108.608 |

Im zweiten Lauf erfolgt die erste Heizfreigabe bei 11.952.953 und die erste steigende X4-Flanke bei 12.443.258. X44 bezeichnet die Lüfterkonfiguration. Der Test unterscheidet den Lüfter PC5 vom Heizer PB4. Je Lauf werden 4.191 PWM-Dienste durchlaufen, davon 146 bzw. 147 vor der Befehlsschleife. Jeder liest genau ein vollständiges ADC-Paar und startet die nächste Wandlung. Die Kanäle 13, 15 und 12 liefern ab Dienst 32, 64 und 96 alle 96 Dienste je eine Veröffentlichung. Vor Dienst 4.096 liegen im zweiten Lauf Heizphase 254, 31 Messungen auf Kanal 15, gesetztes OCIE3A und eingeschaltetes X4 vor. Nach dem Überlauf vergehen 10.432 Takte bis zum Flag, 10.783 bis zum Löschen von TOV3 und 10.952 bis zur Veröffentlichung. Der erste Byteabschluss der simulierten Abschaltanforderung liegt gezielt 128 Takte nach dem Flag.

Für Timer3-Start L und gemeinsame Vorteilerphase p bei PC 0 gilt `q = F(1) − L + ((L+p) mod 256)`. Bei p gleich null ergeben sich 15.296 und 14.528. Bei unveränderten Starttakten und allen 256 Phasen ergeben sich rechnerisch 15.040 bis 15.296 bzw. 14.400 bis 14.656 in 64er-Schritten. Bleibt L gegenüber dem ersten Lauf zwischen −1.313 und +13.230 Takten und wird das alte COMPB-Flag 16 bis 781 Takte später gelöscht, gilt durchgehend q > 1.792. Damit entfällt unter diesen Voraussetzungen und ohne verlorene PWM-Umläufe der Sonderfall mit Heizphase 126 aus `timer3_pending.py`. Bei lückenloser ADC-Folge trifft Dienst `4096·m` nur für m gleich 97 oder 125 modulo 125 auf den 62/63-Kompensationstakt. Das ist eine Zählerrechnung, kein durchgehender Lauf bis zum 97. Überlauf.

Das Modell setzt die gemeinsame Vorteilerphase bei PC 0 auf null, nimmt das alte maskierte Timer1-Vergleichsflag beim Übergang in CTC mit und liest LDS im ersten Instruktionstakt. Es verwendet unmittelbare I²C-Antworten, vier zusätzliche Takte je EEPROM-Lesezugriff, feste ADC-Eingänge 977, nominell 640 Takte je UART-Byte und keinen externen Fehler. Die tatsächliche Startdauer, Thermik, Bewegung und Z-Korrekturen am Gerät bleiben offen. Die Zeitwerte erlauben keine Freigabe für den Drucker.

Bei den beiden durchgehenden Läufen liegen die ältesten Bytes bei 419 bzw. 677 Takten. Mit angenommenem PID-Abgleich verzweigt der Prüfer zusätzlich unmittelbar vor dem Überlaufdienst in 640 Zeitlagen des Abschaltbefehls. Alle 5.120 Registerlesungen bleiben innerhalb von 869 Takten. 315 Erstbyteabschlüsse liegen im Dienst vor dem Löschen von TOV3, insgesamt 540 im Dienst. In allen Varianten ist X4 spätestens 8.628 Takte nach Empfang des Zeilenendes aus.

### Bedienfeldbewegung mit laufender Z-Zeitmessung ab PC 0

`joint_jog.py` setzt auf dem kalibrierten Modellfall aus `joint_start.py` auf. Die einzige Änderung der Eingaben besteht in sieben Tastendrücken über die drei simulierten Kontakte PG5, PB7 und PJ4. Sie öffnen Position → Move und tippen „Bett abwärts“ an. `PanelMotion.cpp` lässt diesen direkten Tipp von 0,1 mm vor der Referenzfahrt zu. Die feste Z-Auflösung von 1.280 Schritten/mm ergibt 128 angeforderte Schritte. Kein Register, Z-Zähler, Bewegungsauftrag oder Zeitstempel wird zur Laufzeit vorbesetzt.

| Tastenfolge | PF3-Pulse bei B4096 | PF3-Pulse am Ende | Z-Alter bei B4096 in Takten | Takte vom Empfang des Zeilenendes bis X4 LOW |
| --- | ---: | ---: | ---: | ---: |
| Früh | 128 | 128 | 504.816 | 8.992 |
| Mittel | 20 | 22 | 41.337 | 309.776 |
| Spät | 0 | 0 | gesättigt | 127.578 |

Der erste Byteabschluss der simulierten Abschaltanforderung liegt jeweils 128 Takte nach dem Flag von B4096. Der Hostbefehl schließt das Bewegungsmenü. Die Firmware beendet erst den direkten Auftrag und verarbeitet dann die Anforderung. Im mittleren Fall liegen zwischen Zeilenende und X4 LOW 19,361 ms bei 16 MHz. Zwei zusätzliche Z-Pulse treten auf. In allen Fällen stimmen Motor- und Sollzähler nach der Übergabe überein. Das ist keine Aussage über einen Not-Aus oder dessen Reaktionszeit.

Beim frühen und mittleren Start misst der Prüfer nach der ersten PF3-Flanke jeweils 1.465 und 1.106 Timer1-Rückkehrzustände. Die aus `ZMotion::physicalClock_` und Timerphase gebildete Altersuntergrenze liegt jeweils genau 27 Takte unter dem beobachteten Flankenalter. Der direkte Pfad ab `0x33818` enthält bis zum Lesen von TCNT1L bei `0x3384e` eine zusätzliche MOV-Instruktion gegenüber der Z-Korrektur ab `0x1bf00` mit 26 Takten. Beide Zeitangaben verwenden den ersten LDS-Takt. Ein gültiges Bettprofil und die Referenz aller Achsen fehlen in diesem Versuch. Die Mesh-Korrektur wird deshalb nicht aktiviert.

`joint_jog_rx.py` zweigt unmittelbar vor B4096 aus dem mittleren Lauf ab. Für 640 ganzzahlige Versätze von −64 bis +575 Takten relativ zum Flag prüft es alle acht UDR-Lesungen. 315 Erstbyteabschlüsse liegen im Dienst vor dem Löschen von TOV3, insgesamt 558 im Dienst. Das höchste Bytealter beträgt 710 Takte für das erste Byte bei −64. Bis zur letzten Lesung behalten alle Varianten dieselben 20 Z-Pulse und dasselbe Alter bei B4096. Der weitere Verlauf mit insgesamt 22 Schritten gilt nur für den durchgehenden Lauf bei +128.

## Welche der früheren Gegenproben passen zur Startphase?

Für einen Timer3-Überlauf nach h vollen Zählerumläufen sei n = 4096h + d die Nummer des PWM-Aufrufs B. Bei rechtzeitig neu gesetztem OCR0B liegt dessen Flag relativ zum Überlauf bei `F = q + (d − 1) × 4096`. Bei OCR0B = 0 muss d durch vier teilbar sein. Damit gilt für F modulo 16.384 immer q − 4.096. Im bisherigen vorbereiteten Lauf mit beiden Zählern auf null ist q = 4.160, entsprechend 64 Takten nach dem Überlauf.

Die [19 Verlustfälle](Task0032-98-kaltstart.md#timer3-und-uart-bei-98-mms) entstanden mit einem zusätzlich gesetzten Timer3-Überlauf. `joint_phase.py` zählt diese alten Eingaben einschließlich der Gleichstände erneut. Für die X44-Eingaben liegt das B-Flag 209 Takte nach der ersten Bytezeit, der eingesetzte Überlauf 145 oder 401 Takte danach. Für die früheren X19-Eingaben sind es 166 und 102, 358 oder 614 Takte. Das ergibt **+64, −192 und −448** für den Abstand des Flags vom frischen Überlauf. Keine dieser Restklassen passt zu den beiden modellierten Starts, auch bei den jeweils 256 rechnerisch variierten Vorteilerphasen mit festgehaltenen Startbefehlen.

Die Aussage betrifft genau diese Einsätze. Die Verluste bleiben als Gegenproben bestehen. Ein älteres, noch gesetztes Flag, andere Startzeiten durch Geräteantworten, eine andere Heizphase oder eine lange Empfangslücke ohne Überlauf erfordern eine eigene Rechnung. Unter den [Bedingungen für ein anhängiges Flag](Task0032-solo.md) mit rechtzeitiger OCR0B-Aktualisierung, Dienstende spätestens bei F + 5.588 und ohne übersprungene ADC-Abfragen bleibt beim Zugriff mit OCR0B = 0 nur d = 0 mit altem Heizstand 254. Bei d = 32 läge die vorherige Veröffentlichung bereits nach dem Überlauf. Auch im dort behandelten Fall mit ausgelassenen Abfragen scheidet Stand 126 bei q > 1.792 aus.

## 14 vollständige Bewegungsfolgen mit Z-Korrekturen

Der zweite Versuch beginnt mit der [vorbereiteten Druckfolge](Task0032-solo.md) auf demselben ELF. Drei Queue-Einträge stehen bereit. Es folgen 256 binäre V2-Befehle zu je 22 Bytes, 250.000 Baud, 127 Bytes Kredit, Empfang der Bestätigungen beim Host im 1-ms-Raster. F5880 ist die Anforderung von 98 mm/s. Die Sensoren liefern 512, der simulierte Heizbedarf liegt bei 255. Die Firmware muss die Heizung selbst freigeben. Ein kalibriertes Testgitter in Platz 2 hat die X-Stützstellen x, x + 2 und x + 4 mm, Y bei 6 und 8 mm und eine Höhe von neun Z-Schritten. Die Firmware berechnet und fährt die Korrekturen selbst. Keine Z-Uhr, Flanke oder Heizphase wird im laufenden Versuch nachgestellt.

Für die Übertragung der Startphase auf diesen Versuch gilt am Anfang `256 × TCNT3 + Vorteilerrest = (q − 4160 + m × 4096) mod 2²⁴`. Der Timer0-Zähler beginnt bei null. m ist der Rest der früheren PWM-Dienste modulo 4.096. Die gemeinsame Periode von 256, 96, 125, 39 und 391 ist 487.968.000. Sie gestattet die gewählten Reste 0, 512 und 768. Für die beiden zusätzlichen Lagen 29 und 91 des Kompensationszählers werden die übrigen Reste festgehalten. Bei ihnen fällt der Watchdog-Pinwechsel mit dem Kompensationstakt und der ADC-Veröffentlichung bei B4096 zusammen. Bei einer fortlaufenden regulären Zählung ist das erstmals beim 97. und 125. Überlauf der Fall.

Diese Übertragung prüft Zählerphasen. Die vorherige Bearbeitung der Warteschlange, die ADC-Eingänge, die Systemzeit und das vorherige Watchdog-Signal stammen aus dem vorbereiteten Versuch. Insbesondere stellt die Phase des unkalibrierten Wiederanlaufs unter Heizlast eine Gegenprobe dar. Die reale Verweigerung der Heizfreigabe in diesem Fall bleibt erhalten. Der Startversuch und die Druckfolge sind getrennte Ausführungen.

Die Tabelle zeigt pro Verlauf das größte gemessene Bytealter und die beiden bedingten Obergrenzen in CPU-Takten. Die Spalte „lokal“ verwendet die letzte freie Empfangsgelegenheit und das jeweilige ACK. Die Spalte „mit Abstand“ führt zusätzlich die frühestmögliche Ankunft des vorherigen Bytes fort. Beide Rechnungen gelten für die bisherige Folge von Interruptentscheidungen. Die zusätzlichen Paketverschiebungen stehen separat.

| q | m | Kompensationsphase | x in mm | Timer1-Aufrufe | Z-Flanken ↑ | Gemessen | Lokal | Mit Abstand |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4.160 | 0 | 0 | 17 | 14.620 | 16 | 864 | 1.143 | 1.004 |
| 4.160 | 0 | 0 | 18 | 14.684 | 16 | 842 | 1.065 | 1.065 |
| 4.160 | 0 | 0 | 19 | 14.636 | 16 | 1.064 | 1.339 | 1.206 |
| 4.160 | 0 | 0 | 20 | 14.777 | 18 | 915 | 1.091 | 1.047 |
| 4.160 | 0 | 0 | 45 | 14.735 | 18 | 948 | 1.118 | 993 |
| 4.160 | 0 | 0 | 47 | 15.059 | 16 | 898 | 1.065 | 993 |
| 14.528 | 0 | 0 | 19 | 14.636 | 16 | 1.064 | 1.339 | 1.206 |
| 15.296 | 0 | 0 | 19 | 14.636 | 16 | 1.064 | 1.339 | 1.206 |
| 14.528 | 768 | 0 | 45 | 14.676 | 16 | 816 | 1.119 | 1.119 |
| 14.528 | 512 | 0 | 47 | 15.058 | 16 | 1.030 | 1.068 | 1.030 |
| 15.296 | 512 | 0 | 47 | 15.058 | 16 | 1.030 | 1.068 | 1.030 |
| 14.528 | 0 | 0 | 8 | 14.732 | 28 | 822 | 1.153 | 997 |
| 14.528 | 0 | 29 | 19 | 14.651 | 16 | 883 | 1.117 | 1.068 |
| 14.528 | 0 | 91 | 19 | 14.671 | 18 | 1.018 | 1.070 | 1.018 |

Alle 14 Ausgangsfolgen bringen die Queue erst am geplanten Ende auf null. Pro Lauf sind es 9.606 X-Flanken einschließlich Vorlauf, 896 E-Schritte netto und 5.632 gelesene Bytes. Endwerte für Vorhalt und offene E-Schritte sind null. Bei maximal drei gleichzeitig offenen Schritten bleibt der physische Zähler gegenüber der Grundmenge im Bereich −2 bis +17. Die maximalen 3.777 Takte Verzögerung gegenüber der programmierten X-Periode bei versorgter Queue und die bereits dokumentierte niedrige Istgeschwindigkeit bleiben bestehen.

Über alle 206.629 Timer1-Aufrufe wird jeweils der vorherige TOP plus eins abgerechnet. 123.682 beginnen gesättigt, 82.938 verwenden die gewöhnliche Addition und neun überschreiten die Sättigungsgrenze. Die 242 steigenden Z-Flanken setzen den Zeitstempel jeweils 26 Takte nach dem modellierten Anstieg. Es gibt 161.329 vollständige ADC-Paare und 5.040 Veröffentlichungen. Selbst nach Anrechnung von 14 × 128 Takten seit dem Wandlungsstartbefehl bleiben mindestens 1.634 Takte bis zur Prüfung. Bis zur OCR0B-Aktualisierung vergehen höchstens 777, bis zur Bestätigung des Timer0-Überlaufs höchstens 1.066 Takte. Die engste beobachtete Heizfreigabe hat noch 4.874 Timer3-Schritte übrig.

### Beide ADC-Blöcke um jeden Timer3-Überlauf

`joint_windows.py` beginnt beim Neustart der ersten von 64 Wandlungen und endet mit dem letzten Dienst. Es schneidet sämtliche überlappenden Interrupts an beiden Grenzen ab und belastet verschachtelte Zeit allein dem inneren Dienst. Die 29 Fenster enthalten zusammen 860 überlappende Byte-Lesungen, 147 E- und 18 Z-Flanken. In diesen Fenstern liegen höchstens 833 Takte zwischen Byteabschluss und Registerlesung. Das längste beobachtete Intervall mit gesperrten Interrupts von 661 Takten und die längste Lücke von 1.099 Takten zwischen möglichen RX-Auswahlen messen verschiedene Dinge.

Beispiel mit q = 14.528 und Kompensationsphase 91 am ersten Überlauf. Im Fenster von 262.293 Takten entfallen 106.275 auf das Hauptprogramm, 124.318 auf Timer1, 3.760 auf E, 19.945 auf PWM, 1.280 auf Timer0-Überlauf, 4.756 auf RX und 1.959 auf TX. Es gibt drei Z- und zehn E-Flanken. Die hohen ADC-Bytes kommen bei −120.456 und +10.681, das Löschen von TOV3 bei +10.829 und der Neustart der Wandlung bei +11.036. Byte 3292 ist bei +10.730 vollständig und bei +11.142 gelesen.

Bei gleichzeitigem Kompensationstakt, ADC-Veröffentlichung und anhängigem TOV3 wurden für beide zusätzlichen Phasen auch je 640 Drahtstartlagen von Paket 150 ab Takt 16.767.617 durchgerechnet. Alle 28.160 Lesungen bleiben innerhalb der Frist. Die Maxima von 779 und 774 Takten liegen jeweils beim Versatz 23 auf Byte 3292. Diese beiden gezielten Überlauffälle erklären den späteren Fehler bei Paket 155 nicht.

## Lokale Zeitgrenzen für Timer1 mit Z-Korrektur

### Exakter Anteil der Z-Uhr

Seien M = 16.777.215, P = alter OCR1A + 1 und a = gespeichertes Alter. Eine Flanke speichert minus TCNT1, also mindestens −65.535. Vergleiche erhöhen das Alter bis M. Ein gesetztes Skip-Bit bleibt für genau die nächste Abrechnung wirksam. Für jedes P aus 1…65.536 zerfällt der gesamte mögliche Eingabebereich des Blocks 0x29120 bis vor 0x29134 wie folgt.

| Eingang | Ausgabe | Takte | Gegenüber gesättigt |
|---|---|---:|---:|
| Skip gesetzt | a, Skip gelöscht | 10 | −15 |
| Sonst a = M | M | 25 | 0 |
| Sonst a ≤ M − P | a + P | 49 | +24 |
| Sonst M − P < a < M | M | 52 | +27 |

Nach dem Gleichheitstest mit M bei 0x291b6 addiert der AVR den alten TOP und eins mit Überträgen. Das Ergebnis liegt im vorzeichenbehafteten 32-Bit-Bereich. 0x291da verzweigt für Ergebnisse kleiner als 0x01000000. Exaktes Erreichen von M kostet daher 49 Takte. Striktes Überschreiten braucht vier LDI bei einem Takt weniger für den Sprung. Der Zusatz von 27 Takten ist exakt und bleibt ohne neue Flanke einmalig. Die Kosten folgen aus allen Verzweigungen des gebundenen Blocks. Die 142 AVR-Grenztests prüfen diese Herleitung zusätzlich. Die ausgegebene Partitionsgröße zählt Eingabepaare samt Skip-Bit, keine simulierten Druckvorgänge.

Bei P = 3001 sind genau 3000 alte Werte im teuren Bereich. Damit fallen die früheren Proben 0xEFFFFF und 0xFFFFFE in die zweite bzw. dritte Kostenklasse ohne Skip. Der verlinkte Timer1 erzeugt nach einer Z-Korrektur bei vorgegebener Eintrittsverzögerung 871 das Alter −1377. Nach 5591 weiteren Vergleichen liegt M − 1 vor. Beim nächsten Vergleich tritt der Höchstwert von +27 auf. Mit je einem neuen Zielschritt in beide Richtungen wird bei M − 3002 und M − 1 außerdem eine echte weitere Z-Flanke im AVR-Modell ausgeführt. Dabei ist der zusätzliche TCNT1-Versatz von 1100 Takten vorgegeben, die konkurrierenden Interrupts werden separat berechnet. Das belegt die Erreichbarkeit der Uhrenpfade im Registermodell. Die Gleichzeitigkeit mit einer bestimmten Paketphase bleibt eine eigene Bedingung.

### Gemeinsame bedingte Grenze

Betrachtet wird eine zusammenhängende RX-Folge ab leerem Empfangspuffer bei mindestens 640 Takten Byteabstand. G ≤ 367 bis zur Timer1-Auswahl ist hier eine Voraussetzung. Der normale Timer1 hat keine Restwartezeit, keinen aktiven Auftrag, Direktlauf, Bremsvorgang oder Pausenzustand. Der Z-Treiber ist bereit, die Heizfreigabe fehlerfrei. Kein neues OCF1A bis zum temporären TOP 61000. Bei altem TOP 3000 und höchstens 367 Takten altem Compare reichen die höchstens 165 Takte bis zum Schreiben aus. Der temporäre TOP bleibt bis nach der betrachteten Korrektur unerreicht. Kein zusätzlicher Hardwarestillstand.

Der Prüfer zählt ab der Auswahl mit zehn Takten Eintrittspauschale. An den ersten beiden Öffnungen laufen genau ein TIMER0_COMPB (B, inklusive Eintritt) und ein TIMER0_OVF (höchstens 87). Keine weiteren Konkurrenten außer dem angegebenen einzelnen TIMER0_COMPA (A). Bei aktiviertem E-Timer ist beim Zusatztest 0x292b0 noch kein A anhängig. Die acht Öffnungen nach SEI und dem ersten Folgebefehl kosten im Timer1 selbst einschließlich Eintritt und aller Altersfälle höchstens 170, 231, 232, 623, 624, 625, 626 und 627 Takte. Der aktivierte E-Timer kostet ab der zweiten Öffnung zwei weitere Takte. Die Lücke nach der dritten Öffnung enthält die volle Z-Korrektur einschließlich beider Richtungen und beträgt höchstens 391 Takte. Bei bereits ausgeglichener Korrektur sind es 87.

| E und Reihenfolge | Z | B maximal bei G = 367 | Späteste UDR-Lesezeitpunkte ab Byte 1 | Letztes RETI |
|---|---|---:|---|---:|
| E aus | beliebig | 560 | 1279, 1756, 1843 | 1896 |
| A direkt nach RX1, keine E-Schuld und Restzeit null, A ≤ 147 | beliebig | 558 | 1279, 1904, 1991, 2078 | 2131 |
| A direkt nach RX1, positive Restzeit, A ≤ 161 | beliebig | 558 | 1279, 1918, 2005, 2092 | 2145 |
| A direkt nach RX1, A ≤ 262 | beliebig | 458 | 1179, 1919, 2006, 2093 | 2146 |
| A direkt nach RX2, A ≤ 262 | beliebig | 558 | 1279, 1756, 2106, 2193 | 2246 |
| A direkt nach RX1, A ≤ 262 | ausgeglichen | 558 | 1279, 1715, 1802 | 1855 |

Die beiden verkürzten A-Pfade verlangen normale Freigabe und ein positives E-Intervall. Der erste schaltet OCIE0A ab. Beim zweiten ist ein weiterer A innerhalb der Folge separat auszuschließen. Die Berechnung addiert die bisherigen RX-Dienste mit je 86 Takten, bis UDR selbst 33 Takte ab Auswahl. Ein Lesen genau zur übernächsten Bytegrenze gilt als zu spät. Die Gegenrechnung ab Byte 2 innerhalb von B mit einem bereits belegten Platz liefert dieselbe Grenze. G und B gehen nur als Summe ein. Die Zeilen nennen Grenzwerte des hinreichenden Tests. Ein Überschreiten um einen Takt widerlegt die jeweilige Rechnung, belegt aber keinen realen Verlust. Für andere Ereignisreihenfolgen, längere B-Pfade, frische Folgen nach zwischenzeitlicher Entleerung und aktive Bewegung ist eine eigene Prüfung erforderlich.

## E-Ausgabe beim Warten auf Z

Bei beweglicher Z-Korrektur ruft `Commands::waitForMotion(AllOutputs)` **keinen** E-Abbau auf. Die Firmware nimmt die Erlaubnis zur letzten Richtungsumkehr zurück. Ein gleichgerichteter Rest kann dennoch einen Schritt auslösen. Erst nach Ausgleich oder Begrenzung der Korrektur gilt bei leerer Queue ohne Pause und Direktfahrt die Freigabe. Diese Unterscheidung ändert sowohl die E-Zeit als auch die UART-Rechnung.

### Ab der Freigabe bis zur Ausgabe

`solo_drain.py` führt im verknüpften AVR-Programm alle fünf Aufrufstellen von `drain()` aus. Sei q = pending − lead. Die Freigabe setzt lead auf null und pending auf q. Bei q = 0 meldet der Aufruf sofort Erfolg. Bei q = −1 und bisher positiver Richtung kann der erste Startversuch innerhalb der Vorhaltfreigabe abgewiesen werden. Noch unter derselben Sperre setzt `drain()` die Erlaubnis und wiederholt den Start. Ein bereits aktiver Vergleich bleibt unverändert.

| Aufrufstelle bei q ≠ 0 | CALL | Längster geprüfter Weg vom IN bis einschließlich SREG-Wiederherstellung in Takten |
|---|---|---:|
| Ende einer Pausenextrusion | 0x11398 | 263 |
| Manuelles Extrudieren in Pause | 0x1ae2e | 254 |
| Warten auf alle Ausgaben | 0x24b74 | 398 |
| Ende der Stoppbremsung | 0x2e168 | 320 |
| Rückzug am Auftragsende | 0x32334 | 259 |

11.700 Fälle variieren unter anderem Vorzeichen, Vorhalt, alte Richtung, Erlaubnis, Vergleichsmaske und Restzeit. Hinzu kommen Nulldurchgänge, Direktfahrt als Ausschluss, beide Z-Richtungen und die Kontrolle, dass ein aktivierter fälliger Timer3-Vergleich selbst vor dem letzten Schritt die Ausgabe unterbindet. Das sind lokale Eintrittszustände. Insbesondere begründet die Tabelle keine obere Grenze für den gesamten Stoppvorgang oder das Erreichen der Aufrufstelle.

Für die Zeit ab Eintritt in die geprüfte Sperre gelten die [Bedingungen für den E-Dienst](Task0032-e-tracking.md), durchgehende Freigabe, gültige unveränderte Kalibrierung, kein längerer Altbestand, keine weitere Buchung oder Unterbrechung des Abbaus. Die Solo-Rechnung ergibt S = 3.963 bis zur Auswahl ab bedienbarem Flag. Ab Auswahl brauchen die normalen Pfade bis zum Lesen von TCNT0 höchstens 115 Takte für ein weiteres Reststück, 141 bei Richtungswechsel und 189 beim Schritt. STEP steigt bei 117 und fällt bei 148. Die letzte Rückkehr liegt spätestens bei 236. Der letzte Schritt behält die volle physische Sperrzeit.

Für ein Intervall I in Timer0-Ticks sei K = ⌈I/254⌉ und C(I) = K(S + 115) + 64(I + 2K). Ein Vergleichsstück von n Ticks setzt sein Ziel auf n + 1 und liefert das Flag spätestens nach n + 2 Ticks. Ein beibehaltenes altes Ziel mit Abstand null oder eins braucht höchstens 128 Takte zusätzlich. Zur einmaligen Ausrichtung genügen D = S + 141 + 42 × 64. Bis zur Rückkehr des letzten Schritts bei d = |q| ≥ 1 genügen damit

`398 + 128 + C(max(40,I)) + D + S + 236 + (d−1) × (C(I) + 189 − 115)`.

Pro weiterem Schritt beginnt das erste Stück beim Ablesen im Schrittdienst. Daher ersetzt 189 einmal 115. Bei I = 36 ergibt das 18.283 Takte für einen Schritt, 156.547 für 22. Ein bereits gehaltener Umkehrschritt ohne Vorhalt und Restzeit braucht bei maskiertem Vergleich nur den Schutzabstand von höchstens drei Ticks. Bei ausgeglichenem Z ergeben sich 11.308 Takte bis STEP und 11.427 bis RETI, bei begrenztem Z 11.367 und 11.486. Die nächste Prüfung im Hauptprogramm liegt außerhalb dieser Grenze.

### Zusammenhängender Empfang während derselben Warteprüfung

Start mit leerem Empfänger und erster Fertigmeldung in der begonnenen Interruptsperre, Abstand mindestens 640 Takte. Für die komplette Folge gelten höchstens die aufgeführten Konkurrenten A = COMPA, B = COMPB und O = Overflow mit 87 Takten. Kein TX, Timer3, Fehler oder neuer Besitzer. Es gelten die [PWM-Bedingungen](Task0032-98-uart.md#welche-pwm-arbeit-anfällt) ohne Kompensation im B-Dienst. B = 564 umfasst ADC und Temperaturtick, 570 beide Ticks, 588 zusätzlich die stabilen Tasten, 324 den Grundfall. Die Zeile ohne Tasten setzt eine passende PWM-Phase voraus.

Höchstens ein frischer Timer1 im Leerlauf ohne alte Restwartezeit oder Bremsung, Z-Alter beliebig. Für die Zeilen mit bereitem Z-Treiber gelten zusätzlich die Eintrittsbedingungen von `solo_age.py` mit freier Wahl beider E-Flags. Der Prüfer lässt die mögliche Zusatzöffnung bei 0x292b8 ungenutzt. Er rechnet mit 170 / 235 / 236 / 627 / 628 / 629 / 630 Takten bis zu den ersten sieben regulären Öffnungen. Ohne Bereitschaftsvoraussetzung sind es 172 / 235 / 237 / 857 / 859 / 860 / 861. Die ersten sieben Befehle nach SREG kosten zusammen höchstens 1 / 3 / 5 / 6 / 8 / 13 / 15 Takte. Jede Aufteilung der vorherigen Rückkehrstellen zwischen Hauptprogramm und Timer1 wird berücksichtigt.

| Zustand bei I = 36 | Sperre | A | B | O | Späteste UDR-Lesungen | Letztes RX-RETI |
|---|---:|---:|---:|---|---|---:|
| Z beweglich, E-Schritt | 145 | 233 | 564 | nein | 1213, 1919, 2007, 2095 | 2148 |
| Z beweglich, Umkehr zurückgestellt | 145 | 170 | 588 | nein | 1174, 1880, 1968, 2056 | 2109 |
| Z beweglich, E aus | 145 | 0 | 588 | ja | 1091, 1797, 1885, 1973 | 2026 |
| Z beweglich und bereit, E-Schritt | 145 | 233 | 588 | nein | 1237, 1713, 1801 | 1854 |
| Ebenso, A erst nach Auswahl von RX1 | 145 | 233 | 588 | ja | 1091, 1802, 1890, 1977 | 2030 |
| Z ausgeglichen, gehaltene Umkehr | 244 | 188 | 570 | nein | 1273, 1519, 1607 | 1660 |
| Z ausgeglichen, Vergleich schon aktiv | 153 | 188 | 324 | ja | 1183, 1271, 1359 | 1412 |
| Z begrenzt, zweiter Startversuch, ohne Timer1 | 375 | 188 | 588 | ja | 1277, 1365, 1456 | 1509 |

Advance aktiv, Restzeitfeld null. Bei einem E-Schritt oder zurückgestellter Umkehr ist ein Schritt ohne Vorhalt offen, der Vergleich aktiv. Bei Freigabe zur Umkehr ist q = −1 und DIR positiv. Nur der doppelte Start beginnt mit lead = 1 und pending = 0. Das nächste Flag folgt nach einem Schritt frühestens bei 186 + 37 × 64 + 1 und nach DIR noch später. Ein zurückgestellter Schritt schaltet den Vergleich ab. Die Folge endet bei einer Rückkehr **vor** der nächsten Meldung. Im ersten Fall bindet RX2 mit 145 + 1 + 233 + 564 + 857 + 86 + 33 = 1919. Bereits B = 565 verfehlt diese Rechnung. Das beweist keinen Verlust. Die Erreichbarkeit aus dem Hochlauf, fortlaufende Ankünfte nach zwischenzeitlicher Entleerung, aktive Fahrten und allgemeine Bedienzeiten bleiben offen.

## Stand und Reproduktion

- **H1** bleibt offen. Der lokale Abbau der E-Schuld ist geprüft. Die durchgehende Zeit bis zur Freigabe und die allgemeinen Ankunfts- und Bediengrenzen fehlen.
- **H2** ist am vorliegenden Programm durch den Paketverlust widerlegt. Nötig sind eine gezielte Korrektur und die erneute Prüfung aller konkurrierenden Zeitgrenzen, der ursprünglichen und verschobenen Eingänge sowie der Fehlerreaktion am geänderten Image. Am Original ist der terminale Stopp für das Verlustfenster bis zur Rückkehr geprüft. Ein späterer Neustart ist separat zu prüfen. Zusätzlich fehlt die durchgehende Folge ab Anwendungsstart mit Referenzfahrt, gültigem Bettprofil und druckender Mesh-Korrektur.
- **H3 und H4** bleiben offen. Nach jeder Firmwareänderung sind die Nachweise erneut an das tatsächlich verknüpfte Image zu binden. Die [bestehenden Abschlusskriterien](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) gelten weiter.

[Prüfer und Reproduktion](https://github.com/Nibbels/Repetier-Firmware/blob/2408ecbe6b074a68c2ca298e519645047330ef60/research/task0032-ports/README.md#joint-rf2000-solo-clocks) · [Herkunft von #2992](Task0032-98-start.md#reproduzierbare-eingaben) · [Vorheriger Solo-Stand](Task0032-solo.md)

Die Ausgangsfolgen wurden mit aufgezeichneten Befehls-, Interrupt- und Flankendaten nachgerechnet. Der kritische vollständige Ausgangslauf mit q = 14.528 wurde zusätzlich neu ausgeführt. Fenster, Z-Zeit, gemeinsame Rechnung, ADC- und ACK-Auswertung stimmen mit der Nachrechnung überein. Die verschobenen Paketverläufe führen die AVR-Befehle nach dem gemeinsamen Anfang jeweils neu aus.

- Firmware `357988099d0d52480b8ea785bb44b8549069eb46`, Beobachter `0e71ea8a15103c89ce9c47b9260db9541e0947a2`
- Arduino #2992 SHA-256 `12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1`
- RF2000-X44 ELF SHA-256 `5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8`
- RF2000-X44 HEX SHA-256 `da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1`
- Binärfolge F5880 SHA-256 `0262606d11c0fd8ca2093642265d6eacfccb26ecd7d1d676843e103e8150f613`
