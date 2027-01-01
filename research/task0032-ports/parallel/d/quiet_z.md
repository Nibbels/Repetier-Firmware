# Erreichbarkeit eines wartenden Z-Schritts nach einer Pause

**Die Z-Zeitbasis 2.507 der [Gegenprobe](early_current.md) ist nach
23 voll angerechneten Perioden von je 3.001 Takten ohne neue Flanke
ausgeschlossen. Nach 39 solchen Perioden kann die Taktbedingung allein
keine Korrektur mehr zurückhalten.** Dafür ist weder die Motorposition
noch eine unveränderte Zielvorgabe nötig.

## Rechnung ab letzter Flanke

Der [Z-Eigentümer](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/ZMotion.cpp#L52-L98)
nutzt die [Vergleichsuhr](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/ComparePhaseClock.h).
Die 16-Bit-Probe nach einer Flanke hinterlässt eine Basis von
mindestens −65.535. Ohne neue Flanke steigt sie bis zur Sättigung
bei 16.777.215 um die Summe S der **gutgeschriebenen** OCR1A + 1.
Ein mit skipCompare verworfener Aufruf trägt null bei. Dasselbe
gilt für eine verpasste weitere Periode eines bereits gesetzten
Flags. Die Veröffentlichung eines neuen Z-Ziels setzt diese Uhr
nicht zurück. Auch eine über diese Uhr bewachte XY-Flanke muss als
Neubeginn behandelt werden.

| Zu widerlegende Annahme | Hinreichende Gutschrift S | Bei je 3.001 | Kleinste Basis danach |
|---|---:|---:|---:|
| Basis 2.507 an der vorbereiteten CALL-Stelle | 68.043 | 23 | 3.488 |
| Warten allein auf den Takt bei freier Probe | 116.552 | 39 | 51.504 |
| Dasselbe bei bereits nichtnegativer Startbasis | 51.017 | 17 | 51.017 |

Die letzte Spalte bezieht sich auf die ganzzahlige Periodenzahl.
Allgemein genügt bei Startbasis b für die zweite Zeile
S ≥ 51.017 − b. Ein frischer, gültiger TCNT1-Wert kann die
verfügbare Zeit nur vergrößern. Der [Bremsverlauf](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/CmpCadence.h)
hat höchstens Stufe 15. Mit Betrag eins ist sie zwingend.
Somit liegt die längste Sperrzeit bei 17 × 3.001 = 51.017.
Bei ungleichem Ziel und Istwert, freier Bewegungsrichtung, bereitem
Motor, aktiver Leerlaufbedienung und freier OCF1A-Probe muss dann
die nächste Schrittprüfung einen Puls ausgeben. Ein Rest von eins
ist danach ausgeglichen. Größere Reste können nach diesem Puls
erneut warten, da die Uhr jetzt zurückgesetzt wurde.

## Verwendung durch A

* Für den vorbereiteten Fall am CALL genügt ein einziger Blick
  zurück bis zur letzten physischen oder bewachten Flanke und
  die Summe der seitdem tatsächlich gebuchten Perioden. Alternativ
  genügt die direkt beobachtete Basis am Schnitt.
* Für die gesamte Klasse der bloß taktbedingt wartenden Fälle
  die zweite Zeile **vor der Z-Prüfung** anwenden. Bei neuem Ziel
  nach jener Prüfung oder einer Mehrschrittkorrektur die folgende
  Flanke und den neuen Stand mitführen. Nicht allein aus einer
  langen Sendepause auf eine ausgeglichene Korrektur schließen.
* Ohne bestätigte Gutschriften gibt es daraus keine Frist in
  Wandzeit. Verbleibende Ausnahmefälle sind unter anderem der
  Nachlauf nach einer neuen Flanke, ein mehrdeutiger Vergleich,
  eine gesperrte Richtung und ein noch nicht bereiter Motor.

## Kontrollen

Der [Prüfer](quiet_z.py) vergleicht die beiden Header und Z-Quellen
aus Arduino #3000 und #3002 mit den Quellen von 1f6acee1, für den
geänderten StepExecutor nur die betreffende Funktion zwischen
den Ständen. Der [Hostlauf](quiet_z.cpp) prüft 65.536 mögliche
Probenwerte mit und ohne übersprungene erste Gutschrift und
prüft die Stufen für beide Richtungen. Unter anderem lässt er bei
22 Perioden Basis 2.507 zu. Bei 38 Perioden genügen 48.503 Takte
noch nicht. Ein übersprungener Vergleich erhält genau diesen
Gegenfall bei 39 Aufrufen. Die Fälle zeigen die Grenze der
Uhrrechnung, keine konkrete Vorgeschichte im Druck.

Ab `research/task0032-ports`, aktive Assertions und g++ mit UBSan,
[gebundene Bilder](current.py) und der Checkout SOURCE von 1f6acee1.

```sh
python3 -B -m parallel.d.quiet_z "$SOURCE" 3000.zip 3002.zip 1438.zip
```
