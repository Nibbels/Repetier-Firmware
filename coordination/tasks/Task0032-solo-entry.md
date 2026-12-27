# RF2000 Solo · Gemeinsame Zeitprüfung am 27. Dezember 2026

**Entwicklungsstand, kein Flash.** [d2be5cec](https://github.com/Nibbels/Repetier-Firmware/commit/d2be5cec649a1002d8c705218560e2c287bae441) ist per Fast-Forward in `ai-firmware-review` integriert. Der Standardbuild für ein Vulcano-Hotend bleibt `RF2000-X44`. Die Tests setzen X44 Auto über die gespeicherte Einstellung. Nach Rücksetzen ist X44 aus. Die [ältere Messreihe](Task0032-solo-validation.md) beschreibt eine Vorstufe. #2989 und #2992 bleiben für den Druckerversuch zurückgestellt.

## Zwei Paketverluste mit Z-Korrekturen

Der Timer1-Eintritt gibt an der ersten Stelle zwei weitere Befehlsgrenzen für anstehende Interrupts frei. Die separate Prüfung des E-Dienstes bleibt erhalten. Der reguläre Linker bestimmt die Anordnung. [Prüfer und Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/d1520ab2c568d27cae370d440041a549307e852d/research/task0032-ports/three-opening.md) dokumentieren auch die Gegenproben. Die Zahlen beziehen sich ausschließlich auf das ausgeführte AVR-Modell des einzelnen RF2000.

| Paket im Druckstrom | Vorstufe mit Verlust | Neuer Lauf | Ältestes Byte | Reserve zu 1.280 Takten |
|---|---|---|---|---|
| N106 | zwei Öffnungen, 50 von 640 | 640 × 22 vollständig | 862 | 418 |
| N169 | #2992, 36 von 640 | 640 × 22 vollständig | 1.033 | 247 |

Die Positionsangaben N106 und N169 bezeichnen Befehle im Teststrom. Die Korrektur setzt jeweils vor dem kritischen Paket an. Die Versätze liegen in einem gezielt gewählten Fenster und sind keine Schätzung einer Ausfallhäufigkeit. Ein Start unter abweichenden Bedingungen kann andere Zeitfenster erzeugen.

Auf den 4.404 verglichenen Timer1-Pfadklassen steigt die Obergrenze für die eigene Arbeit um jeweils zwei Takte. Die Grenzen der gesperrten Abschnitte bleiben gleich. Für den lokalen Link sind 247.952 Bytes Flash und 5.594 Bytes globale Daten erfasst. Unter den beiden Stackannahmen verbleiben 770 bzw. 720 Bytes SRAM. Die rechnerische Timer3-Grenze vom Ablauf der Heizfreigabe bis zum Abschalten beider Ausgänge beträgt mit EEPROM-Zuschlag 22.357 Takte. Die vollständige P0-Prüfung bleibt ein eigenes Kriterium.

## Kaltstart und Stopp

- Der simulierte Start mit X44 Auto verwirft ohne PID-Kalibrierung die Heizanforderung. Die gemessene relative Phase q ist 15.040 Takte. Mit synthetischer Kalibrierung beträgt sie 14.528 Takte.
- In den 640 Lagen von `M104 S0` lagen alle 5.120 Empfangszeiten bei höchstens 854 Takten. Die längste gemessene Zeit ab vollständigem Zeilenende bis zum inaktiven X4-Ausgang stieg von [8.628 Takten bei #2992](Task0032-joint-solo.md) auf **12.848 Takte** (803 µs, plus 263,75 µs). Das separat gemessene Timer3-Limit beginnt an einem anderen Ereignis.
- Bei N169 wurde in einem Kontrollpaar nur die Überlaufmeldung am vierten Byte gesetzt. Alle Bytes blieben erhalten. Vom Lesen der Meldung bis X4 aus vergingen 70.702 Takte. Vor Eintritt in den Stoppfad folgten noch 23 X-, zwei Z- und zwei E-Schritte. Danach keine weitere Flanke bis zur beobachteten Rückkehr. Die Warteschlange wurde geleert. Wiederanlauf und eine allgemeine Grenze für beliebige Fehlerzeitpunkte bleiben offen.

## Gemeinsame Druckprüfung

Die [16 simulierten Folgen und die getrennten Nachschubprofile](https://github.com/Nibbels/Repetier-Firmware/blob/2c84beab08ea1d6042df2439225e0265e475c49f/research/task0032-ports/three-opening.md) wurden am lokal automatisch verknüpften Programm vom 26. Dezember gerechnet. Mit „26. Dezember“ ist das im Programm festgehaltene Kompilierdatum gemeint. Verglichen mit dem Arduino-Build vom 27. Dezember unterscheidet sich im geladenen Speicher nur das letzte Tageszeichen der M115-Ausgabe bei `0x1191`. Der Bootlauf mit dem Arduino-Programm liefert dieselben Zeitwerte. Alle 28.160 Lesezeitpunkte der beiden kritischen Paketfenster stimmen beim erneuten Ausführen exakt überein.

Die 16 Folgen erfassen 235.185 Timer1-Aufrufe, 282 physische Z-Korrekturen im Modell, 90.112 gelesene Bytes und 184.376 ausgewertete ADC-Werte. Die Bewegung läuft jeweils mit 9.606 X-Schritten und netto 896 E-Schritten bis zum vorgesehenen Ende. Kein vorzeitiges Leerlaufen. Die größte beobachtete Verzögerung vom Timer0-Überlauf bis zur Bestätigung beträgt 945 Takte, die größte durchgehende Interruptsperre 661 Takte. **F5880 ist die Anforderung.** Im kurzen Linienabschnitt N17–269 wurden durchschnittlich 30,539 bis 33,056 mm/s auf X erreicht. Die Nachschubregel blieb unverändert.

### Nachschub und Weiterfahrt

Die vier Kontrollläufe ab derselben warmen Ausgangslage am 19-mm-Knoten bestätigen je 256 Befehle und die vollständige Schrittbilanz. Ohne zusätzliche Pausen lag die X-Geschwindigkeit bei 31,368 mm/s mit fester Antwortverzögerung und 32,018 mm/s bei gebündelter Abholung. Die beiden Pausenläufe beginnen mit 30 bereits gebuchten Bewegungsaufträgen.

- Bei 200 ms Sendepause vor N238 bleiben mindestens vier Einträge. Die Bewegung läuft durch.
- Bei 275 ms folgt genau ein innerer Halt nach N237. Die Queue ist 37,84 ms leer. Nach vier Warteeinträgen setzt die Bewegung mit N238 fort. Die Lücke zwischen den X-Flanken beträgt 65,95 ms. Bei der anschließenden Sendefolge sind weitere Verzögerungen enthalten.

Beide Pausen begrenzen einen konkreten Vergleich. Die zulässige Zeit hängt unter anderem von der Geometrie, dem Geschwindigkeitsverlauf und dem Füllstand ab.

### Extruder

Für die im [Dienstnachweis](https://github.com/Nibbels/Repetier-Firmware/blob/2c84beab08ea1d6042df2439225e0265e475c49f/research/task0032-ports/three-opening.md#e-dienst-bei-kurzen-vorwärtslinien) beschriebene Familie von Vorwärtslinien mit I = 36 ergibt sich bei dauerhaft mindestens zwei gleichgerichteten offenen Schritten eine Grenze von 19.585 Takten bis zum ersten und 6.666 Takten je weiterem Schritt. In den 16 Folgen waren höchstens drei Schritte offen. Ein absichtlich gehaltener Umkehrschritt kann bis zur nächsten ausreichenden Buchung oder expliziten Entleerung stehen bleiben. Die berechnete Zeit ab Entleerungsbeginn setzt voraus, dass dieser Punkt erreicht wurde.

## Integration

[Arduino #2993](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52095504904) scheiterte an vier Quelltests. [Native #1429](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52095504986) brach deshalb den Vergleich ab. [Simulation #1949](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52095504980) bestand. Die [Testkorrektur 92c853c8](https://github.com/Nibbels/Repetier-Firmware/commit/92c853c816a87ebafe1fb12def40e025cdf3eb31) unterscheidet die zwei gleich langen Öffnungen über ihre Lage, prüft den unveränderten E-Nachtest und bindet die geprüften Quellausschnitte neu. Alle vier Tests bestanden lokal. Sechs Veränderungen der Öffnungslängen wurden verworfen. Keine weiteren Änderungen am Firmwarecode.

## Reguläre CI am 27. Dezember

Für den [Push 92c853c8](https://github.com/Nibbels/Repetier-Firmware/commit/92c853c816a87ebafe1fb12def40e025cdf3eb31) auf `ai-firmware-review` bestanden die drei regulären Workflows. Es gab keinen separaten Test-Merge. Die nachfolgenden reinen Dokumentationsänderungen liegen außerhalb der Buildpfade. Die Standardmatrix blieb unverändert. Die ergänzenden Ergebnisse hier gelten nur für das Solo-Profil.

| Lauf | Auftrag | Ergebnis |
|---|---|---|
| [Arduino #2994](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52096765307/job/161088117234) | 161088117234 | Host-, Wiederherstellungs- und AVR-Tests bestanden |
| [Native #1430](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52096765271/job/161088117063) | 161088117063 | Standardvergleich mit dem Arduino-Lauf bestanden |
| [Simulation #1950](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52096765243) | 161088117437 und 161088117995 | Archivierte Kosten und aktuelle Vergleichsuhr bestanden. Die optionalen Aufträge liefen nicht. |

### Getrennte Nachweise für den Solo-Link

Die folgenden Vorabprüfungen binden das Arduino-Programm vom 27. Dezember über die ELF-Prüfsumme `044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0`. Die Zeitrechnung wurde zunächst am gleich verknüpften lokalen Programm mit M115 vom Vortag ausgeführt.

- [Start und EEPROM](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/three-opening.md#motorfreigaben-und-abgebrochene-speicherung). Im Modell werden X, Y und Z vor dem ersten internen EEPROM-Zugriff mit korrektem Ausgangspegel initialisiert. 331 Schreibvorgänge am leeren Speicher, kein weiterer beim Neustart. Alle 19 unterbrochenen Bytefolgen hielten die Ausgänge gesperrt. X44 Auto war erst nach vollständiger Speicherung aktiv. Die Bedienung nach Reparatur wurde an einem Punkt wiederholt.
- [C27/C28 und Rampen](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/math27.md). Alle 65.536 Quotientenfälle im AVR-Interpreter, 2.147.483.648 Wurzelfälle in der Hostübersetzung, 3.842 Randwertvergleiche und 8.188 direkte Wurzelproben bestanden. Die sieben Rampenpaare kosten pro Richtung über 8.884 Schritte 572.167 Periodentakte und 1.517.929 Wurzeltakte. Die gemeinsame Spitze der beiden Helfer beträgt 956 Takte aufwärts und 944 abwärts. Zeit für Aufrufer, Timerübergaben und Unterbrechungen ist separat zu berücksichtigen.
- [Timer0 mit Z-Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/three-opening.md#zeitgrenzen-mit-den-drei-frühen-öffnungen). Die berechnete Grenze vom Überlauf bis zur Bestätigung sinkt bei festem I zwischen 18 und 254 von 14.991 auf 13.809 Takte und ab 255 von 13.872 auf 11.103 Takte. Für die PWM-Neuprogrammierung sind es höchstens 3.817 bzw. 3.543 Takte. Diese Ergebnisse setzen die dort angegebenen Bewegungs- und Wartepfade sowie korrekt bediente Vorgänger voraus.
- [UART mit ADC und Tastenscan](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/three-opening.md#empfang-mit-adc-tasten-und-z-korrektur). Bei frischem Timer1 und spätem COMPA gilt für die erste Lesung ab Beginn der beschriebenen Heizfreigabesperre bei Byteabschluss eine Grenze von 1.277 Takten. Im zweiten eingeschränkten Vordergrundfall sind es 1.279. Die Preisgrenze ist damit auf einen Takt genau relevant. Die Auswertung aller erlaubten Reihenfolgen bestätigt beide Grenzen. Sie setzen unter anderem die ausgewiesenen Vorbelastungen und das Ausbleiben weiterer Konkurrenten voraus. Die 247 Takte aus den gezielten Pakettests beschreiben andere Fälle.

## Verbleibende Bedingungen

Die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) gelten weiter. Dazu gehören die durchgehende E-Bedienung, der zulässige Ankunftsbereich bei wechselndem Nachschub, der Übergang vom Start zur referenzierten Bewegung mit gültigem Mesh, Wiederanlauf sowie die endgültige Bindung der P0-, Ressourcen- und Vergleichsprüfungen. Diese Versuche waren rein softwarebasiert. Weder der reale Drucker noch der Repetier-Server waren angeschlossen.
