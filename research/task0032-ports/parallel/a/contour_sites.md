# X44 · Beobachtungsstellen bei geändertem StepExecutor

[Die Vorprüfung](contour_sites.py) ordnet die zusätzlichen Beobachter
des [Konturmodells](../../joint/solo_native_contours.py) am verknüpften
Bild neu zu. Sie verändert weder die früheren Pins noch die Firmware.
Die Eingaben sind ZIP #2992, ZIP #1436, `avr-objdump`, ZIP #3000,
danach wahlweise weitere Bilder. Ein Paar beginnt mit dem Arduino-ZIP
einschließlich IRQ-Bericht, gefolgt vom Native-ZIP desselben Commits.
Ein einzelnes extrahiertes Board-Verzeichnis dient nur der Diagnose.

## Befund am lokalen Probeaufbau

Die folgende Zuordnung gilt für den lokalen Zwischenstand mit
ELF-SHA-256 `bb90bfa85c2b983a5dda153a61bdf793168cf008658e2f97c3c783001469bc96`.
Die übrigen alten CI-Berichte im entpackten Verzeichnis werden nicht
verwendet. Der Prüfer leitet Symboltabelle, Maschinenbefehle und HEX
mit den drei an #1436 gebundenen AVR-Werkzeugen erneut aus der ELF ab.

| Stelle | #3000 | #1436 | Probe |
|---|---|---|---|
| Konstruktor | 0x3b2ec | 0x3b2ec | 0x3b286 |
| Zwischensprung | 0x39e | 0x282 | 0x1ce |
| Erste E-Buchung, PC nach dem Schreiben | 0x2d454 | 0x2d454 | 0x2d454 |
| Zweite E-Buchung, PC nach dem Schreiben | 0x2d4f4 | 0x2d4f4 | 0x2d4f8 |
| Queue-Rückgabe | 0x28484 | 0x28484 | 0x28484 |
| RX-Status und Daten | 0x29f80, 0x29f84 | gleich | gleich |
| Temperatur und Freigabe | 0x2b740, 0xe3de, 0xe438 | gleich | gleich |

Ein einheitlicher Versatz wäre falsch. Bei der zweiten E-Buchung folgt
auf das Lesen von TIMSK0 jetzt SBRC mit einem Sprung vor und einem nach
dem Aufruf. Beide Sprünge erreichen denselben Code. Der Beobachter
verwendet den PC nach dem Speichern der E-Schuld. Die neue Adresse ist
der Beginn des TIMSK0-Lesens. Für die Masken- und Laufzeitprüfung ist
die tatsächliche neue Aufrufstelle gesondert zu berücksichtigen.

Die 202 SRAM-Objekte stimmen nach eindeutiger Zuordnung nach Namen,
Ort und Größe überein. 70 Namen haben eine andere numerische
`.lto_priv.`-Endung. Die beiden Startbeobachter für UIDisplay und die
Schleife mit `serviceTransportFailure()` verwenden ebenfalls nur
eindeutig zugeordnete Compilerklone. Das Programm führt weiterhin die
ursprünglichen Befehle aus. Alle fünf Timer1-Tore behalten im Versuch
die erwartete Struktur. Für jedes der drei Bilder werden fünf
Änderungen an RX, Queue, E-Freigabe, Heizsperre und Konstruktor nach
dem Dateiabgleich verworfen.

## Neue Aufnahmen

[Der Aufnahmehelfer](contour_capture.py) verwendet Linux und PyPy
3.11 mit aktiven Assertions. In dieser Reihenfolge benötigt er den
historischen Checkout 35798809 für die EEPROM-Vorbereitung,
ZIP #2992, ZIP #1436 für Bootloader und Werkzeuge, `avr-objdump`,
den aktuellen Arduino-Bericht als vollständiges ZIP, das zu messende
Bild als vollständiges ZIP, einen neuen Ausgabeordner und die
gewünschten Profile. Für ein extrahiertes Probeverzeichnis dient
#3000 nur der Strukturprüfung der Timer1-Tore. Solche Ergebnisse
tragen die Kennzeichnung `pilot`.

Der Modus `boot` prüft die Übergabe aus dem Bootloader, die
Wiederherstellung und die Vorbereitung der Eingaben bis vor den
Start der Kontur. Auf dem lokalen Probebild erfolgten die Bestätigung
an Stelle 3 und 352 Schreibvorgänge beim simulierten Wiederherstellen.
Das ist keine Fahrt. Die Namen `steady`, `pause`, `aligned`, `fault`,
`ack` und `gap` wählen die aufeinanderfolgenden Fahrten aus. Der
Verzweigungspunkt bleibt dasselbe Ereignis vor N15. Seine Zeit wird
neu aufgezeichnet. `capture.json` enthält die beobachteten Prüfsummen.
Die Spuren und Protokolle bleiben außerhalb von Git.

Erst die Auswertung beider Bauwege, die erneute Kontrolle der Zeit-
und E-Bilanzen sowie der Vergleich der Eingaben können neue Pins
begründen. Das Übertragen der Beobachtungsstellen begründet weder
die früheren absoluten Zeitpunkte noch die Timer0-Schranken auf
einem neuen Bild. `releaseProof=False`.
