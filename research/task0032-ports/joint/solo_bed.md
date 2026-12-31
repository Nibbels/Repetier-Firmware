# X44 Solo #2995 mit Hotend und freigegebenem Bett

Der optionale AVR-Versuch prüft, welche Bedingungen des
[vorbereiteten Empfangsfalls](wait_powered.md) der unveränderte
Anwendungscode selbst erreicht. Start, Referenzfahrt, ADC, Mesh und
Extrusion folgen dem [Druckversuch](../solo_endpoint_print.md). Die
Anwendung startet aus dem Modell des Bootloader-Übergangs. Die
CPU erhält keine vorbereiteten Regler-, Bewegungs- oder UART-Zustände.

## Eingänge und Grenzen

* Der Ausgangspunkt ist die [synthetische PID-Bank](wait_observe.md).
  Der archivierte Helfer `commissionBed` setzt ausschließlich in einer
  RAM-Kopie das zuvor unbestätigte Bettlimit auf den Testwert 120.
  Der Adapter erlaubt Änderungen nur an BedSafety und Admin.
  Vor dem Start werden alle 21 Blockprüfsummen, die Gesamtprüfsumme
  und der SHA-256 der kompletten Bank geprüft. Kein EEPROM-Abbild
  wird gespeichert. Dieser Wert ist keine Empfehlung für ein Gerät.
* X5 und der Betteingang haben konstante Modellwerte. Die Firmware
  meldet 190,0 und 23,0 °C. Die erhöhte Hotend-Temperatur ermöglicht
  den kurzen Extrusionsweg ohne Aufheizmodell. Der Versuch prüft
  weder den realen Temperaturverlauf noch elektrische Lasten.
* Der Adapter erweitert den bisherigen Timer3-Vergleich A um B.
  Er protokolliert die tatsächlich geschriebenen Vergleichswerte,
  die Interruptfreigaben und die Flanken an X4 und X10. Für eine
  steigende Flanke müssen Ausgang, Freigabe und PWM-Interrupt
  zusammenpassen. Bei Fristablauf oder unmodelliertem Timerfall
  bricht der Versuch ab. X39 bleibt gesperrt.
* Ein synthetischer ASCII-Sender liefert fünf kurze Blöcke mit
  nominell 250 kBaud. Die Blöcke werden nach der Abarbeitung des
  Vorgängers und der kurzen Schleifenpause des Ausgangsversuchs
  eingeplant. Vor dem Druck kommen 500 ms Leerlauf hinzu, vor der
  Positionsabfrage 250 ms. Die erste Temperaturabfrage folgt so
  auf mehrere Regeltakte. Weitere Abfragen innerhalb einer Sekunde
  unterdrückt `Commands::printTemperatures` in diesem Stand.

## Ergebnis

Nach `G28`, `M104 S210` und `M140 S60` gibt `M105` die Zeile mit
`T:190.0 /210 @:250 B:23.0 /60 B@:255` aus. Die Regler rufen in elf
Durchgängen jeweils beide Kanäle auf. Beide Freigaben sind gesetzt und
beide Modellpins gleichzeitig HIGH für insgesamt 15 797 999 CPU-Takte,
rund 987 ms. Das ist die Summe der überlappenden PWM-Intervalle.

| Lesungen aus UDR0 | Byte | höchstes Alter in Takten | bei 16 MHz |
| --- | ---: | ---: | ---: |
| Gesamter Auftrag | 90 | 658 | 41,125 µs |
| Davon beide Freigaben und beide Ausgänge HIGH | 67 | 380 | 23,75 µs |
| Davon zwischen erstem und letztem E-Impuls | 15 | 208 | 13 µs |

Das Alter läuft vom Ende des UART-Bytes bis zum abgeschlossenen
Registerzugriff. Alle Byte stimmen in Reihenfolge und Inhalt überein.
Die Firmware bestätigt elf Befehle. Während der kurzen X/E-Bewegung
kommt der Block `M114`, `M400`, `M114` an. Die erste Abfrage meldet
X 3,22 mm. Nach `M400` stehen X 12,00, Y 0,00, Z 0,20 und E 0,50 mm
in der Antwort. Am Ende sind die Warteschlangen leer, die Freigaben
zurückgenommen und beide Ausgänge LOW.

### Einordnung für H2

Bei allen elf Regleraufrufen und allen 22 positiven Heizaufrufen
am `cli` bei `0xe438` ist der Software-Sendering leer. Zehnmal ist
der Bewegungszähler null. Zweimal ist der Timer0A-Interrupt für E
freigegeben, jeweils bei einer Bewegungszeile. Ab dem ersten Byte
des Heizauftrags liegen 50 TX-Interrupts innerhalb von Timer1.
Keiner unterbricht bei `0xec26`. Die gemeinsame Heizfreigabe
ist damit im vollständigen Ablauf erreichbar. Die für den vorbereiteten
Verlust nötige Kombination trat in diesem Auftrag nicht auf.

Das ist eine einzelne Taktlage mit kurzen ASCII-Blöcken. Die
konservative Modellgrenze von 1280 Takten wurde eingehalten.
Über die Verteilung anderer Ankunftszeiten, einen laufenden
Repetier-Server oder reale Hardware lässt sich daraus keine
Fehlerrate ableiten.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie beim [Startversuch](wait_observe.md). Der Ausgabepfad
liegt außerhalb des Repositorys. Der Prüfer liest ausschließlich
die aufgezeichnete JSON-Datei.

```sh
set -eu
mkdir "$out"
python3 -B solo_endpoint_audit.py prepare "$ARDUINO" "$out/app"
python3 -B -m joint.solo_bed "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/bed.json"
python3 -B -m joint.solo_bed_check "$out/bed.json"
```
