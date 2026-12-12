# Task0044 – Vollabbruch und STEP-Abstände auf dem gemeinsamen Quellstand

## Abgleich vom 12. Dezember 2026

[27c172ed](https://github.com/Nibbels/Repetier-Firmware/commit/27c172ed51cadb55588386fe504c3a831613d0cd) enthält Main 9336c501. Die vier Konflikte betrafen Prüfinfrastruktur. Das EEPROM-Replay ruft die Advance-Persistenz und die Reservierung des früheren Digit-CMP-Feldes auf. Die Planer-Vorrichtung behält beide Flow-Layouts. Die Quellenbindungen der Nachschub- und E-Analyse beziehen sich auf die neuen PrintJob- und Queue-Fassungen. 24 Git-Blob- und 16 SHA-256-Bindungen wurden abgeglichen. Der [26er-Satz](task0044-queue-patch.md#reproduktion-und-offene-abnahme) und die sechs Ergänzungen task0044-advance, task0044-chords, task0032-g1-activity, eeprom-storage, task0034-terminal-stop und cu062-terminal-owner bestanden lokal.

[e7022bd1](https://github.com/Nibbels/Repetier-Firmware/commit/e7022bd1ba33858476b83639b34ad951f0e4605c) enthält zusätzlich Main 1ed95699 samt [M3904-Ausbau](z-offset/m3904-retirement.md). Bed-Mesh, CU034-Dispatch, serielles Protokoll und Task0032-Mesh-Kalibrierung bestanden lokal. Der Produktionsbaum ist identisch mit der [B2-Kombination ohne UI-Patches](task0044-mixed-supply.md#übergabe-an-0032), Git-Baum 707bc1957b18e090e0448b1386553ee295f4a954. Damit sind die beiden unabhängigen UI-Änderungen auch bei den Flash-Angaben klar zu unterscheiden. Die folgenden Tests liefen auf dem dazugehörigen lokal gebauten RF1000-ELF mit SHA-256 01b1dab3aea88b043f10e42500a2e23061b3d04402cde24794208afbeaf702e1. Die Vergleichsfassung mit UI hat den ELF-Hash 7c453849c89fb8ecd94bd424168a7c16c7f5c18752362d1695d5b5d9c3c2c6ca.

## Drei getrennte Abbrüche

Der [HeatWait-Test](../tools/task0044/task0044-heatwait.py) führt 20 nummerierte Binary-V2-G1 durch Parser, Dispatch und 40er-Planer. Ein weiteres G1 liegt bereits dekodiert vor. Bei L20 und laufendem Timer1 wartet der Test auf positive Austrittsenergie und Rate, eine teilweise ausgeführte Strecke und echten E-Vorhalt. Der Einstieg in den gelinkten Vordergrundfehler erfolgt zwischen zwei Interrupts mit freigegebenen Interrupts. Der Test setzt den bereits fehlgeschlagenen Heizwartefall voraus. Die Ursache des Heizfehlers wird hier nicht erzeugt.

| Ausführung beim Abbruch | Belegte Plätze | X-Flanken | E-Flanken |
|---|---:|---:|---:|
| Normaler Slot mit reserviertem Nachfolger, offene E-Anforderung und aktiver Compare A | 13 | 49 | 9 |
| Erste Hälfte eines gemeinsamen Slots vor der internen Wiederholung | 6 | 161 | 27 |
| Zweite Hälfte mit vorbereitetem Nachfolger | 6 | 177 | 32 |

Beide Bilder lieferten diese Werte. In der ersten Hälfte kann der gemeinsame Slot seine eigene Weiterfahrt reservieren. Beim regulären Übergang und in der zweiten Hälfte sind ein weiterer vorbereiteter Slot mit positiver Startrate, Restweg und ein positiver Ausgang des laufenden Slots erforderlich.

Der Test setzt gezielt eine vorbereitete DMS-Beobachtung mit Bestätigung und offener Lernfreigabe. Der echte Fehlerpfad widerrief sie einschließlich der noch frischen Z-Freigabe. Er leerte die Queue im Interruptschutz, nahm E-Vorhalt und E-Schuld zurück und sperrte den E-Ausgang. Auch die direkte erneute Übergabe des geparkten G1 und 10 ms nachlaufende Timerzeit erzeugten keine weitere X- oder E-Flanke. Genau ein weiterer Timer1-Eintritt schaltete seinen Compare ab. Zurückbleibende inaktive Rechenwerte der letzten Rate sind erlaubt. Die vorhandenen Prüfungen für reguläre Queue-Entnahme und Timer-Rückkehr bleiben streng.

## Was die zusätzlichen STEP-Wendepunkte bedeuten

Die [Flankenauswertung](../tools/task0044/task0044-step-variation.py) zerlegt jeden Abstand in die Wartezeit von der letzten Flanke bis zum Compare, Eintrittsverzug, eingeschobene Interruptzeit und Eigenzeit bis zur neuen Flanke. Der Vergleich benutzt den mittleren Wegabschnitt des [gemischten Laufs](task0044-mixed-supply.md) mit 1.000 G1 und 20 vorgelegten Befehlen. Er umfasst 7.947 X-Abstände. Das ältere RF1000-Bild vor B2 trägt SHA-256 e7ce0462dbaee9aa0a7a864f76d5aa5c0a63a10ee16fbe9af0acadd0d7e72332.

| Messgröße | Vor B2 | B2 |
|---|---:|---:|
| Täler der Sollrate | 89 | 54 |
| Maxima der STEP-Abstände | 993 | 1.670 |
| Davon bei konstanter Sollrate einschließlich beider Schultern | 359 | 1.364 |
| Davon nur mit unterschiedlichem Timer1-Eintrittsverzug | 231 | 805 |
| Davon mit höchstens vier Takten Spannweite | 215 | 739 |
| Größter beobachteter Eintrittsverzug in Takten | 136 | 132 |

Die Teilmengen sind geschachtelt. Vier Takte entsprechen bei 16 MHz einer Viertel-Mikrosekunde. Die größeren Schwankungen haben eine eigene Ursache. G1 408 wird bei 31 Plätzen auf 3.059 Schritte/s begrenzt. G1 409 bis 432 dürfen nach Überschreiten der 32er-Schwelle 9.142 anfordern. Bei G1 422 erreicht die Ausführung 8.363 Schritte/s. Die kurze Restqueue begrenzt G1 445 auf 670. Bei der schnellsten bzw. langsamsten Flankenfolge sind inzwischen 17 bzw. 10 Plätze belegt. Aufnahme und Ausführung liegen zeitlich auseinander.

Die Messungen sind gelinkte Diagnosen. Sie belegen weder konkurrierenden UART-, Heiz- und DMS-Betrieb noch die allgemeine Abschaltzeit, den Stackspielraum oder das Verhalten am Drucker. Die gemeinsame Qualifikation verbleibt bei 0032/0039.
