# Solo X44 · Druckmessung beim Speichern des BedMesh-Offsets

**Alle 16 Läufe veröffentlichen genau einmal den frischen Messwert −1.234.** Das erste Statusbit kann noch „beschäftigt“ oder schon „bereit“ anzeigen. Die bereits empfangenen Datenbytes 0x7f und 0xff sind in beiden Fällen alt. Der Wert 32.767 gelangt in keinem Lauf in die Historie. Die zusätzliche Abfrage verzögert die Veröffentlichung um 103.212 bis 115.224 CPU-Takte, rund 6,45 bis 7,20 ms bei 16 MHz.

## Eingaben und Abgrenzung

Der [historische Vergleich aus #294](https://github.com/Nibbels/Repetier-Firmware/blob/253f7106582f4c07f80f3b62494f94f5bed87aa6/tools/task0032/mesh_live_linked.py) betrifft bei +146 Takten einen damaligen RF1000. Der [übernommene Hosttest](solo_build_consumers.md) deckt den isolierten Fall ab. Für das aktuelle RF2000-X44 verwendet der [Nachlauf](solo_mesh_status.py) das AVR-Programm, die Geräte- und Interruptmodelle sowie die vier Eingaben mit 63 Byte Sendekredit aus [Arduino #2997](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912577). Die Steuerung startet im vorbereiteten warmen Zustand mit Heizsollwert null und ausgeschaltetem Profil. Ein Tastendruck ändert den Offset um 5 µm während der Bewegung.

Die reguläre Fertigmeldung bei Takt 2.080.000 fällt hier in keines der acht untersuchten ersten Statusbits. Für jeden Zusatzlauf wird **vor Beginn** die externe Wandlung auf 146 Takte nach Beginn des ausgewählten Statusbytes festgelegt. Ein SCL-Takt umfasst 160 CPU-Takte. Der [Vergleich](solo_mesh_publish.py) prüft den Beginn gegen das archivierte Byte derselben globalen Transaktionsnummer. Die beiden Antworten starten mit identischer Eingabe, jeweils eigener Sensor-, EEPROM-, TX- und RX-Instanz. Jeder Zweig durchläuft die reguläre Prüfung auf gleichzeitige TX-Sendeende- und Schreibereignisse. Keine solche Gleichzeitigkeit und keine gleichzeitige TWCR-Lesung trat auf. Die Firmware und deren RAM werden für die Antwortwahl nicht verändert.

| Host bei 63 Byte Kredit | Statusabfrage | Statusbeginn | Veröffentlichung bei beschäftigt | Bei bereit | Differenz |
|---|---:|---:|---:|---:|---:|
| 20 Befehle ab 85 ms | 1 | 1.976.801 | 2.139.741 | 2.032.831 | 106.910 |
| 24 Befehle ab 85 ms | 1 | 2.008.502 | 2.178.517 | 2.075.305 | 103.212 |
| 20 ab 85 ms, ab Nr. 7 frühestens 100 ms | 1 | 2.007.635 | 2.177.469 | 2.074.130 | 103.339 |
| 20 ab 85,5 ms, ab Nr. 7 frühestens 100 ms | 1 | 2.006.166 | 2.176.141 | 2.072.510 | 103.631 |
| 20 Befehle ab 85 ms | 2 | 2.080.296 | 2.254.965 | 2.139.741 | 115.224 |
| 24 Befehle ab 85 ms | 2 | 2.112.962 | 2.287.640 | 2.178.517 | 109.123 |
| 20 ab 85 ms, ab Nr. 7 frühestens 100 ms | 2 | 2.112.071 | 2.292.331 | 2.177.469 | 114.862 |
| 20 ab 85,5 ms, ab Nr. 7 frühestens 100 ms | 2 | 2.110.784 | 2.290.832 | 2.176.141 | 114.691 |

## Was sich am Programm überprüfen lässt

- Nach der ausgewählten Abfrage sind Historie und Sequenz noch null. Bei „beschäftigt“ folgt eine weitere Statusabfrage. Erst der vollständig beendete Ergebnisrahmen liefert 0xfb, 0x2e und 0x1c aus Wandlung 1. Der Eintrag mit Sequenz 1 erfolgt vor dem nächsten Start bei gesperrten Interrupts.
- Die archivierten RX-, TX- und Speicherprotokolle stimmen für jede Variante vollständig mit dem zugehörigen Ausgangslauf überein. Das EEPROM-Modell übernimmt alle 18 Headerbytes 80.000 Takte nach dem STOP. Die Firmware liest sie vor allen 14 Schreibzugriffen auf den Offset im RAM vollständig zurück. Während des Speicherns werden 26 oder 60 UART-Bytes gelesen. Die größte beobachtete Zeit bis zur UDR-Lesung beträgt 815 Takte.
- Die ersten 200 Eingabebytes der 24 Befehle stimmen einschließlich Sendezeiten mit der kürzeren Folge überein. Im ersten DMS-Transfer verarbeitet das Hauptprogramm mindestens eines der 40 zusätzlichen Bytes. Bei den gestaffelten Eingaben liegen acht bzw. eine UDR-Lesung innerhalb eines laufenden TX-Frames. In allen vier Eingaben überschneiden sich TX und die erste ADS-Transaktion. Die einzelnen ADS-Empfangsbytes selbst überschneiden sich mit keinem TX-Frame.
- Acht Gegenproben verändern einzeln Rahmenzuordnung, Messwert, Zeitpunkt, Herkunft eines alten Bytes, Statusreihenfolge, frühzeitige Sequenz, letzte Bestätigung oder ersten geänderten Offset. Alle werden abgewiesen.

## Wiederholung

`R` bezeichnet dieses Verzeichnis, `CURRENT` den sauberen Git-Stand `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Linux mit CPython 3.12, aktiven Assertions, GNU readelf und vertrauenswürdigen Projektquellen. Das Ausgabeverzeichnis muss neu sein. Die letzte Zahl begrenzt die parallelen Prozesse.

```sh
export PYTHONPATH="$CURRENT/research/task0044-lookahead${PYTHONPATH:+:$PYTHONPATH}"
python3 -B "$R/solo_mesh_status.py" "$CURRENT" 2997.zip mesh-status 4
python3 -B "$R/solo_mesh_publish.py" 2997.zip mesh-status
```

Der X44-Vergleich deckt die Veröffentlichung in diesen Eingaben ab. Die frühere RF1000-Konstellation mit zwei TX-Reihenfolgen in nur einem Zweig bleibt eine gesonderte Referenz. Keine Übertragung auf andere Programme, beliebige Zeitlagen, reale Sensoren oder Hardware. `releaseProof=False`.
