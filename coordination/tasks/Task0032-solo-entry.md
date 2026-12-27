# RF2000 Solo · Gemeinsame Zeitprüfung am 27. Dezember 2026

**Entwicklungsstand, kein Flash.** [d2be5cec](https://github.com/Nibbels/Repetier-Firmware/commit/d2be5cec649a1002d8c705218560e2c287bae441) ist per Fast-Forward in `ai-firmware-review` integriert. Der Standardbuild für ein Vulcano-Hotend bleibt `RF2000-X44`. Die Tests setzen X44 Auto über die gespeicherte Einstellung. Nach Rücksetzen ist X44 aus. Die [ältere Messreihe](Task0032-solo-validation.md) beschreibt eine Vorstufe. #2989 und #2992 bleiben für den Druckerversuch zurückgestellt.

## M400 am letzten Mesh-Schritt

**#2994 zurückgestellt.** Nach einer kalten Referenzfahrt und der Fahrt auf X = 35 mm bei Z = 0,20 mm trat M114 mit 249 Z-Motorschritten ein. Der achte Korrekturschritt auf 248 folgte erst 176.910 Takte später. Das nominelle Z blieb bei 256 Schritten. Der periodische Mesh-Abgleich hatte vor dem Ende der Bewegung zuletzt sieben Korrekturschritte veröffentlicht.

M400 wartet nun auf alle Ausgänge, berechnet bei aktiver Kompensation das Ziel für den erreichten Endpunkt und wartet bei ausführbarer Restkorrektur erneut. Die gemeinsame Wartefunktion bleibt unverändert. Der [Regressionstest](../../tests/m400-compensation.py) prüft unter anderem die Wiederholung, Grenzen, Pause und Stopp. Er reproduziert die Abweichung auf #2994 und besteht mit der Änderung. Der [Nachlauf auf #2995 und #2996](Task0032-m400.md) bestätigt die korrigierte Position, die CI und die P0-Softwareprüfung. Die gemeinsame Zeitrechnung bleibt offen. Alle älteren Ergebnisse unten bleiben an ihre jeweiligen Programme gebunden.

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
- Bei N169 wurde in einem Kontrollpaar nur die Überlaufmeldung am vierten Byte gesetzt. Alle Bytes blieben erhalten. Vom Lesen der Meldung bis X4 aus vergingen 70.702 Takte. Vor Eintritt in den Stoppfad folgten noch 23 X-, zwei Z- und zwei E-Schritte. Danach keine weitere Flanke bis zur beobachteten Rückkehr. Die Bewegungsqueue wurde geleert. [Der anschließende Start im Modell](#start-mit-ram-aus-dem-abgebrochenen-drucklauf) übernimmt den Speicherzustand an dieser Rückkehr. Eine allgemeine Grenze für beliebige Fehlerzeitpunkte bleibt offen.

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

Die folgenden Prüfungen binden das Arduino-Programm vom 27. Dezember über die ELF-Prüfsumme `044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0`. Die Zeitrechnung auf dem vollständigen #2994-Archiv bestätigt die Vorabprüfung am gleich verknüpften lokalen Programm mit M115 vom Vortag. Die Quotienten-, Wurzel- und Rampenprüfung wurde auf #2994 vollständig wiederholt.

- [Start und EEPROM](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/three-opening.md#motorfreigaben-und-abgebrochene-speicherung). Im Modell werden X, Y und Z vor dem ersten internen EEPROM-Zugriff mit korrektem Ausgangspegel initialisiert. 331 Schreibvorgänge am leeren Speicher, kein weiterer beim Neustart. Alle 19 unterbrochenen Bytefolgen hielten die Ausgänge gesperrt. X44 Auto war erst nach vollständiger Speicherung aktiv. Die Bedienung nach Reparatur wurde an einem Punkt wiederholt.
- [C27/C28 und Rampen](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/math27.md). Alle 65.536 Quotientenfälle im AVR-Interpreter, 2.147.483.648 Wurzelfälle in der Hostübersetzung, 3.842 Randwertvergleiche und 8.188 direkte Wurzelproben bestanden. Die sieben Rampenpaare kosten pro Richtung über 8.884 Schritte 572.167 Periodentakte und 1.517.929 Wurzeltakte. Die gemeinsame Spitze der beiden Helfer beträgt 956 Takte aufwärts und 944 abwärts. Zeit für Aufrufer, Timerübergaben und Unterbrechungen ist separat zu berücksichtigen.
- [Timer0 mit Z-Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/three-opening.md#zeitgrenzen-mit-den-drei-frühen-öffnungen). Die berechnete Grenze vom Überlauf bis zur Bestätigung sinkt bei festem I zwischen 18 und 254 von 14.991 auf 13.809 Takte und ab 255 von 13.872 auf 11.103 Takte. Für die PWM-Neuprogrammierung sind es höchstens 3.817 bzw. 3.543 Takte. Diese Ergebnisse setzen die dort angegebenen Bewegungs- und Wartepfade sowie korrekt bediente Vorgänger voraus.
- [UART mit ADC und Tastenscan](https://github.com/Nibbels/Repetier-Firmware/blob/57ab9c5fb69ca73763770068c1a5ae91853e9f2d/research/task0032-ports/three-opening.md#empfang-mit-adc-tasten-und-z-korrektur). Fällt der erste Byteabschluss ans Ende des sperrenden CLI der Heizfreigabe, liegt die erste Lesung bei frischem Timer1 und spätem COMPA spätestens 1.277 Takte danach. Die ursprüngliche Abschätzung für den zweiten eingeschränkten Vordergrundfall betrug 1.279. Die [Nachrechnung](#eintritt-in-den-empfang-und-in-die-entleerung) grenzt diesen Wert auf 1.212 ein. Die Auswertung aller erlaubten Reihenfolgen bestätigt beide Grenzen. Sie setzen unter anderem die ausgewiesenen Vorbelastungen und das Ausbleiben weiterer Konkurrenten voraus. Die 247 Takte aus den gezielten Pakettests beschreiben andere Fälle.

## Archivierte Nachweise für #2994 und #1430

[Prüfer und Aufrufe](https://github.com/Nibbels/Repetier-Firmware/blob/c9fa373c93b8106249ceb9f9e6847159841751f1/research/task0032-ports/three-opening.md#nachrechnung-auf-den-beiden-vollständigen-archiven) für den Standardbuild. Die vollständigen Archive werden für die noch ausstehende unabhängige P0-Prüfung und für den exakten Vergleich der beiden Buildwege benötigt. Die folgenden Originaldateien wurden in der Nextcloud unter `Repetier-Firmware-Archive/new-evidence/Task0032/` gesichert. Jeweils stimmen heruntergeladene Datei, veröffentlichte Prüfsumme, Upload und Rücklesung überein.

- `arduino-2994-92c853c8-artifact-17971434259.zip` mit 90.696.556 Bytes. Artefakt `17971434259`, SHA-256 `3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4`. Transferlauf `52101022984`, Auftrag `161101718898`.
- `native-1430-92c853c8-artifact-17971913918.zip` mit 31.455.100 Bytes. Artefakt `17971913918`, SHA-256 `21964319c51ef9482e7f3f02cbb6d28065b67327661bfd292b7f51f5a7ad7487`. Transferlauf `52101172784`, Auftrag `161102197404`.

Die Prüfsummen beziehen sich auf die Mitglieder unter `RF2000-X44/` einschließlich des originalen Kopfes der Disassemblierung.

| Lauf | Datei | SHA-256 |
|---|---|---|
| #2994 | `build/Repetier.ino.elf` | `044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0` |
| #2994 | `build/Repetier.ino.hex` | `371b1308dbf4d10de69b83b02c73d3fcfcc1a9cc68a41cc1a322e3591d3c12eb` |
| #2994 | `build/firmware.map` | `cf69a32f0a0d5e3722158668b4fbb935c5e2562899e7e659394d1ac376cb25bc` |
| #2994 | `disassembly.txt` | `f7ebce99b6df5ff4ef6ab264902241204afb0d31968bdda7d3f6b4cb03703f5c` |
| #2994 | `symbols.txt` | `625cb26f1df5d1261bc6d16c8b91e22c951230b06c7cbe19c8cd52e761a3af3d` |
| #1430 | `build/Repetier.ino.elf` | `e806144c52b55fa1214f08762f52b8383c528530f93319912479c453c7e6fea3` |
| #1430 | `build/Repetier.ino.hex` | `2afd9e3c017b5ee487760ae7df6bc861739fb2856c0268f2f781c79de0135d7d` |
| #1430 | `build/firmware.map` | `0505443944e1806a452e30501352f8b178d2f980f54427cd349205825cf92a56` |
| #1430 | `disassembly.txt` | `75577e7e2da5fa2aac1b3d0a93944e2c085bbede03f415bb64d4880fc92ddfe1` |
| #1430 | `symbols.txt` | `625cb26f1df5d1261bc6d16c8b91e22c951230b06c7cbe19c8cd52e761a3af3d` |

Beide Programme belegen 247.952 Bytes Flash, vier mehr als beim vorherigen Arduino-Solo, und 5.594 Bytes globale Daten. Recovery-Einstieg `0x20000`, letztes Anwendungsbyte `0x3c88f`, 36 Bootfälle je Build. Die 556 abweichenden Bytes zwischen den Buildwegen verteilen sich auf 424 Bytes im Trampolinbereich, ein Byte im Konstruktorverweis und 131 Bytes in den Tabellen. Der Vergleich löst sämtliche Ziele auf. Der separate LTO-Link reproduziert die 247.952 Arduino-Bytes. Bei den 4.778 indirekten Schreibstellen und den 124 volatilen Zielausdrücken ergaben sich relativ zum Funktionsanfang keine Änderungen gegenüber #2992.

### Stand der P0-Prüfung

Die reguläre CI ist grün. Das im Archiv enthaltene Ergebnis der P0-Prüfung lautet **`releaseProof=false`**. Die elf unveränderten Bedingungen wurden für Solo erneut ausgewertet. Das Resultat stimmt mit dem gespeicherten Befund überein.

- Bestätigt sind die abgeschlossenen Einzelrechnungen für Vordergrund- und Interruptsperren, die Erneuerungsgrenze sowie Recovery und Watchdog.
- Offen bleiben die überprüfte Zuordnung von Quellen, ELF und Registerzugriffen, Start und Sprungziele, Abschaltung im terminalen Pfad, Fortschritt bis zur Freigabe, Ausgangsabschaltung einschließlich gemeinsamer Reaktionszeit, konservativer Speicherbedarf und getrennte Laufzeitbilanz. Die alte Zuordnung passt nach dem erneuten Linken nicht mehr. Keiner dieser Einträge wurde umgebunden.

Die zusätzliche Nachrechnung auf #2994 bestätigt für die beiden Stackmodelle 770 und 720 Bytes freien SRAM. Die separate Überprüfung der Unterbrechungen einschließlich zehn Gegenproben und die Rechnung der maximalen Zeit ab Timer3-Vergleich mit EEPROM-Zuschlag (22.357 Takte) bestehen. Die 115 überprüften direkten Registerzugriffe entsprechen der Referenz, 114 davon sind verlagert. Die bedingte Kostenrechnung für Timer1 und die vollständige Laufzeit aller möglichen Aufrufe bleiben verschiedene Fragen. Das P0-Ergebnis für #2992 gilt ausschließlich für die seinerzeit geprüften Images.

Der [Adressvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/5faf5f3a863155e3757af4e5b9262343016a52dd/research/task0032-ports/solo-relocation.md) zwischen #2992 und #2994 ordnet alle 97.829 bisherigen Befehle einschließlich Füllwörtern zu. Hinzu kommen zwei NOPs in Timer1. Geprüft sind auch 269 Sprungtabelleneinträge, 1.300 direkte Registerschreibstellen und die Zieladressen der 26 indirekten Schreibstellen mit konstantem Registerziel. Elf veränderte Kopien wurden erkannt. Für veränderliche Zeiger gelten weiterhin die Annahmen der bisherigen Zuordnung. Die formale P0-Bindung bleibt offen.

### Abgleich der Druckfolgen

Für den [Vergleich der Zeitspuren](https://github.com/Nibbels/Repetier-Firmware/blob/b3fe885162065db4a3a3bf70d3adfa9ad8a11881/research/task0032-ports/three-opening.md#direkter-test-des-arduino-programms-vom-27-dezember) wurden die Wiederholungen bereits mit den verfügbaren Arduino-Programmdaten aus #2993 begonnen. ELF und HEX des RF2000-X44 stimmen bytegenau mit #2994 überein. Das gilt auch für die Symbole und den Befehlsabschnitt der Disassemblierung. Der temporäre Pfad im Dateikopf unterscheidet sich. Bei den vorab ermittelten IRQ-Daten stimmen Timer1 samt Wartestellen und Pfadkosten sowie die eigenständigen Angaben zu den Vektoren 21, 23, 25, 26 und 32 überein. Die vollständige Kostenrechnung für COMPB inklusive Ereignisklassen stammt aus dem bestandenen Lauf #2994. Der gebündelte Nachschubversuch ist zusätzlich vollständig mit dem aus #2994 extrahierten Verzeichnis einschließlich der dortigen IRQ-Daten wiederholt. Beide Vergleiche stimmen überein. #2993 selbst bleibt ein fehlgeschlagener CI-Lauf.

Die [23 Vergleiche](https://github.com/Nibbels/Repetier-Firmware/blob/b3fe885162065db4a3a3bf70d3adfa9ad8a11881/research/task0032-ports/three-opening.md) bestätigen für die 16 vollständigen Druckfolgen, beide Paketfenster, die vier Nachschubversuche und das Paar mit Überlaufmeldung dieselben geprüften Ergebnisse wie beim lokalen Programm mit M115 vom Vortag. Der bedingte Nachweis zum [Empfang mit ADC und Z](https://github.com/Nibbels/Repetier-Firmware/blob/b3fe885162065db4a3a3bf70d3adfa9ad8a11881/research/task0032-ports/three-opening.md#hinreichende-startbedingungen-für-die-ereigniszahlen) rechnet bei I = 36 mit einer frühestmöglichen zweiten selbsttätigen COMPA-Auswahl bei Takt 3.110. Die letzte RX-Rückkehr liegt in den beiden geprüften Fällen bei spätestens 2.535. Hierfür müssen unter anderem die Altersgrenzen von 1.560 Takten für eine schon wartende COMPB-Anforderung und 13.848 für den Überlauf eingehalten sein.

Die [Bewegungsbilanz](https://github.com/Nibbels/Repetier-Firmware/blob/b3fe885162065db4a3a3bf70d3adfa9ad8a11881/research/task0032-ports/three-opening.md#bewegungszeit-und-cpu-anteile-bei-wechselndem-nachschub) zeigt beim gebündelten Host für 50,591 mm auf X im Abschnitt N17–269 eine Summe der vorgegebenen Schrittintervalle von 1.199,977 ms. Weitere 380,091 ms ergeben zusammen 1.580,068 ms. Das entspricht 32,018 mm/s. Die Mindestintervalle allein entsprächen bei festgehaltener Folge 42,160 mm/s. Im separaten Abschnitt von 128 G1-Befehlen entfallen 45,34 % der Takte exklusiv auf Timer1, 30,32 % auf die G1-Ausführung. 24 absichtlich veränderte Bilanzen wurden verworfen. Keine Änderung der Geschwindigkeits- oder Gruppierungsregeln.

### Start, Abschaltung und Heizfreigabe auf #2994

Die [direkte Prüfung der Befehle](https://github.com/Nibbels/Repetier-Firmware/blob/b3fe885162065db4a3a3bf70d3adfa9ad8a11881/research/task0032-ports/three-opening.md#unabhängige-kontrolle-der-start--abschalt--und-freigabewege) bestätigt das neue Konstruktorziel, alle drei direkten Aufrufer der Abschaltroutine und die 27 Schreibzugriffe des Abschaltzweigs. Je 4.096 Fälle auf #2992 und #2994, einschließlich undefinierter Zustandswerte. 17 Gegenproben wurden verworfen. Der Test endet bei Rückkehr, Watchdog-Warten oder dem Transfer zum Neustart.

Bei allen 131.072 Kombinationen aus Timer5-Restwert und Compare-Flag stimmt die Fortschrittsprüfung. 1.200 Kombinationen mit PWM sowie ein gesonderter Durchlauf mit beiden Heizerausgängen auf HIGH bestehen ebenso wie sieben Gegenproben. Bei vorgegebenen Timerständen und synthetischer Messreservierung liegen die beobachteten Zeiten bis zur Freigabe, zur WDI-Flanke und zum letzten HIGH bei höchstens 286, 37 und 108 Takten. Die unabhängig überprüften rechnerischen Grenzen sind 719, 41 und 176 bei 1.024 Takten Schutzzeit. Dies sind Modellbefunde.

### Eintritt in den Empfang und in die Entleerung

Die [neue Vordergrundrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/84d600f408bc776a8cebfb48608617f3dc052d6c/research/task0032-ports/solo-reach.md) trennt einen unzulässigen Pfad durch die Heizungsrücknahme und einen durch die Entleerung. Mit den Kosten der jeweiligen Verzweigungen bleiben in der kurzen Klasse bei spätem COMPA **68 Takte** bis zur ersten Lesefrist. Der getrennte Fall am Anfang der Heizfreigabe bleibt bei drei Takten Reserve.

Bei frühem COMPA und einem bereits im Vordergrund laufenden TX gelten mit höchstens sechs Vordergrundtakten je Öffnung zwei weitere bedingte Grenzen. Bei COMPB bis 435 Takten ist der Überlauf von Beginn an enthalten. Für die eingeschränkte ADC- und Tastenklasse bis 588 Takte genügt, dass kein Überlauf wartet und der nächste frühestens bei Takt 1.131 sichtbar wird. Dann liegt die erste Lesung spätestens bei 1.163 und die letzte Rückkehr spätestens bei 2.242. Die Voraussetzungen für die Ankunft weiterer Interrupts sind im Prüfer festgehalten. Ein in Timer1 laufender TX ist hier ausgenommen.

Die [fünf Entleerungswege](https://github.com/Nibbels/Repetier-Firmware/blob/84d600f408bc776a8cebfb48608617f3dc052d6c/research/task0032-ports/solo_handoff.md) zeigen, warum ein einzelner E-Gegenschritt im Leerlauf ohne neue Buchung oder Entleerung offenbleiben kann. M119 belässt ihn. M400 fordert die Entleerung an. Für den gehaltenen Schritt bei I = 36 bestehen 1.792 Ausführungen und zehn Gegenproben. Zwischen dem Lesen des Statusregisters und der Interruptsperre kann noch ein Interrupt eintreten. **Ab Beginn des CLI** gelten bis zur steigenden STEP-Flanke unter den ausgewiesenen Bedingungen 11.307 Takte bei ruhendem Z bzw. 11.366 an der Z-Grenze. Dies ist keine Frist ab Eingang von M400.

Der [Neustart im Leerlauf](https://github.com/Nibbels/Repetier-Firmware/blob/84d600f408bc776a8cebfb48608617f3dc052d6c/research/task0032-ports/solo-reach.md#befehlsannahme-vor-und-nach-einem-transportstopp) bestätigt die Trennung von Befehlsannahme und Ausführung. Ein vor dem Transportfehler bestätigtes M115 kann noch entfallen. Bei Datenüberlauf bleiben auch die OK-Taste und weitere Empfangsdaten ohne Wiederfreigabe. Zwei neue Anwendungsstarts mit den alten SRAM- und EEPROM-Inhalten verwerfen die alten Befehle. Je eine neue Abfrage erhält genau eine Versionsantwort. Der Versuch im Leerlauf hat keinen laufenden Heizbetrieb.

### Start mit RAM aus dem abgebrochenen Drucklauf

Nach dem simulierten Transportfehler bei N169 bleiben 91 ungelesene Bytes im Ring, darunter vier vollständige Fahrbefehle. Der [Startversuch über den Mega2560-Bootloader](https://github.com/Nibbels/Repetier-Firmware/blob/0f48b1bf37d9fe16651b27b52a79603ba1fd5f36/research/task0032-ports/solo-restart.md) übernimmt alle 8.192 Bytes SRAM. Die Peripherie beginnt neu. Das Test-EEPROM enthält X44 Auto und eine synthetische PID-Kennzeichnung. Der Bootloader übergibt die Resetursache als null.

Die Anwendung leert die Empfangsdaten und reagiert auf den noch gesetzten Heizmarker mit `HEATING INTERRUPTED`. Keine alte Bewegung läuft an. Für vier neue Eingaben erscheinen vier `ok 0`, aber kein Befehl gelangt zur normalen Ausführung. Die Heizausgänge bleiben aus. Der Server müsste auch die folgenden Meldungen auswerten, darunter `RequestStop:`, `// action:cancel` und `Thermal first SYSTEM HEATING INTERRUPTED`.

Beim nächsten separat simulierten Start mit dem RAM aus dieser Sperre ist der Heizmarker verbraucht. Die vier neu gesendeten Befehle, alle 28 Lesungen und der Verlauf von X4 und X44 stimmen mit dem Kontrollstart aus leerem RAM überein. Das ist keine automatische Wiederaufnahme eines angehaltenen Druckauftrags. Ein realer Reset, ein Watchdog-Ereignis, weitere USB-Daten und das Verhalten von Repetier-Server bleiben ungeprüft.

### Empfangszeit im Druckstrom

In [sieben vollständigen Folgen](https://github.com/Nibbels/Repetier-Firmware/blob/91f632e9cce262c53e997b4996b6f51ed90a190c/research/task0032-ports/solo-reach.md#erreichbarkeit-langer-empfangslücken) wurden die Auswahlmöglichkeiten für den Empfang nach allen höher priorisierten Diensten verfolgt. Von 39.424 gelesenen Bytes waren 91 das zweite einer durchgehend wartenden Folge. 19 erste Bytes trafen alle drei Timer0-Dienste an, sieben Wartezeiten enthielten einen laufenden Sendeinterrupt. Das höchste beobachtete Alter war 986 Takte. Das ist keine allgemeine Frist.

Die längste Lücke der Folge phase91 würde bei passender Ankunft nur 22 Takte Reserve lassen. Die nötige Bestätigung für das nächste Paket erlaubt dort den ersten Byteabschluss aber frühestens 13.170 Takte nach Ende dieser Lücke. Anders bei N138. Mit einer zusätzlichen Abholung der bestätigten Befehle erreicht die Simulation die vorausberechneten **1.070 Takte bis zum Registerlesen** exakt. 640 Lagen zu je 22 Bytes bestanden, knappste Reserve 210 Takte.

Nach allen 256 bestätigten Befehlen setzt [ein zusätzliches N271](https://github.com/Nibbels/Repetier-Firmware/blob/b07df396f14f7d658bebf283bcb205ec45147fdf/research/task0032-ports/solo-reach.md#zusätzliches-paket-nach-der-letzten-bestätigung) den Druckstrom in den Folgen phase29 und x45 fort. Bei je 640 Lagen zu 22 Bytes lag die längste Wartezeit bei 1.178 bzw. 1.090 Takten. In beiden Fällen traf die Vorhersage das erste Byte in Lage 320 exakt. Bis zur Grenze blieben 102 bzw. 190 Takte. Das Ende der Paketprüfung ist das Lesen des letzten Bytes. Der weitere Befehlsablauf wurde nach der Verschiebung nicht verfolgt.

Die [Paarung der Timer0-Anforderungen](https://github.com/Nibbels/Repetier-Firmware/blob/91f632e9cce262c53e997b4996b6f51ed90a190c/research/task0032-ports/solo-reach.md#gemeinsames-auftreten-der-drei-timer0-dienste) verbindet das gemeinsame Raster des Überlaufs und der PWM mit den Kosten der unterschiedlichen ADC- und E-Pfade. In den 13 untersuchten Klassen bleiben mindestens zwei Takte bis zur ersten Grenze. Weitere [14 Rechnungen für vier Eintrittszustände](https://github.com/Nibbels/Repetier-Firmware/blob/b07df396f14f7d658bebf283bcb205ec45147fdf/research/task0032-ports/solo-reach.md#gleichzeitiger-e-puls-und-abgleich-der-heizungsuhr) erfassen auch aktive Bewegung mit E-Puls, ADC-Veröffentlichung und gleichzeitigem Abgleich der Heizungsuhr. Mit Kompensation und beiden Tick-Aktualisierungen liegt das erste Lesen spätestens bei Takt 1.273, falls Timer1 die erste Auswahl nicht gewinnen kann und die übrigen Bedingungen einschließlich des kurzen Vordergrunds gelten. Beginnt das Fenster während eines Timer0-Dienstes an der ersten Timer1-Öffnung, sind es 1.254. Bei beliebigem Timer1-Vorrang oder anderen Wiedereinstiegen fehlt diese Schranke.

[39.333 Empfangsfolgen](https://github.com/Nibbels/Repetier-Firmware/blob/19725a25b19fd8a8a8119e6211dcefd2448ddfb2/research/task0032-ports/solo-reach.md#gemessene-eintrittsbedingungen-der-sieben-druckläufe) wurden nach dem beim ersten Byte aktiven Dienst getrennt. Zehn überlappen mit zwei Timer1-Aufrufen, davon zwei mit Z-Schritt. Das höchste beobachtete Alter in dieser Gruppe lag bei 934 Takten. Die 20.163 Überläufe wurden nach höchstens 944 Takten bestätigt. In zwei Fällen war ein Sendeinterrupt innerhalb von Timer1 aktiv. Die dort gemessenen Bytealter waren 69 und 68 Takte. Für diese beiden Rückkehrorte liegen die bedingten Obergrenzen einschließlich der zusätzlichen Timer0-Arbeit bei 1.279 und 1.270. Die Rechnung mit dem längeren alten Timer1-Rest und spätem COMPA bleibt separat.

### M400 mit frischen Timerphasen

Bei leerer Queue und ohne überfällige freigegebene Interrupts begrenzt [die Rechnung ab Beginn der M400-Verarbeitung](https://github.com/Nibbels/Repetier-Firmware/blob/91f632e9cce262c53e997b4996b6f51ed90a190c/research/task0032-ports/solo_handoff_timing.md) den offenen E-Gegenschritt genauer. Es gelten I = 36, durchgehender Besitz des Ausgangs und die genannten Timerbedingungen. Bei serieller Last wird in jeder Richtung höchstens eine Anforderung je 640 Takte angesetzt.

| Z am Eintritt | Bis E-STEP ohne UART | Mit RX und TX |
|---|---:|---:|
| Ziel erreicht | 13.733 | 16.764 |
| Genau ein rechtzeitig fälliger Z-Schritt | 13.965 | 16.996 |
| Feste untere Weggrenze | 14.133 | 19.307 |

540 Ausführungen mit eingeschobenem Timer1 und vier Gegenproben ergänzen die Zeitrechnung. Ein letzter Z-Schritt setzt unter anderem mindestens 51.017 Takte Z-Alter, einen betriebsbereiten Motor und die erste sichtbare Timer1-Anforderung spätestens bei Takt 176 voraus. Die Höchstwerte reichen bis zur E-Flanke. Sie schließen weder das Warten vor Beginn der Befehlsverarbeitung noch das Ende des Kommandos ein.

### Richtungswechsel am Extruder

[Vorhalt und ECMP mit wechselnder Richtung](https://github.com/Nibbels/Repetier-Firmware/blob/5faf5f3a863155e3757af4e5b9262343016a52dd/research/task0032-ports/solo_signed_service.md) sind jetzt für vier Bewegungsfamilien begrenzt. Bei 30 oder 31 X-Schritten mit mindestens 2.103 Takten Abstand innerhalb jeder kurzen Linie, bis zu vier E-Buchungen, Vorhalt bis 17 und ECMP bis 100 % bleiben unter den angegebenen Interruptannahmen höchstens 22 E-Schritte offen. Ab Eintritt in `drain()` bis zum letzten Puls sind es höchstens 158.516 Takte (9,91 ms). Die Zeit bis zu dieser Anforderung kann bei ausbleibendem Nachschub und einem gehaltenen Gegenschritt beliebig lang sein.

Der verlinkte Code durchlief 13.272 einzelne Buchungen, 1.620 Entleerungen mit 28.620 Pulsen, 16 Umkehrfolgen und eine Folge mit 256 wechselnden Buchungen. Die Laufzeitrechnung ist von diesen funktionalen Prüfungen getrennt.

### Abgleich der Verwendungen mit Task0039

[Alle 253 Python-Hosttests und drei Workflows](https://github.com/Nibbels/Repetier-Firmware/blob/91f632e9cce262c53e997b4996b6f51ed90a190c/research/task0032-ports/consumer_scope.md) wurden statisch auf Verweise untersucht. Für die 51 gemeinsamen C++-Einheiten des Solo-Sketches stimmen die 3.669 lokalen Zuordnungen zu 196 Quellen und Headern in beiden Builds überein. Ältere Prüfstände bleiben unter anderem für die Rampen, die negative FIFO-Gegenprobe, den Wurzelvergleich und die Ganzzahlwerte des Zahlenvergleichs in Benutzung. Der Prüfer umfasst 693 Dateien. Er weist keine Ausführung der optionalen Jobs nach.

Der reguläre Simulationstest für die Phasenuhr verwendet eine ältere Kopfdatei ohne `edgeDeadline()`. Der [zusätzliche Produktionsvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/91f632e9cce262c53e997b4996b6f51ed90a190c/research/task0032-ports/solo-reach.md#direkter-vergleich-mit-der-z-uhr-der-firmware) liefert auf beiden Versionen dieselben Summen über 3,2 Millionen Operationen. Die Methode selbst besteht 67.502.076 Rechenvergleiche. Im AVR-Programm von #2994 wurden außerdem 5.918 Paare von Aufrufen zur Vorbereitung und Freigabe der Z-Flanke geprüft.

## Verbleibende Bedingungen

Die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) gelten weiter.

| Teil | Nächster offener Nachweis für Solo |
|---|---|
| H1 | Die Annahmen für die E-Schuld an die tatsächlich erzeugten Linien binden. Zeit bis zur Entleerungsanforderung für begrenzten Nachschub und laufende Bewegungen bestimmen. Zulässige Bereiche und Gruppierungsentscheidung abschließen. |
| H2 | Erreichbarkeit und Wiederherstellung der Startbedingungen für die Zeitfenster nachweisen, einschließlich früher COMPA-, gleichzeitiger TX- und übernommener PWM-Arbeit. Boot, Referenzfahrt und gültiges Mesh durchgehend bis zur Bewegung verbinden. Nach dem ersten N169-Neustartversuch die möglichen Fehlerzeitpunkte, den Einfluss noch sendender Gegenstellen und die längste Unterbrechung begrenzen. |
| H3 | Die formale Prüfung der neuen Programmversion einschließlich der verbleibenden dynamischen Verwendungen abschließen. Die vier bestandenen Solo-Bedingungen ersetzen die vollständige P0-Prüfung nicht. |
| H4 | Vor einer Ablösung weitere indirekte Verwendungen prüfen, die aktiven Gegenproben erhalten und nach den übrigen Nachweisen den gemeinsamen Abschluss mit Task0039 festhalten. |

Diese Versuche waren rein softwarebasiert. Weder der reale Drucker noch der Repetier-Server waren angeschlossen.
