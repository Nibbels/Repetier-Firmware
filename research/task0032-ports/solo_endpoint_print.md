# RF2000-X44 · Vom Bootloader bis zur letzten E-Flanke

**Erstmals in dieser Reihe läuft der Druckstrom nach G28 mit dem zuvor eingelesenen Mesh und eigenen Sensor-, Timer- und Befehlszuständen der Anwendung.** Die Simulation enthält keine Unterbrechung zum Einsetzen einer vorbereiteten Bewegungsschlange. Das Ergebnis gilt für den getesteten Stand #2995, die angegebenen Daten und die modellierte Peripherie. Kein Hardwareversuch.

## Referenzen und Wiederholung

Die [Eingaben der M400-Fahrt](solo_endpoint.md#eingaben-und-wiederholung) einschließlich `$out/app` weiterverwenden. Der Prüfer vergleicht die extrahierten Eingaben mit dem vollständigen Arduino-Archiv. Hier wurden PyPy 3.11 für die AVR-Ausführung und CPython 3.12 für die Auswertung verwendet, jeweils mit aktiven Assertions. Alle drei Ausgaben müssen auf neuen Pfaden liegen.

```sh
set -eu
for mode in hotend both
do
    pypy3 -B "$R/solo_endpoint_print.py" "$mode" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/$mode.json"
    python3 -B "$R/solo_endpoint_print_check.py" "$mode" "$out/$mode.json"
done
pypy3 -B "$R/solo_endpoint_binary.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/binary.json"
python3 -B "$R/solo_endpoint_print_check.py" binary "$out/binary.json"
```

[Die Simulation](solo_endpoint_print.py) erweitert die [Kaltfahrt](solo_route.py) um den Compare-A-Dienst und die Beobachtung von PA2, PA4 und PA6 für den Extruder. Compare A liegt hinter Timer1 und vor Compare B. Die OCR-Schreibzugriffe, das Löschen des Flags, die Auswahl und die Rückkehr werden mit dem laufenden Timer0 verbunden. Der erste aktivierte Compare B hat noch den Startwert von OCR0B. Erst danach gilt die Fortschaltung um 64 Timertakte. Die Bedingungen des Peripheriemodells bei gleichzeitigen Ereignissen bleiben erhalten. Es gibt keinen aufgezwungenen Aufruf einer Schrittfunktion.

Die synthetische EEPROM-Bank entsteht ausschließlich im Arbeitsspeicher der Tests. Das vorbereitende Modell schreibt den X44-Modus über die simulierte Bedienung. Die [Testdaten](joint_bank.cpp) ergänzen bei `hotend` nur die PID-Kennung des Hotends, bei `both` und `binary` auch die PID-Kennung des Betts. Der separate Grenzwert des Heizbetts bleibt ungesetzt. Es gibt keinen Bett-Heizbefehl. Die Ausgangsprüfung untersagt ein aktives Heizbett während der gesamten Fahrt. Das konstante Signal 107 an ADC13 ergibt im Status der Firmware 190,0 °C. Damit wird ein bereits warmer Sensor modelliert. Es gibt weder einen Aufheizverlauf noch eine echte Kalibrierung.

## Drei getrennte Fahrten

| Lauf | Gelesene Bytes | Ältestes Byte | Überlauf bis Quittung | E vorwärts / rückwärts | E netto | Kürzeste E-Hochphase |
|---|---:|---:|---:|---:|---:|---:|
| Nur Hotend, ASCII | 117 | 856 | 1.068 | 0 / 0 | 0 | – |
| Beide Kennungen, ASCII | 117 | 948 | 961 | 286 / 34 | 252 | 31 |
| Beide Kennungen, mit V2 | 5.734 | 948 | 1.013 | 903 / 7 | 896 | 31 |

Zeiten in CPU-Takten bei nominal 16 MHz, gemessen nur an diesen Fahrten. Die [getrennte Auswertung](solo_endpoint_print_check.py) rekonstruiert X, Y, Z und E aus jedem Anstieg, jeder Richtung und jedem Abfall. Sie vergleicht die Ergebnisse mit den Zuständen beim Eintritt in die Befehle und bei leerer Schlange. Alle zehn Veränderungen der binären Spur werden abgewiesen.

In der ersten Fahrt bleiben G28 und der einzelne Z-Befehl möglich. Die drei Bewegungen mit E werden mit dem PID-Hinweis abgewiesen. Die Bestätigungen sind kein Nachweis einer ausgeführten Bewegung. In der zweiten Fahrt erreichen alle drei M400 vor dem jeweiligen M114 das erwartete Ergebnis.

| Position bei M114 | X-Schritte | Z-Motor | E netto | Letztes Z davor | Letztes E davor |
|---|---:|---:|---:|---:|---:|
| X35 E0,5 | 5.333 | 248 | 140 | 17.392 | 29.840 |
| X1 E1 | 152 | 256 | 280 | 4.812.561 | 28.383 |
| X1 E0,9 nach Rückzug | 152 | 256 | 252 | 5.552.610 | 18.148 |
| V2 am Ende bei X51,2 E3,2 | 7.802 | 254 | 896 | 827.302 | 17.944 |

## Binärer Strom

Der [simulierte Host](solo_endpoint_binary.py) startet mit 68 ASCII-Bytes. Auf G28 folgen M104 S210, M105, die Fahrt auf Z0,2 und X9,4, M400, M114 und die geprüfte Zeilenvorgabe N14 M110. Anschließend kommen 256 V2-G1 von N15 bis N270 mit F5880 und 5.632 Bytes. Zum Abschluss kommen M400, M114 und M104 S0 in weiteren 34 Bytes. Der Sender gibt fünf Pakete vor und gibt nach jeder vollständigen Bestätigung einen weiteren Platz frei. Zur Übertragungsdauer des letzten ACK-Bytes kommt ein Verzug von 640 Takten. Vom Start eines Bytes bis zu seinem Abschluss werden 640 Takte angesetzt. Die [vorbereiteten Ströme](solo_endpoint_flow.md) verwenden eine eigene Phasenrechnung. Beim Vergleich müssen der unterschiedliche Startzustand und das andere Hostmodell berücksichtigt werden.

Gegenüber dem vorbereiteten Lauf liegt der Start der Extrusion bei X9,4. Die erste Strecke bis X0,2 hat 1.402 X-Schritte in negativer Richtung. Darauf folgen 7.772 in positiver Richtung. Zusammen sind es 9.174 X-Schritte. Die drei zusätzlichen Vorlauflinien der vorbereiteten Versuche gibt es hier nicht. Bei N17 bis N269 betragen die 7.709 Abstände zusammen 26.566.895 Takte. Das ergibt 30,468 mm/s im Mittel bei 98 mm/s angefordertem Vorschub. Die größte Lücke beträgt 6.028 Takte. Die gemessene höchste Belegung ist 40. Das letzte M400 beginnt bei 147.686.929, die letzte X-Flanke nach oben liegt bei 151.958.263, M114 beginnt bei 151.979.723. Der Extruder hat vor der Meldung seine 896 Schritte netto erreicht. Beim letzten Vergleich ist die Warteschlange leer.

Das Modell zählt 1.816 COMPA-Aufrufe, 34.649 PWM-Dienste und 1.082 ADC-Veröffentlichungen. Die größte beobachtete Verzögerung bis zum Schreiben von OCR0B beträgt 668 Takte. Die 5.632 G1-Bytes sind beim Lesen höchstens 918 Takte alt. Der Höchstwert von 948 Takten über den ganzen Lauf liegt im ASCII-Vorlauf.

Von 2.726 TX-Diensten liegen 859 innerhalb von Timer1. Genau ein Empfangsabschluss fällt in diese 859 Intervalle, das N von N14. TX läuft von 114.672.122 bis 114.672.196. Das Byte ist bei 114.672.175 fertig und wird 55 Takte später gelesen. Die Rückkehradresse ist `0xec12`. Bei TX-Auswahl sind der nächste Überlauf noch 2.950 Takte und der nächste Compare B noch 3.014 Takte entfernt. Compare A ist ausgeschaltet. Diese eine Beobachtung schließt die [offenen Phasenbedingungen](solo_tx_phase.md) für andere Bewegungszustände nicht.

## Prüfsummen der kompakten JSON-Ausgaben

| Variante | SHA-256 |
|---|---|
| hotend | `600eb593bebb5c0954f19e781f52c296ff6e9e6b3a410ec8123cd7327be3ba1a` |
| both | `12df71886a680afbef78e88456e41eddad2ab7e60e04024d027a6e38fbc5c494` |
| binary | `4f4e951bea6f3525d1553f90bd6199ade4704f29d905b510c04e1bf8d19d7911` |

Die Prüfung ist deterministisch für diese Eingaben. Sie umfasst keine elektrischen Pulsformen, keinen mechanischen Schlupf, keine thermische Strecke und keine allgemeine Frist für andere Sendetakte, PID-Zustände oder Eingangsfolgen.

## Sendepause vor N238

[Der Nachlauf](solo_endpoint_pause.py) verschiebt nur den frühesten Sendebeginn von N238. Das Fenster umfasst weiterhin maximal fünf Pakete. Die Bedienung aller übrigen Bestätigungen bleibt gleich. Der [Vergleich](solo_endpoint_pause_check.py) verlangt bis zum Pausenbeginn dieselben Schritte, Heizflanken, Lesungen und Bestätigungen. Bei null Pause müssen sämtliche ursprünglich aufgezeichneten Daten mit der ersten Binärfahrt übereinstimmen.

```sh
set -eu
for ms in 0 200 275 500
do
    pypy3 -B "$R/solo_endpoint_pause.py" "$ms" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/pause-$ms.json"
done
python3 -B "$R/solo_endpoint_pause_check.py" "$out/binary.json" "$out/pause-0.json" "$out/pause-200.json" "$out/pause-275.json" "$out/pause-500.json"
```

Der Zähler der Bewegungsschlange liegt im geprüften Programm bei `PrintLine::queue+0xa2c`. Der Prüfer rekonstruiert jeden Zuwachs und jede Freigabe und vergleicht die X-Flanken bei jedem Ausscheiden einer Zeile mit der Sollposition. Bei einem Anlauf können vier Warteplätze vor der Bewegung hinzukommen. Zwei übereinstimmende Bewegungen können durch `MoveQueue::storeRepeat` einen Platz gemeinsam belegen. Ohne Pause sind dies jeweils die Befehle vor und einschließlich N57, N223 und N265. Damit ergeben sich für 256 G1 genau 257 Veröffentlichungen und 257 Freigaben. Die vollständige Positionsprüfung unterscheidet einen zusammengefassten Befehl von einem ausgefallenen.

Die früheste Sendezeit ohne zusätzliche Pause ist Takt 143.621.339. Zu diesem Zeitpunkt sind alle 40 Plätze belegt. Zwischen dem tatsächlichen Sendebeginn und der Veröffentlichung des Bewegungsauftrags kann die Belegung weiter sinken. Die mittlere Spalte zählt das Minimum bis zu dieser Veröffentlichung. Die X-Lücke reicht vom letzten steigenden STEP von N237 bis zum ersten von N238. Das Zeitfenster N17 bis N269 entspricht dem des Binärlaufs oben.

| Pause | Belegt beim Senden von N238 | Minimum | Leer in Takten | X-Lücke in Takten | N17 bis N269 in Takten | E rückwärts im Drucklauf |
|---|---:|---:|---:|---:|---:|---:|
| 0 ms | 40 | 39 | 0 | 4.170 | 26.566.895 | 7 |
| 200 ms | 15 | 14 | 0 | 4.093 | 27.324.774 | 7 |
| 275 ms | 3 | 2 | 0 | 49.214 | 28.094.749 | 20 |
| 500 ms | 0 | 0 | 3.168.381 | 3.618.019 | 31.342.910 | 15 |

Bei 275 ms wächst der Schrittzwischenraum auf 3,076 ms, obwohl noch zwei Einträge übrig bleiben. Bei 500 ms gibt N237 nach 4.889.064 Takten ab Pausenbeginn den letzten Platz frei, also nach 305,5665 ms. Der erste Warteplatz für N238 erscheint 57.445 Takte nach Beginn seiner Übertragung. Die Schlange ist damit 198,024 ms leer. Für den Wiederanlauf kommen vier Warteplätze hinzu, insgesamt also 261 Veröffentlichungen und 261 Freigaben. Der Abstand der beiden benachbarten X-Schritte beträgt 226,126 ms. In keiner Fahrt gibt es einen weiteren vorzeitigen Leerlauf.

Alle vier Varianten lesen 5.734 Bytes. Der größte Abstand vom Empfang bis zur Lesung beträgt 948 Takte. Für die Quittung des Timer0-Überlaufs sind es 1.013 Takte. N272 meldet nach M400 in allen Varianten dieselbe Position. Die letzte steigende Z-Flanke liegt mindestens 742.727 Takte davor, die letzte steigende E-Flanke mindestens 17.944. Der Extruder erreicht jeweils netto 896 Schritte. Das erlaubt keine allgemeine Aussage über die Druckqualität während des Abbremsens.

Die [vorbereiteten Läufe](solo_endpoint_flow.md) starten die Unterbrechung bei einer anderen Füllung und mit anderer Rückmeldung. Dort werden auch weitere Pausen untersucht. Bei 30 belegten Plätzen genügt die erste Pause von 275 ms bereits zum Leerlauf. Eine allgemeine Pausengrenze lässt sich aus keiner der beiden Reihen ableiten.
