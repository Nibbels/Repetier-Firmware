# Solo X44 · Welche Resetmeldung wird gewählt?

**Für beide Programme ist die Entscheidung zwischen Watchdog, unterbrochener Heizung und regulärem Start für jedes mögliche Vierbytewort geklärt.** Die [Prüfung der Entscheidung](solo_pair_audit_marker.py) beginnt am Lesen des Markers bei 0x36194. Sie ergänzt den [Watchdog-Pfad bis main](solo_pair_audit.md). Die Resetursache ist das von der Anwendung gesicherte Byte. Der Bootloader kann die ursprünglichen Bits davor bereits gelöscht haben.

| Gelesene Eingabe | Verknüpfte Entscheidung |
|---|---|
| WDRF gesetzt oder Marker 0xd39a6c52 | Systemfehler 9, WatchdogReset, anschließend thermischer Stopp |
| WDRF und PORF gelöscht, Marker 0xd39a6c51 | Systemfehler 11, InterruptedHeating, anschließend thermischer Stopp |
| Alle übrigen Eingaben | Keine dieser beiden Fehlermeldungen an dieser Stelle |

In jedem Zweig folgen vier Nullschreibzugriffe auf den Marker. Das setzt bei den beiden Fehlerzweigen eine normale Rückkehr der aufgerufenen Funktionen voraus. Für die Kombination aus ursprünglich gesetztem WDRF und durch den STK500v2 gelöschtem MCUSR entscheidet der vom Recovery-Einstieg geschriebene Marker. Ein anderer Marker als die beiden vollständigen Wörter wird ohne WDRF nicht als Heiznachweis erkannt. Daraus folgt keine Gewähr für unterbrochene Schreibvorgänge oder verlorene RAM-Inhalte.

## Vollständigkeit

Die beiden Vergleiche laufen im Prüfer parallel. Der erste CPI/CPC-Vergleich lässt die vier Eingangsregister unverändert. Der zweite startet mit einem eigenen CPI und darf durch SBCI jeweils das bereits verglichene Byte ändern. Je Vergleich werden Übertrag und fortgesetzte Gleichheit weitergegeben. Der Prüfer führt die tatsächlichen Befehle für jeden möglichen Wert des nächsten Bytes aus. Er verlangt, dass Gleichheit nur bei einem vollständig gleichen Präfix fortbesteht. Ein ungleiches Präfix kann durch höhere Bytes nie wieder gleich werden.

Bei gleichem Zustand summiert der Prüfer die Anzahl der Präfixe und behält einen Vertreter. Nach 3.328 Übergängen verbleiben vier Zustände für insgesamt 2³² Wörter. Die beiden erkannten Wörter haben jeweils Gewicht eins. Die anschließenden Zweige lesen nur das Gleichheitsbit und die Resetbits 0 und 3. Der vollständige Aufrufer wird für jeden Vertreter mit allen 32 Mustern der unteren fünf Resetbits ausgewertet. Das sind 128 lokale Ausführungen pro Bild. Die Gewichtung beschreibt Eingaben, keine Häufigkeiten im Betrieb.

Die Prüfung kontrolliert die Adressen und Reihenfolge der beiden Aufrufe, das Argument in r24, die vier Löschzugriffe und die jeweiligen Symbole. Elf Änderungen je Bauweg an Markeradresse, Vergleichswerten, Auswahl der Resetbits, Fehlercode, Aufrufzielen und Löschziel werden verworfen. Gleichbleibende Eingaben während des Lesens, AVR-ABI mit Nullregister r1 und Rückkehr der beiden Funktionen werden vorausgesetzt. Die Ausführung der Funktionskörper, zeitlicher Verlauf und Hardware sind hier nicht geprüft.

## Wiederholung

Mit aktiven Python-Assertions und denselben beiden Originalarchiven wie beim Startvergleich.

```sh
python3 -B "$R/solo_pair_audit_marker.py" 2997.zip 1433.zip
```
