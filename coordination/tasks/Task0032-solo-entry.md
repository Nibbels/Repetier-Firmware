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

## Verbleibende Bedingungen

Die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) gelten weiter. Dazu gehören die durchgehende E-Bedienung, der zulässige Ankunftsbereich bei wechselndem Nachschub, der Übergang vom Start zur referenzierten Bewegung mit gültigem Mesh, Wiederanlauf sowie die endgültige Bindung der P0-, Ressourcen- und Vergleichsprüfungen. Diese Versuche waren rein softwarebasiert. Weder der reale Drucker noch der Repetier-Server waren angeschlossen.
