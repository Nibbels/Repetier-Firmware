# Task0032 · Beobachteter Y-Versatz bei ungefähr halber Druckhöhe

Der Betreiber meldet am 20. Dezember 2026 bei einem realen Druck einen Y-Versatz ab ungefähr halber Höhe. Installierte Firmware, präzise Schicht, Vorzeichen und Größe sind unbekannt. Die Zuordnung zu einem bestimmten Entwicklungsstand oder einer Ursache ist offen.

**Eingabe.** Die unveränderte private Beispieldatei liegt im Ordner RFx000 unter `Force Limiter for Fall Door - Force Limiter for Fall Door.gcode`. 9.619.795 Byte, 339.150 Zeilen mit CRLF, SHA-256 `c01ce83a51090674146ebf474d54bdb9867490f546144a82e45d7a74fdcebeb3`. Simplify3D 4.1.2, RF2000-Profil, 44 Schichten zu 0,18 mm. Die 6.742 G92 betreffen nur E. Nach dem anfänglichen Homing stehen die XY-Ziele absolut im Programm. Das Original enthält Start-, Heiz- und Endbefehle. Der Prüfer liest die Datei ausschließlich als Daten.

## Warum Schicht 20 mit untersuchen

Die geometrische Mitte liegt bei 3,96 mm. Der Slicer hat mit `useDiaphragm,1` und `diaphragmLayerInterval,20` eine massive Zwischenlage vorgesehen. Zwischen Schicht 7 und 38 hat ausschließlich Schicht 20 Bereiche mit der Kennzeichnung `solid layer`. In der gesamten Tabelle reicht Y unverändert von 110,074 bis 160,926 mm.

| Schicht | Z in mm | Erste Dateizeile | XY-Ziele | XY unter 0,05 mm | Y-Schritte im Modell | Y-Richtungswechsel |
|---|---:|---:|---:|---:|---:|---:|
| 19 | 3,42 | 142093 | 6724 | 68 | 400460 | 384 |
| 20 | 3,60 | 149114 | 7445 | 144 | 654497 | 740 |
| 21 | 3,78 | 156899 | 6797 | 69 | 405151 | 390 |
| 22 | 3,96 | 163997 | 6711 | 70 | 400178 | 378 |
| 23 | 4,14 | 171007 | 6727 | 71 | 400470 | 384 |

Die drei Füllbereiche in Schicht 20 reichen von der jeweiligen Markierung bis zum letzten XY-Ziel über die Dateizeilen 151075–151595, 153624–154197 und 156258–156898, jeweils ab eins gezählt. Auf sie entfallen 1.643 XY-Ziele, 334.462 nominelle Y-Schritte und 432 Richtungswechsel einschließlich der Anfahrten. Ein Wechsel wird beim ersten Y-Schritt mit anderem Vorzeichen gezählt. Schicht 40 ist ein weiterer Vergleichsfall mit 906 Wechseln bei 7,20 mm. Bewegungshäufigkeit allein belegt keinen Schrittverlust.

## Reproduktion des Rechenwegs

[Prüfer mit Eingabe- und Headerprüfsummen](https://github.com/Nibbels/Repetier-Firmware/blob/c0e5df7121e17a43a27ee98a592e9a36502369c2/tools/task0032-y-sample.py). Im Verzeichnis mit dem Prüfer kann eine separate Kopie der geprüften Firmwarequellen angegeben werden.

```sh
python3 tools/task0032-y-sample.py "$SAMPLE" "$SOURCE/Repetier"
```

Der lokale Lauf verwendet die identischen Dateien `MotionNumericDomain.h` und `StepExecutor.h` aus #2943 und dem [Testmerge](https://github.com/Nibbels/Repetier-Firmware/commit/bab44f808aac1b41ac08cf2ff8ed40b404997d8f). Nach dem ersten XY-Ziel werden 318.805 Übergänge mit 152,38 Schritten/mm, unveränderten absoluten Zielen und ohne Versatz gerechnet. Der Host liest die Dezimalzahlen als float. Die beiden Firmwarefunktionen runden die absoluten Positionen und verteilen die nominellen Schritte auf max(|ΔX|, |ΔY|) Slots. 54 Übergänge haben keine XY-Schritte. Alle Endpunkte stimmen, bei 18.432.927 Y-Schritten und 21.360 Richtungswechseln. Je ein absichtlich ausgelassener Y-Schritt wird in Zeile 151077, 153626, 156260, 164001 oder 171011 sofort erkannt.

Offen bleiben insbesondere der tatsächliche Hostdatenstrom, AVR-Kommandoweg, Queue und Profil, E als mögliche Hauptachse, Pulsfreigaben, Zeitabstände über Richtungswechsel, Endschalter, Motor und Mechanik. Eine spätere zeitgenaue Prüfung benötigt Vorlauf einschließlich Position, Vorschub und E-Nullsetzungen. Ein isolierter Dateiausschnitt ist kein eigenständiger Druckauftrag.
