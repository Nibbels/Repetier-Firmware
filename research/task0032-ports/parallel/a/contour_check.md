# X44 · Auswertung der sechs V1-Verläufe nach der ECMP-Änderung

[Der Auswerter](contour_check.py) prüft den Programmaufbau mit
ECMP nur für Druckbahnen und der Schichtkorrektur bei einem
Wiedervorschub ohne XY-Bewegung während eines Z-Hops.
Die [Aufnahmen](contour_capture.py)
beider Bauwege dürfen in Unterordnern nach Profilen gruppiert sein.
Pro Bauweg darf jedes Profil nur einmal vorkommen. Ein fertiges
Profil kann bereits mit seiner eigenen `*.capture.json` geprüft
werden. Die abschließende `capture.json` muss dann dieselben Pins
und denselben Verzweigungspunkt enthalten. Eine Teilmenge
trägt `complete False`. Auch ein vollständiger Vergleich der sechs
Fahrten ist ein Befund für diese Eingaben.

## Wiederholen

CPython ab 3.11 mit aktiven Assertions. `REV` ist der getestete
Commit, `SHA_A` und `SHA_N` sind die vorab bestätigten SHA-256 der
originalen Arduino- und Native-Archive. Dieselbe Zuordnung müssen
die beiden CI-Berichte und der Verweis des Native-Berichts auf
das Arduino-ZIP ergeben. Archive mit fehlgeschlagenen Prüfungen
werden abgewiesen.

```sh
python3 -B contour_check.py --pins "$REV" "$SHA_A" "$SHA_N" \
  "$ARDUINO" "$NATIVE" "$AUFNAHMEN_A" "$AUFNAHMEN_N"
```

Ohne Profilauswahl werden alle sechs Profile ausgewertet. Einzelne
Namen am Ende begrenzen den Vergleich. Die Option `--dense` prüft
die Fenster zusätzlich über eine Zelle pro CPU-Takt mit NumPy.
Ohne Eingaben laufen nur die CPU- und ECMP-Gegenproben. Bei
`--old` entfallen die Pins und die ZIP-Argumente. Dieser Modus
erwartet die alten Namen und unveränderten Prüfsummen von #3000
und #1436.

### Vorabgleich eines lokalen Arduino-Bildes

```sh
python3 -B contour_check.py --pins "$REV" "$SHA_A" "$SHA_N" \
  --pilot "$X44_DIR" "$OBJDUMP" --images "$ARDUINO" "$NATIVE"
```

`--images` beschränkt die Auswertung auf die Programme. Für einen
vollständigen Vergleich entfällt diese Option und die Aufnahmeordner
folgen wie oben. `--pilot` erlaubt ausschließlich auf der Arduino-Seite
Aufnahmen eines lokalen Bildes. Die Werkzeuge werden am Native-Bericht
geprüft. Das lokale ELF muss sein HEX, die Symbolliste und sämtliche
gelisteten Maschinenbefehle reproduzieren. Zwischen lokalem und
qualifiziertem Arduino-Programm werden vollständiges HEX, alle
Flashbytes einschließlich Datum, initialer Datenraum, Symboladressen
und Größen, sämtliche dekodierten Instruktionen, die Beobachter und
die fünf Timer1-Tore mit dem neuen IRQ-Bericht verglichen. Unterschiede
in Debug-Informationen sind möglich. Eine alte Aufnahme mit der
Kennzeichnung `pilot` behält diese Kennzeichnung im Ergebnis.
Native wird aus dem eigenen qualifizierten Archiv tatsächlich gefahren.

Die Strukturprüfung am lokalen Z-Hop-Pilot mit ELF-SHA-256
`dff63d08a51d25c4f616322ef746b878e3ede95bba787fe51f86640cdae01747`
erreichte dieselben Beobachter wie die Startaufnahme. Alle sieben
TX-Schreiborte und die vorgezogene Korrektur des ECMP-Rests wurden
an diesem Bild erneut geprüft. Bei den Kontrollläufen `pause`, `ack`
und `gap` aus #3000 wurden die historischen Prüfsummen und die
Auswertung einzelner Arduino-Spuren kontrolliert. Diese
Kontrollläufe enthalten die beiden neuen Firmwareänderungen noch nicht.

