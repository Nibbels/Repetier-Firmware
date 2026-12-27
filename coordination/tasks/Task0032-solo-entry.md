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

## Verbleibende Bedingungen

Die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) gelten weiter. Dazu gehören die durchgehende E-Bedienung, der zulässige Ankunftsbereich bei wechselndem Nachschub, der Übergang vom Start zur referenzierten Bewegung mit gültigem Mesh, Wiederanlauf sowie die endgültige Bindung der P0-, Ressourcen- und Vergleichsprüfungen. Diese Versuche waren rein softwarebasiert. Weder der reale Drucker noch der Repetier-Server waren angeschlossen.
