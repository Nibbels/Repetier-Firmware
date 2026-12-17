# Task0032 · Timer0 und Empfang nach einer Pause

**17.12.2026 · Punkt 5 bleibt offen.** Auf [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411) bleibt der Startwert von OCR0B bei 64. Der Startwert 95 ist ein Versuch im warmen AVR-Modell. Die kleinste gemessene Reserve des ersten Bytes steigt von 8 auf 175 Takte. Das ist eine Aussage über die untersuchten Zeitfenster. Eine allgemeine Untergrenze und ein höherer Durchsatz sind damit nicht belegt.

## Warum der Versatz wirkt

Timer0 zählt alle 64 CPU-Takte. Beim Überlauf wird das Flag direkt gesetzt, beim Vergleich B eine Zählerflanke nach Gleichheit. Die Firmware erhöht OCR0B jeweils um 64 modulo 256. Damit liegen jeder vierte PWM-Termin und der Überlauf nur 64 CPU-Takte auseinander. Bei 95 beträgt der kleinste Abstand 2.048 Takte. Das ist das Maximum unter allen 256 Startwerten. Auch 31, 159 und 223 erreichen es. Die PWM-Periode bleibt bei rechtzeitiger Neuprogrammierung 4.096 Takte. Die [Aufteilung des ursprünglichen Engpasses](Task0032-planner-cost.md) erklärt, warum beide Dienste gemeinsam den Empfang verzögern können.

## Wo das erste Byte am längsten wartet

Je Variante wurden 15 geheizte Folgen mit N Befehlen durchsucht. Nach Freigabe des Sendekredits wurde für jede mögliche erste Byteankunft bis zum letzten erfassten Auswahlzeitpunkt die nächste RX-Auswahl bestimmt. Die Reserve ist der Abstand vom abgeschlossenen UDR-Zugriff zum Ende des dritten Bytes bei 640 Takten pro Byte. Nur für den jeweils ungünstigsten Start je Folge lief der Zusatzbefehl vollständig bis zum Bewegungsende. Alle Bytes dieser Läufe bestanden die FIFO-Prüfung.

| Board | N | Reserve mit 64 in Takten | Reserve mit 95 in Takten |
|---|---|---|---|
| RF1000 | 16 / 32 / 64 | 220 / 262 / 305 | 359 / 381 / 330 |
| RF2000 | 16 / 32 / 48 / 64 | 210 / 93 / 198 / 290 | 345 / 344 / 348 / 329 |
| RF2000-X44 | 16 / 24 / 32 / 64 | 213 / 95 / 97 / 145 | 337 / 356 / 340 / 343 |
| RF2000v2 | 16 / 32 / 64 / 96 | 8 / 93 / 296 / 294 | 175 / 374 / 214 / 303 |

14 von 15 Minima steigen. Beim RF2000v2 mit N = 64 sinkt die Reserve um 82 Takte. Bei N = 16 wandert der Engpass von Takt 6.422.386 auf 4.851.514, vor das Ende der ursprünglichen Bewegung. Die neue Wartezeit bis zum abgeschlossenen Lesen beträgt 1.105 Takte. Über die 30 Läufe je Variante sinkt die längste beobachtete Verzögerung bis zur Überlaufbestätigung von 1.062 auf 512 Takte, bis zur Neuprogrammierung von PWM von 685 auf 661.

## Dieselben Ankunftszeiten

Die [84 Einzelstarts](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49999694893) auf RF2000v2 mit N = 16 halten das erste Byte des 17. Befehls bei Takt 6.422.386 bis 6.422.469 fest. In allen 168 Läufen wurden je 306 Bytes in richtiger Reihenfolge bis zur letzten Quittung verarbeitet. Die Spitze der Kreditbelegung bleibt bei 126 von 127 Bytes.

| Messung in Takten | OCR0B = 64 | OCR0B = 95 |
|---|---:|---:|
| Reserve des ersten Bytes | 8–91 | 1.243–1.247 |
| Kleinste Reserve der folgenden auswertbaren Bytepaare des Zusatzbefehls | 565 | 854 |
| Letzte Quittung | 6.451.648 | 6.454.016 |

Der Zugriff auf das erste Byte gelingt früher. Die letzte Quittung kommt hier 2.368 Takte später, also 148 µs bei 16 MHz. Die gesamte Folge mit 95 hat wegen der vorherigen Befehle nur 622 Takte Mindestreserve.