## Was jede Fahrt belegen muss

* Beide Aufnahmen müssen dasselbe Eingabeprofil im AVR-Modell ausführen.
  Die Aufnahmeordner sind den jeweiligen Archiven, ELF-Dateien,
  Flashabbildern, Listings und Beobachtungsstellen zugeordnet. Die
  vollständigen Ergebnis- und Beobachtungsdateien müssen paarweise
  bytegleich sein. Neue Prüfsummen werden im Ergebnis ausgegeben.
* Zu jedem der 225 Befehlsaufrufe und den Zwischenständen werden die
  Koordinaten aus den Flanken nachgeführt. Die Druckfahrt enthält
  64 Ecken und 15 Übergänge über 16 Schichten. M400 liegt auf N229.
  Bis zum Aufruf von N230 M114 müssen die Achsen am geometrischen
  Endpunkt liegen und die E-Ausgabe mit 840 Grund- und zwei
  ECMP-Schritten abgeschlossen sein. Ein über den Vorhalt erklärbarer
  offener Schritt an einer Ecke ist zulässig.
* Die E-Buchung an der zweiten Stelle sieht am neuen Programm bereits
  den um 2²³ verminderten Rest. Am früheren Programm folgte die
  Verminderung auf die Zusatzbuchung. Die Gegenproben vertauschen unter
  anderem diese Reihenfolge. Die Bilanz prüft alle Queue-Rückgaben.
  Jede steigende E-Flanke muss mit ihrer fallenden Flanke innerhalb
  desselben COMPA-Dienstes liegen. Die Rekonstruktion aus dem Port
  prüft Richtung, Freigabe und Pulsbreite.
* Die ersten Eingaben, alle 218 nummerierten Pakete und die jeweiligen
  Wiederholungen werden unabhängig rekonstruiert. Die UDR-Lesung
  erfolgt 33 Takte nach RX-Auswahl und weniger als 1.280 Takte nach
  Byteende. TX-Ring und gesendete Bytes müssen die tatsächlichen
  Bestätigungszeiten ergeben. Die Rechnung für ein erstes geändertes
  Byte bei freiem Empfänger bleibt gesondert. `below1280` bezeichnet
  nur die hinreichende Schranke dieses geänderten ersten Byteendes.
* Beide Heizkanäle werden bis zum expliziten Widerruf geprüft. Aus
  Timer3-Start, erstem Umschlag und den geschriebenen OCR-Werten
  ergibt sich die Zählerphase. Das ursprüngliche Abtastintervall muss
  den Bereich zwischen der Sperre und dem jeweiligen OCR-Zugriff
  schneiden. Die nächste Erneuerung oder die endgültige Abschaltung
  muss vor der Gleichheit liegen. `minToEquality` ist der kleinste
  Abstand beider Kanäle in CPU-Takten. Gegenproben verändern je einen
  Vergleichswert, eine E-Flanke und den Zeitpunkt des ersten
  OCR0B-Schreibens.
* Die Zeitmessung schließt ab Start alle Überläufe, PWM- und ADC-Folgen
  ein. Die Abstände der Interruptauswahl beginnen am tatsächlichen
  Verzweigungspunkt vor N15. Die gleitenden Vordergrundfenster beginnen
  mit N15 und enden vor N230. Das Ergebnis enthält Lage und Zusammensetzung
  der längsten Unterbrechung sowie den kleinsten Vordergrundanteil in
  16.384 Takten. Die frühere Lage des Minimums ist nur im historischen
  Kontrolllauf fest vorgegeben.

Alle Zeitwerte sind CPU-Takte bei 16 MHz. Die sechs Eingaben ersetzen
keinen Nachweis für andere Vorgeschichten oder Timerphasen.
`releaseProof=False`.
