# USART-DOR: Primärbefund und Grenze der Ereigniszeitpunkte

Stand: 3. Dezember 2026. Read-only Review für Task0032; keine Firmwareänderung und kein Hardwaretest.

**Ergebnis:** Die geprüften Datenblattstellen legen den internen DOR-Entscheid nicht CPU-genau auf das erste Low-Sample fest. Sie beschreiben eine davon getrennte Startbitvalidierung. Deshalb sind DOR-Offsets von 0, 32 oder 36 Zyklen zunächst unterschiedliche Ereignismodell-Hypothesen. Weder 0 noch 36 ist hier als garantierte Siliziumgrenze bewiesen.

## Primärquelle: was belegt ist

[Microchip, ATmega640/1280/1281/2560/2561, DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf), gedruckte Seitenzahlen:

- **§22.7.4, S. 212; §22.10.2, S. 219:** DOR setzt einen vollen Zwei-Byte-Empfangspuffer, ein wartendes Shiftregister-Byte und ein neu erkanntes Startbit voraus. Die Formulierung „new start bit is detected“ nennt keinen Abtastindex.
- **§22.8.1, S. 213–214, Abbildung 22-5:** Das erste Low-Sample startet die Erkennungssequenz. Im Normalmodus prüfen Samples 8, 9 und 10 das gültige Startbit. **§22.7.1, S. 209** beschreibt den Empfangsbeginn anhand eines gültigen Startbits.
- **§22.8.2, S. 214–215, Abbildung 22-7:** Nach der Stopbit-Abtastung ist eine neue Startflanke möglich. Die Abbildung zeigt keine DOR-, FIFO-Transfer- oder RXC-Zeitspur.
- **§22.3.1, S. 202:** Der Empfangsabtasttakt stammt aus dem Baudgenerator mit Teiler `UBRR + 1`.

## Eigene Zeitrechnung für die Fixture-Konfiguration

Die unveränderte Firmware setzt in `Repetier/UsbSerial.cpp`, `UsbSerial::begin()`, Normalmodus, `UBRR0 = 3` und 8N1. Damit beträgt der Abtastabstand vier CPU-Zyklen. Hier bezeichnet **t0 ausdrücklich das erste Low-Sample**, nicht ohne weitere Annahme die äußere Pinflanke.

| Ereignis | CPU-Zyklen relativ zu t0 |
|---|---:|
| Erstes Low-Sample, Sample 1 | 0 |
| Startbit-Samples 8 / 9 / 10 | 28 / 32 / 36 |
| Stopbit-Samples 8 / 9 / 10 bei 8N1 | 604 / 608 / 612 |
| Bisher deklarierte Fixture-Completion | 616 |
| Nächstes erstes Low-Sample bei nominaler 640-Zyklen-Framefolge | 640 |
| Sample 10 dieses nächsten Startbits | 676 |

Beispiel: Stop-Sample 10 liegt bei `9 × 16 × 4 + (10 − 1) × 4 = 612`. Die Completion-Varianten 612/616/620 entsprechen dem letzten Stop-Sample sowie einem beziehungsweise zwei Abtasttakten danach. Diese Rechnung bestimmt **keine zusätzliche interne Registerlatenz**.

## Inferenz und weiterhin unbekannte Pipeline

Die Beschreibung des Empfangsbeginns motiviert einen DOR-Entscheid bei validiertem Startbit stärker als ein sofortiges Verwerfen beim ersten Low-Sample. Das ist eine Interpretation des Zusammenhangs, keine explizite Spezifikation des DOR-Latchtakts. Bei zwei übereinstimmenden Proben ist die Mehrheit rechnerisch bereits nach Sample 9 bestimmt; auch daraus folgt kein belegter DOR-Offset 32.

Ungeklärt bleiben die genaue Verknüpfung von Startvalidierung und DOR, Stopbitentscheidung und FIFO-/RXC-Sichtbarkeit sowie die CPU-genaue Freigabe und Nachfüllung beim UDR-Lesen. Die untersuchten Offsets sind daher **keine bewiesene vollständige Zeitspanne aller Hardwarevarianten**.

Bei einer Sensitivitätsprüfung muss die absolute Completion unverändert bleiben, wenn nur der DOR-Entscheid verschoben wird: `detected_start = t0 + delta`, `complete = t0 + completion_offset`. Das gemeinsame Verschieben beider Zeitpunkte würde eine andere Frage untersuchen. Die bestehende Freigabe am LDS-Instruktionsende und die Reihenfolge gleichzeitiger Ereignisse bleiben gesonderte Modellannahmen.

## Separat gemessene Sensitivität: vorhandene Berichte

Die folgenden Ergebnisse stammen aus dem separaten [Sensitivitätstreiber](rx-timing-sensitivity-1817-1821.py) mit unveränderten Modellmodulen aus `9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22`. Beim Erstellen dieses Primärreviews wurden nur die vorhandenen JSON-Berichte gelesen; es wurden keine weiteren Replays ausgeführt.

| DOR-Offset | Baseline #1817, Timer0-Phase 0 | Baseline #1817, Timer0-Phase 32 | Kandidat #1821 |
|---|---|---|---|
| 0 | Byte 74 verloren; UDR-Freigabe 3 Zyklen später | Byte 74 verloren; UDR-Freigabe 34 Zyklen später | 12/12 Fälle behalten jeweils 96/96 Bytes |
| 32 | 96/96 Bytes | Byte 74 verloren; UDR-Freigabe 2 Zyklen später | 2/2 Fälle behalten jeweils 96/96 Bytes |
| 36 | 96/96 Bytes | 96/96 Bytes | 2/2 Fälle behalten jeweils 96/96 Bytes |

Offset 0 umfasst je Bild drei Completion-Offsets (612/616/620), zwei Timer0-Phasen und beide Gleichzeitigkeit-Reihenfolgen. Offsets 32/36 verwenden jeweils zwei Phasen, absolute Completion 616 und Lesen vor dem Peripherieereignis bei Gleichzeitigkeit. Insgesamt sind es **32 Fälle: 16 Baseline- und 16 Kandidatenfälle**.

Die vollständigen Messwerte und Eingabebindungen stehen hier:

| DOR-Offset | Baseline #1817 | Kandidat #1821 |
|---|---|---|
| 0 | [Bericht](rx-timing-sensitivity-1817-detector0.json) | [Bericht](rx-timing-sensitivity-1821-detector0.json) |
| 32 | [Bericht](rx-timing-sensitivity-1817-detector32.json) | [Bericht](rx-timing-sensitivity-1821-detector32.json) |
| 36 | [Bericht](rx-timing-sensitivity-1817-detector36.json) | [Bericht](rx-timing-sensitivity-1821-detector36.json) |

**Aussagegrenze:** Der Baselineverlust hängt am deklarierten Startdetektor-Zeitpunkt. Er ist ein reproduzierbarer Ereignismodell-Gegenbeleg, kein CPU-genau nachgewiesener Hardwareverlustpfad. Die 16 verlustfreien Kandidatenfälle belegen diese endlichen Fixtures unter ihren Annahmen; sie begründen keine allgemeine UART-, IRQ-, Foreground- oder Sicherheitsfreigabe.
