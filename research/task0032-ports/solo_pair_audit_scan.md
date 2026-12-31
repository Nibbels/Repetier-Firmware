# Solo X44 · Welche Messpunkte wählt der Z-Offset-Scan?

## Vergleich auf Arduino #3000 und Native #1436

Am 31.12.2026 bestätigten die beiden X44-Programme aus
[`c48c392c`](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/ScanSettings.cpp)
die unten aufgeführten Ergebnisse. Die [Wiederholung](solo_pair_audit_scan_3000.py)
bindet den ursprünglichen Prüfer über SHA-256 und verwendet die
[Archiv-, ELF- und HEX-Prüfsummen des Watchdog-Vergleichs](solo_pair_audit_watchdog_3000.py).
Sie führt die AVR-Befehle beider Programme aus. Alle 65.540 Uhreingaben,
1.481 Einstellungen und 6.400 Positionsentscheidungen je Bild stimmen
in Ergebnis und Taktzahl zwischen den beiden Bauwegen überein. Je
Bild wurden alle 16 geänderten Operanden erkannt. Vertauschte Archive,
zweimal #3000 oder #2995 anstelle von #3000 wurden vor dem ersten
Messlauf abgewiesen.

Mit PyPy 3.11.13 und aktiven Assertions ab `research/task0032-ports`
die [Originalarchive](https://github.com/Nibbels/Repetier-Firmware/blob/e69dfc13c2354570f3b2fe022f62970307a5a7b0/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
in der Reihenfolge Arduino, Native übergeben.

```sh
python3 -B solo_pair_audit_scan_3000.py "$out/3000.zip" "$out/1436.zip"
```

Die unten genannten Grenzen gelten auch für diesen Vergleich. Die
Prüfung endet vor dem Speichern der Einstellungen und der Achsfahrt.

## Früherer Vergleich auf Arduino #2997 und Native #1433

**Arduino #2997 und Native #1433 wählen auf allen 16 geprüften Geometrien dieselben Messpunkte oder denselben Abbruch.** In 2.304 Wiederholungen pro Bild bleibt der gewählte Stützpunkt trotz geändertem Uhrwert erhalten. Der [AVR-Prüfer](solo_pair_audit_scan.py) ergänzt den Hosttest `task0039-scan-random` um die tatsächlich gelinkten Aufrufer in beiden X44-Programmen von `22defc36`.

| Prüfung je Bild | Ergebnis |
|---|---|
| 65.540 Aufrufe von `fromMillis` | Alle 65.536 Ausgabepaare erreicht und vier Randaufrufe geprüft |
| 1.481 Einstellungen | 1.336 richtige Schreibaufträge für X, Y oder beide, 19 ungültige Zahlenwerte und 126 Fälle ohne zulässigen Stützpunkt auf einer angeforderten Achse |
| 4.096 erste Positionsentscheidungen | 2.304 korrekte XY-Ziele und 1.792 Abbrüche mit `MeshDimensions` vor der Bewegung |
| 2.304 erneute Entscheidungen | Jeweils dieselben beiden Stützpunktindizes, zulässige Position und kleinere der beiden Referenzfahrtgeschwindigkeiten |
| 16 Gegenproben | Alle Änderungen an einzelnen Operanden erkannt |

## Unabhängige Kontrolle

Für jedes gewünschte Paar von X- und Y-Bytes konstruiert der Prüfer einen passenden 32-Bit-Uhrwert. Er verschränkt deren Bits und variiert dabei das obere Zeitwort. Dazu kommen 0, 65.535, 65.536 und 4.294.967.295. Der direkte Funktionsaufruf dauert im Modell stets 105 Takte einschließlich Rückkehr. Geprüft sind sämtliche Ausgabepaare, eine Auswahl der 32-Bit-Eingaben und die Aufrufe im jeweiligen Programmteil.

Für jede Achse bildet der Prüfer aus den signierten Format-10-Koordinaten eine Menge zulässiger Stützen. Beim Solo gelten mindestens 15 mm für X und 30 mm für Y sowie 5 mm Abstand zum oberen Achsende. Die erwarteten Positionen entstehen durch explizites Aufzählen der Millimeter im Abstand von höchstens zwei Millimetern um die gewählte Stütze und ihren zulässigen Nachbarn. Vorrang hat die nächste Stütze, dann die vorige. Bis 36 mm Abstand ist der Nachbar zulässig. Der Prüfer schneidet die Menge an der ersten und letzten gültigen Stütze ab und zählt Überlappungen einmal. Er prüft unter anderem 36 und 37 mm Abstand, ungleichmäßige und überlappende Bereiche, Randlagen, einzelne Stützen, gebrochene und übergroße Achslängen, fehlende Stützen, negative, doppelte und fallende Koordinaten.

- Bei den Einstellungen beginnt die Ausführung mit bereits dekodierten X- und Y-Feldern bei 0xc1f4. Sie prüft Eingaben einschließlich negativer Null, Bruchteilen, der Grenze bei 256 und nicht endlichen Werten. Bei zulässigen Angaben kontrolliert der Prüfer vor `persist` bei 0xd090 die Anzahl, Adressen 0x0a03 und 0x0a04, Bytebreiten und Werte der vorgesehenen Änderungen. Er prüft bei Ablehnung den jeweils erreichten Fehlerzweig.
- Für die Position beginnt die Ausführung im Scanablauf bei 0x257a2 mit dem Aufruf von `millis`. Jede Geometrie durchläuft 256 Kombinationen, dabei auf beiden Achsen jedes Byte einmal. Der Prüfer kontrolliert die an `moveXY` bei 0x25844 übergebenen Werte oder den in der Sitzung gespeicherten Abbruchgrund 8. Nur die beiden Indizes dürfen bei Erfolg in den Einstellungen landen. Für die Wiederholung erhält das Modell diese Indizes und komplementäre Auswahlbytes.
- Zu den Gegenproben gehören Änderungen an der Uhrverknüpfung, einer EEPROM-Adresse, der Übernahme der X- und Y-Werte, den Rändern, beiden Nachbargrenzen, der Zeilenbreite der Matrix und dem Abbruchgrund. Jede unveränderte Eingabe muss zuerst bestehen.

## Wiederholung und Grenzen

Mit den [originalen Archiven](solo_pair_audit.md), aktiven Assertions und dem im Forschungsbaum vorhandenen AVR-Interpreter. Geprüft unter PyPy 3.11. Der Prüfer bindet die Archive, ELF, HEX, Symbole, die Befehlsbytes im Listing ab dem Startcode und die eingesetzten Interpreter an die geprüften Eingaben.

```sh
python3 -B "$R/solo_pair_audit_scan.py" 2997.zip 1433.zip
```

Die beiden Einstiege werden getrennt mit vorbereitetem RAM ausgeführt. Auch fehlerhafte Geometrien erhalten bewusst den Status eines geladenen Profils. Das sagt nichts über die Erreichbarkeit solcher Zustände über den Profillader aus. Parsing, EEPROM-Schreibvorgang, reale Bewegung und Druckmessung liegen außerhalb der untersuchten Abschnitte. Ohne Unterbrechungen oder Hardware. Die paarweise gleichen Taktzahlen dieser Abschnitte liefern keine allgemeine Zeitgrenze. `releaseProof=False`.