Für sechs auffällige Fälle wurde zusätzlich jeweils der ungünstigste Zeitpunkt beider Varianten festgehalten und dann mit **beiden** Startwerten bis zum Bewegungsende durchgerechnet. Das ergibt zwölf Paare. Bei gleicher Ankunft stimmen Spitzenrückstand, vorzeichenbehaftete E-Schrittzahl und XYZ-Endposition im jeweiligen Paar überein. Kein E-Rest am Ende dieser Läufe. Beim RF2000 mit N = 48 beträgt die Spitze bei Takt 4.589.416 jeweils sieben Schritte, bei 6.143.605 jeweils drei. Die unterschiedlichen Spitzen in der ersten Suche erklären sich hier durch die verschiedenen Ankunftszeiten.

## Können beide Interrupts dasselbe Empfangsfenster betreffen?

Gemessen wird vom Setzen des Flags bis zur Rückkehr aus dem Interrupt, einschließlich der Wartezeit. Für die beiden Richtungen wird der kleinste Abstand vom Ende des älteren Dienstes zur Fälligkeit des jeweils anderen ermittelt. Ein negativer Abstand bedeutet überlappende Anforderungszeiten. Bei Startwert 64 gibt es solche Überlappungen in allen zwölf Läufen. Mit 95 bleiben mindestens 1.312 Takte von PWM bis Überlauf und 1.468 in Gegenrichtung. Im ungünstigsten Paar beträgt der Abstand damit 32 Takte mehr als das Empfangsfenster. Diese 32 Takte sind von der RX-Reserve zu unterscheiden. Damit berührt in diesen Läufen kein halboffenes Fenster von 1.280 Takten beide Dienste.

Allgemein genügen bei 2.048 Takten zwischen benachbarten Terminen der beiden Dienste höchstens 768 Takte vom früheren Termin bis zur Rückkehr. Diese Bedingung ist für beliebige Vorlast bisher nicht nachgewiesen. Die bisherige bedingte Grenze von 3.738 Takten betrifft die Neuprogrammierung und reicht dafür nicht. Auch ein einzelner Dienst kann zusammen mit Timer1, Advance und gesperrtem Hauptprogramm den Empfang verzögern.

## Start und offene Prüfung

Timer0 läuft bereits, wenn `HAL::setupTimer()` das alte Vergleichsflag löscht und die PWM freigibt. Über alle 256 Zählerstände und 64 Vorteilerphasen verschiebt sich der erste künftige Vergleich mit 95 in 14.400 Zuständen um 1.984 CPU-Takte nach hinten und in 1.984 Zuständen um 14.400 nach vorne. Beide möglichen Reihenfolgen bei gleichzeitigem Löschen und Setzen bleiben innerhalb dieser Grenzen. Das sind Zustände im Modell, keine Eintrittswahrscheinlichkeiten. Bei allen acht zyklischen Zielwerten der beiden Varianten ergibt ein Schreiben 1 bis 4.031 Takte nach dem Flag genau 4.096 Takte bis zum nächsten Flag, gemessen ab dem alten Termin. Der Grenzfall 4.032 erreicht Gleichheit und wird vom Modell abgelehnt.

Vor einer Firmwareänderung zuerst die reale Startsequenz im verknüpften AVR-Code samt erster Heizfreigabe und Watchdog prüfen. Dann die offene Vorlast an den Übergängen zwischen Queue, Leerlauf, Wiederholung und Anlauf begrenzen. Die [übrigen Anforderungen aus Punkt 5](Task0032-point5.md) einschließlich E-Dauerbedienung, Host unter Last, P0 und unabhängiger Prüfung bleiben offen. Keine Hardwarefreigabe.

## Reproduktion

- [Referenz mit 64](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943017049) auf den [abgeglichenen Vorab-Binärdateien](Task0032-planner-cost.md). [Direkte Referenz auf #2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49998434329) für die 84 Starts und [neue Suche](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49998763068) mit 15 Varianten und einer unveränderten Kontrolle auf RF2000v2.
- [Feste Zeitpaare, Starttest und beide Serien mit 84 Ankünften](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50000728880) auf dem [Diagnosezweig](https://github.com/Nibbels/Repetier-Firmware/tree/afc9b2250a11fff00d8b6d3a37db1adc0c10da86/tools). Alle 14 Jobs bestanden. Auch die [16 Kontrollen des bisherigen Modells](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50000048523) bestanden. Die Reihenfolge für `PYTHONPATH` steht im [Workflow](https://github.com/Nibbels/Repetier-Firmware/blob/afc9b2250a11fff00d8b6d3a37db1adc0c10da86/.github/workflows/task0032-timer-fixed.yml). `task0032-planner` muss vor `task0032-point5` stehen, damit der Beobachter bei N = 96 auch den unterfüllten Anlauf prüft.
- Integriertes Artefakt `17075476178` zu [32aaa27b](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8), SHA-256 `e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870`. Der Versuch ändert im Modell nur den initialen Vergleichswert. Keine Änderung an Produktivcode, Takt, Heizperiode, RX-Kredit oder E-Richtungsregel.
