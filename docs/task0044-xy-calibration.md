# Task0044 · Gemeinsame XY-Kalibrierung

## Handover 0032

[PR #269](https://github.com/Nibbels/Repetier-Firmware/pull/269) enthält nach dem Dokuabgleich auch die [Firmwareänderung mit Tests](https://github.com/Nibbels/Repetier-Firmware/commit/b94d0cb8c9ea595f1ec029d5238805c201c9d083). Bitte den gesamten PR als Firmwareänderung prüfen. Basis ist `4ef6c1de` nach PR #267. Der Planer, Advance, der Diagnosecode und das externe Speicherformat bleiben unverändert.

- **Speicher.** Der Geometrieblock hat jetzt 21 statt 25 Nutzbytes. Die vier ehemaligen Y-Bytes und ihre Nullprüfung entfallen. Am Ende des 32-Byte-Slots sind acht Bytes zusammenhängend frei. [Speicherkarte und Hostadressen](eeprom-zones.md#shared-xy-calibration)
- **Host.** XY bleibt auf P2083. Der XY-Mikroschrittmodus liegt intern auf 0x0827. M206 kann darauf mit keinem Typ schreiben. Z-Schritte/mm und die drei Verfahrwege liegen auf P2088, P2092, P2096 und P2100. M205 neu einlesen und gespeicherte Hostskripte mit den alten Adressen prüfen.
- **Erster Start.** Jeder 25-Byte-Block führt wegen der Länge zur Wiederherstellung, auch mit gültiger Prüfsumme und Y-Reserve null aus PR #267. Bei sonst intakten Blöcken werden nur XY- und Z-Auflösung, drei Verfahrwege und XY-Mikroschrittmodus auf Werkseinstellungen gesetzt. Die Firmware entwertet die Mesh-Profile. Meldung bestätigen, Geometrie prüfen und vor erneuter Kompensation neu scannen. Die untere Community-Bank bleibt unberührt.
- **Geprüft.** [Speicherreplay](../tests/eeprom-zone-defaults.cpp) mit gleichen und verschiedenen früheren XY-Werten und mit nullgesetzter Reserve, je vier Standard- und vier Temperaturprofile. Das Replay prüft die isolierte Wiederherstellung, den Aufruf der Mesh-Entwertung, den Erhalt der Bettgrenze und Lichtpräferenz, acht unberührte Randbytes und den zweiten Start nach Bestätigung. [Hostreplay](../tests/eeprom-protocol.py) auf allen vier Profilen einschließlich Schreibtests an den neuen Adressen. [Mesh](../tests/task0032-mesh-calibration.py) und [Mikroschritte](../tests/task0032-tool-motion.cpp) lokal bestanden.
- **Integration.** Die drei PR-Prüfungen und den Vergleich der vier Firmwarebilder auf dem aktuellen Mischstand prüfen. Bei einer Überschneidung mit PR #268 dessen G1-Tests und die neuen Speicherprüfungen erhalten. Nach Übernahme die Pflichtläufe am exakten Main-Commit auswerten. Keine Druckererprobung erfolgt.

## Stand von PR #267 vor der Verkürzung

Gibt es nach Host-Änderung, Neustart oder Wechsel der Mikroschritte einen erreichbaren Zustand mit verschiedenen X- und Y-Auflösungen? Alle regulären Pfade sollen beide Achsen aus einem einzigen Wert versorgen. Eine unzulässige Änderung darf weder Treiber umstellen noch ein Mesh entwerten.

Die Zusammenlegung begann mit [769e21e8](https://github.com/Nibbels/Repetier-Firmware/commit/769e21e8c3b17764fa4e78c40838d8833a4203c8). Auf der Basis [77348b4e](https://github.com/Nibbels/Repetier-Firmware/commit/77348b4e93d1e8fd46a2ba9f1ceb4d8b45f5e89a) scheiterte die neue Prüfung, weil 0x0827 als schreibbarer Y-Wert erreichbar war. PR #267 sperrte den alten Hosteintrag und hinterlegte vier Nullbytes. Es gibt keinen Übernahmepfad für die getrennten Werte.

Der [ausgewählte Stand 70077580](https://github.com/Nibbels/Repetier-Firmware/commit/70077580c4521982bff7a8ace41b3c06533e9ea4) prüft beim Wechsel des XY-Modus beide aktiven Verfahrwege. Die vollständige Blockprüfung erfasst die gespeicherten Wege und die zulässigen Beschleunigungen. Beide Prüfungen verwenden denselben binären Wert. Die beiden Einträge im Achsenarray bleiben für schnelle indizierte Lesezugriffe erhalten. Der einzige XY-Schreibzugriff setzt beide zusammen.

## Lokale Prüfungen

- [Hostprotokoll](../tests/eeprom-protocol.py) auf vier Profilen mit unveränderter Rückmeldung, ungültiger alter Adresse, Leerlauf- und Heizbedingungen sowie einer Überschreitung allein durch den gespeicherten Y-Weg.
- [Speicher und Start](../tests/eeprom-storage.py) mit vier Standardprofilen und vier Temperaturvarianten. Frühere gleiche und verschiedene Auflösungen mit gültiger Prüfsumme lösen allein die Geometriewiederherstellung aus. Der Test beobachtet den Aufruf der Mesh-Entwertung, prüft den Erhalt der Lichtpräferenz und der Bettgrenze und wiederholt den Start nach Quittierung. Die tatsächliche Veröffentlichung verwendet die Setter aus Printer.h.
- [Werkzeug- und Achswechsel](../tests/task0032-tool-motion.py) mit 322 ausgeführten Fällen und 46 ausdrücklich nicht vorhandenen Werkzeugfällen. Zusätzliche Gegenproben isolieren den aktiven Y-Verfahrweg und eine erst nach Skalierung unzulässige Beschleunigung. Die [Mesh-Prüfung](../tests/task0032-mesh-calibration.py) prüft den externen Speicher einschließlich Fehlerfällen.
- Werkswerte, Jerk, Homing-Abstand, Hostmeldungen, Pause und SenseOffset sowie die 0044-Prüfungen für Advance, Sehnen, Nachschub, Raster, Freigabe und Queue-Tiefen 24/32/40/48 bestanden. Die künstlich ungleichen Skalen im unabhängigen Bewegungsprüfstand bleiben als Grenztests erhalten.

## Lokale AVR-Messung

Die nativen Builds mit AVR GCC 7.3.0 vergleichen 77348b4e und den inhaltsgleichen Git-Baum von 70077580 (`c90a6e055f6164807de9fda716db48aceed25c96`). Die Flashzahlen enthalten jeweils 256 Byte Recovery-Padding. Der Spielraum berücksichtigt zusätzlich die zweite Reserve von 256 Byte bis zum Bootloader.

| Board | Basis in Byte | Jetzt in Byte | Differenz | Spielraum | Statisches SRAM |
|---|---:|---:|---:|---:|---:|
| RF1000 | 245710 | 245400 | −310 | 8296 | 5457 |
| RF2000 | 252872 | 252912 | +40 | 784 | 5600 |
| RF2000v2 | 252832 | 252872 | +40 | 824 | 5620 |
| RF2000-X44 | 248202 | 247892 | −310 | 5804 | 5466 |

Statisches SRAM unverändert. Alle vier gelinkten Kandidaten bestanden die Recovery-Prüfungen mit je 36 Bootfällen. Die hergeleiteten Grenzen der Heizfreigabe blieben gleich. Eine verworfene Schleifenvariante lag auf RF2000 nur zwei Byte über der Basis, scheiterte aber an einem vierten WDR-Fund im gelinkten Bild. Die Prüfung blieb unverändert. Die vorliegende Messung deckt weder die gesamte Interruptlast noch die Stackreserve oder einen Geräteversuch ab. Die gemeinsame Abnahme bleibt bei 0032/0039.

## Zusammenhang mit der Diagonale

Für einen ebenen Zug mit den Schrittzahlen x und y sowie der gemeinsamen Auflösung s beträgt die Strecke pro Primärschritt bei XY-Führung `sqrt(x²+y²) / (s · max(|x|, |y|))`. Beim Vergleich zweier Muster kürzt sich s heraus. Beim Wechsel der Mikroschritte können andere Muster entstehen. Die [versuchsweise Zeitkorrektur](https://github.com/Nibbels/Repetier-Firmware/blob/69ffe6bfce1bfb8ca490057834e2efa687bd38f9/docs/task0044-diagonal.md) ist separat. Dieser Stand ändert weder Ausführung noch Advance oder die Queue mit 40 Plätzen.

## Nachschubtest

Der erste Prüflauf von [PR 267](https://github.com/Nibbels/Repetier-Firmware/pull/267) auf dem Test-Merge `1a7ad067c7ce28d553f24085c299d34b0b7dc87d` für `5ab89d79` stoppte in [#2845](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49039402230) an der Quellbindung von `task0032-refill-arrival.py`. [#1281](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49039402239) lehnte das fehlerhafte Vergleichsarchiv ab. [#1801](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49039402192) bestand.

Von 16 gebundenen Dateien unterscheidet sich allein Printer.cpp. Nach Ersetzen der früheren beiden Makros und des neuen gemeinsamen Makros durch ihre Definitionen sind beide Fassungen bytegleich. Geänderte Kalibrierungen können zu anderen ganzzahligen Bewegungen führen. Für den Nachweis zählen jeweils die neu vorbereiteten Bewegungen samt ihren tatsächlichen Grenzraten. Die Prüfung bindet die neue Datei und behält die bisherigen Grenzen. Lokal bestanden 168 Bewegungsfolgen, jeweils 21.504 Teilfenster und Abbruchpräfixe sowie drei Gegenproben. Die Firmware blieb seit 70077580 unverändert.
