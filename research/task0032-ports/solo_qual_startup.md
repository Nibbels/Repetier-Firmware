# Solo X44 · Frühe Temperaturprüfung und letzte Kraftmessung

**Die 17 Lesestellen in `senseThermalReady` sind vor der Initialisierung von `Extruder::current` unerreichbar.** Für die Zeit danach waren sie bereits in der [Prüfung der statischen Ziele](solo_qual_offset.md) enthalten. Vier weitere Leseadressen in `StrainGauge::latest` liegen in lokalen Bytes der Aufrufer. Nur diese vier kommen zur Gesamtzahl der geprüften Befehlsadressen hinzu.

## Warum der EEPROM-Aufruf beim Start sofort zurückkehrt

Der [Prüfer](solo_qual_startup.py) untersucht beide vollständigen Archive Arduino #2997 und Native #1433. Er verfolgt ab main alle Verzweigungen und Aufrufe bis einschließlich der Zuweisung bei 0x35e8a. Der erste Lauf erreicht 13.606 Befehlsadressen. Dazu gehören die 17 fraglichen Leseadressen, aber keine Ausführung des einzigen direkten Schreibbefehls bei 0x36276 für `runtimeServicesReady`.

Die Startschleife ab 0x50be löscht das Byte bei 0x0870 zusammen mit dem übrigen BSS. Das Kopieren der initialisierten Daten endet vor 0x04a8. Über die je nach Bauweg unterschiedliche Sprungadresse erreicht die Startfolge denselben Konstruktor bei 0x3b2ec. Dessen Ablagen lassen das Byte unverändert. Die direkten Schreibstellen der Interrupts treffen 0x0870 ebenfalls nicht. Bei den [indirekten IRQ-Zielen](solo_irq_objects.md) beginnt insbesondere die ADC-Gruppe erst bei 0x0871.

Damit liefert das Lesen bei 0x1f5e2 bis zur Initialisierung des Extruderzeigers immer null. Nach dem Test bei 0x1f5e6 führt BREQ bei 0x1f5e8 direkt zum RET bei 0x1f614. Der zweite Lauf schränkt allein diese Verzweigung ein. Er erreicht 2.685 Befehlsadressen einschließlich der Zuweisung des Extruderzeigers. Weder der Aufrufpfad über 0x9034 noch das Lesen dieses Zeigers bei 0x27b9c ist erreichbar.

## Wohin die letzte Kraftmessung kopiert wird

Die vier Befehle 0x1eee8 bis 0x1eeee lesen die ersten vier Bytes der gerade kopierten Messung. Der [Rückwärtslauf über Argumentregister](solo_qual_report.md) prüft alle sechs Aufrufstellen einschließlich der Weitergabe durch `latestForScan` mit drei eigenen Aufrufern. Die folgenden fünf lokalen Rahmen enthalten jeweils die vollständigen zwölf Bytes ab Position eins.

| Rückschreiben des Stackpointers | Reservierte Bytes |
|---|---:|
| 0x9066 | 40 |
| 0x1cad2 | 40 |
| 0x24836 | 115 |
| 0x2ef70 | 12 |
| 0x31df8 | 12 |

Der Ringindex bei 0x0422 startet im Datensegment bei null. Seine einzige direkte Aktualisierung bei 0x955e setzt den Wert nach acht auf null zurück. Die Auswahl der letzten Messung rechnet bei null mit dem vorherigen Platz acht. Für alle neun Positionen bleiben die zwölf Quellbytes zwischen 0x03a4 und 0x040f einschließlich.

## Umfang und Gegenproben

Es gelten weiterhin intakte Speicherobjekte, keine fremden indirekten Änderungen an den untersuchten Feldern sowie die [Bedingungen für Stack und Register](solo_qual_frame.md). Der Prüfer grenzt die Zugriffe ein. Der Inhalt und das Alter der Messung sowie die gemeinsamen Zeitgrenzen bleiben separat zu prüfen. `releaseProof=False`.

Je acht Gegenproben verändern nach der Bildprüfung die Löschschleife, ein Konstruktorziel, den gelesenen Status, die Verzweigung, die Ringgrenze, die Kopierlänge, die Rahmenbreite oder das Registerpaar des Ziels. Beide Bauwege weisen alle Änderungen ab. Mit Python ab 3.11 und aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_startup.py 2997.zip 1433.zip
```
