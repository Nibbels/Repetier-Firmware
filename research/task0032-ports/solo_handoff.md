# 0032 H1 · Ein offener E-Umkehrschritt auf RF2000-X44

Der Zeitnachweis beginnt an einem **tatsächlich ausgeführten Übergabepfad**. Ein bloßer Leerlauf hat dafür keine Frist. Die Rechnung betrifft die AVR-Pins im Modell, ausschließlich Standardarchiv #2994. Sie ist keine Druckerabnahme.

```sh
python3 -B "$R/solo_handoff.py" "$CURRENT" "$ZIP" > handoff.json
```

`CURRENT` bezeichnet den unveränderten Firmwarestand `92c853c816a87ebafe1fb12def40e025cdf3eb31`, `ZIP` das vollständige CI-Archiv, `R` das Verzeichnis dieses Dokuments. Python ab 3.11 mit NetworkX. Das Skript prüft Archiv, ELF und Prüferstände. Es nutzt das vorhandene AVR-Modell und beobachtet den vom unveränderten IRQ-Prüfer aufgebauten Timer1-Graphen.

## Warum Leerlauf allein nicht genügt

Der Test beginnt mit bekannter Vorwärtsrichtung, Advance aktiv, Schrittintervall 36 Timer0-Ticks, ohne Sperre oder Restwartezeit. Er setzt für die letzte Vorsteuerung genau einen Schritt. COMPA führt ihn aus und schaltet nach der Wartezeit ab. Timer1 zählt 70 Leerlaufbesuche ab. Beim 71. gibt er den Vorhalt frei. Damit bleiben pending = −1, lead = 0, Richtung vorwärts, draining = 0 und OCIE0A = 0.

Dieser Zustand ist für die betrachtete E-Fortsetzung induktiv stabil. In `ExtrusionOutput::onIdleTick` führen relaxTicks = 0 und lead = 0 direkt zum Rücksprung (0x99b4, 0x9ab6, 0x9ac0, 0x9a96). Das Compare-Flag allein aktiviert OCIE0A nicht. Ein einzelner Gegenschritt darf ohne draining bei aktivem Advance die Richtung nicht wechseln. Ohne andere E-Schreiber oder Übergabe lässt sich die Folge beliebig verlängern. 128 weitere vollständige Timer1-Aufrufe und eine erfolgreich zurückkehrende `QueueAndZ`-Wartefunktion bestätigen den Zustand. Das ist eine konstruierte E-Fortsetzung im verlinkten Programm. Sie belegt weder einen vollständigen Verlauf ab Reset noch die Abwesenheit späterer externer Abbrüche.

## Wann die Firmware wirklich entleert

Der Link enthält fünf direkte Aufrufe von `drain()`. Die Spalten messen ab **Ausführungsbeginn des CLI** im jeweiligen geprüften Fragment. 7 Zustandsvarianten × 256 alte OCR-Distanzen ergeben 1.792 Ausführungen. Die Werte gelten für den oben beschriebenen offenen Gegenschritt und die konkreten Eingaben im Skript. Sie sind keine Maxima über sämtliche Maschinenzustände.

| Aufruf | Eintrittsbedingung im Quellpfad | Bis SREG wiederhergestellt | Bis STEP hoch |
|---|---|---:|---:|
| 0xe8b4 Pause, finishExtrusion | passende Phase, kein Fehler, Direktfahrt und Panel-Jog inaktiv | 167 | 11.231 |
| 0x24b74 waitForMotion | AllOutputs, Queue leer, Z fertig oder begrenzt, keine Pause oder Direktfahrt, kein Fehler, keine Blockierung oder Verschachtelung | 243 / 302 | 11.307 / 11.366 |
| 0x2c6d0 finishPrintStop | StopBraking, keine laufende Bewegung aus Queue oder Direktfahrt, E frei, zwei Queue-Zustände | 215 / 224 | 11.279 / 11.288 |
| 0x2d4e4 runCompletion | zugelassener Abschluss-Retract innerhalb des Zeitbudgets, Direktfahrt beendet | 163 | 11.227 |
| 0x34138 dispatchPendingMotion | zugelassene Pause, ManualExtrusion oder StandbyManualExtrusion, Bewegung beendet | 158 | 11.222 |

13 von 21 direkten Aufrufern von `waitForMotion` setzen AllOutputs, darunter M400. Die übrigen acht setzen QueueAndZ, darunter M119. Die JSON-Ausgabe enthält alle direkten Adressen. Die fünf Fragmente starten in der kritischen Sektion mit vorbereiteten Registern. Nur für M400 wird auch der Vorlauf ab `dispatchMachine` durchgerechnet.

Ab Wiederfreigabe kostet die erste Auswahl höchstens 3 × 64 + 3.963 Takte. Das alte Ziel liegt null oder einen Tick entfernt, das neue zwei Ticks. Ein weiterer Tick deckt die Sichtbarkeit. Nach der ersten Auswahl folgen 141 Takte bis zur Zählerprobe für die Richtungswartezeit, 42 × 64 bis zur Sichtbarkeit, erneut 3.963 bis zur Auswahl und 117 bis STEP. Zusammen höchstens **11.064 Takte**, 11.180 bis Ende des STEP-Vektors. Bleibt der Ausgang anschließend unverändert, endet auch der letzte Wartevektor bis 17.675 Takte ab Wiederfreigabe. Das Kommando kann noch laufen.

Die 3.963 setzen die Bedingungen von `joint_eservice.py` voraus, insbesondere den dort angesetzten EEPROM-Zuschlag von drei Takten, ununterbrochene Freigabe des sichtbaren Compare-Flags bis zur Auswahl, die geprüften Vektoren, normale Timer1-Eintritte, intakte Register, Speicher und Takte. Keine konkurrierende Buchung, Umkonfiguration, Sperre, Rücknahme, Störung oder Abschaltung. Bei ausstehender Entleerung kann etwa eine neue Direktfahrt die Freigabe vor DIR zurücknehmen. Zehn Negativkontrollen prüfen u. a. diesen Fall, bewegliches Z, Temperaturfreigabeverlust und zwei bewusst geänderte Operanden in privaten Interpreterkopien.

## Zusätzliche Grenze für den ruhenden M400-Pfad

Auf dem konkreten störungsfreien M400-Pfad bis CLI müssen alle Timer1-Aufrufe den Leerlaufpunkt 0x99b4 durchlaufen. Die Vereinigung seiner Vor- und Nachfolger mit dem Punkt selbst umfasst 1.519 der 38.254 Timer1-Zustände. Sie ist azyklisch. Der längste Pfad braucht einschließlich Eintritt höchstens 2.165 eigene Takte. Maximal elf Instruktionsgrenzen erlauben eine Unterbrechung. Timer1 sperrt sich selbst, alle weiteren Vektoren sind unverschachtelt und kosten höchstens 1.567 Takte. Nach RETI läuft mindestens eine Instruktion des unterbrochenen Kontexts. Damit genügt pro Vordergrundgrenze ein Ansatz von 2.165 + 11 × 1.567 = 19.402 Takten, ohne Annahme einer mittleren IRQ-Rate.

Ab Beginn der ersten Instruktion von `dispatchMachine` bei 0x5d60 sind es 423 eigene Takte bis zur Wiederfreigabe und 114 mögliche Unterbrechungsgrenzen vor CLI. Damit ergeben sich höchstens **2.223.315 Takte** bis STEP, rund 139 ms bei 16 MHz. Ab M400-Zweig 0x612e sind es 942.686, ab dem IN vor CLI noch 30.710. Die frühere Summe von 11.308 ab IN gilt nur ohne Unterbrechung zwischen IN und CLI. Ab ausgeführtem CLI sind es im ruhenden Fall 11.307. Diese bewusst groben Rechnungen begrenzen weder die Ankunft von M400 noch die Zeit bis zur Entleerbarkeit einer beliebigen Queue.

Für einen Eintritt mit frischen Timerphasen begrenzt die [erneute Rechnung mit Mindestabständen](solo_handoff_timing.md) den Vorlauf erheblich enger. Sie umfasst auch den Fall eines letzten rechtzeitig fälligen Z-Schritts.
