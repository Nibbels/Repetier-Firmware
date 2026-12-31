# X44 · Die 330 Bytes von N238 bis N252 ab dem leeren Ring

**Bei der 500-ms-Pause genügt der Eingang unmittelbar vor N238.**
Der [Prüfer](wait_rxforkwarm.py) für Arduino #2995 lässt zu, dass
Timer1 den ersten X-Auftrag noch während des Empfangs aktiviert.
Der erste X-Vergleich liegt frühestens bei **+31.610.751**.
Damit genügen die alten Z- und E-Bedingungen bis unmittelbar vor
B34604 bei +31.605.466. Alle Taktzahlen beziehen sich auf
C = 120.474.342.

Für die folgenden Grenzen ist weder die [Uhrzeit der ersten
Veröffentlichung](wait_rxforkidlewait.md) noch ein weiterer
[Queue-Zustand bei N245](wait_rxfork252.md) erforderlich.
Die Rechnung bestimmt keine Mindestbelegung bei N245.

## Geltungsbereich

* Die 15 regulären G1 von N238 bis einschließlich N252 haben
  je 22 Bytes. Das erste Byteende liegt frühestens bei +31.147.317,
  das letzte spätestens bei +31.603.546. Zwischen Byteenden liegen
  mindestens 640 Takte. Das lässt die [640 getesteten Startlagen](wait_rxforkforward.md)
  mit ihren jeweils eigenen Folgezeiten zu.
* **Geprüft wird die Frist bis zum Lesen des UART-Datenregisters.**
  Es gelten weiter die Hostkredite, die intakte Verarbeitung des
  bisherigen Präfixes, Platz im Software-Empfangsring und die
  Ausführung der G1 in der richtigen Reihenfolge. Der Mindestabstand
  allein verhindert keinen Überlauf des 255-Byte-Rings.
* Für den [ruhigen Vordergrund](wait_rxforkfgquiet.md) gelten
  regulärer Dispatcher, intakte Register, Stack- und Objektgrenzen,
  unveränderte Einstellungen, keine fremden Schreiber, Bedienung,
  direkte Bewegung, Bremsung, Verwerfung oder Störung. Auch bei
  aktivem Queue-Zeiger bleiben die sieben Öffnungskosten ab RETI
  170, 171, 173, 175, 177, 179 und 203. Der Prüfer addiert sechs
  Takte für beliebige Anschnitte. Vorausgesetzt sind die bisherigen
  UART-Kosten und der [bedingte Timer0-Kalender](wait_rxforkgrid.md).

## Vom Eingang zur ersten möglichen Aktivierung

Der [Eingang](wait_rxforkboot.md) bei +31.146.026 enthält 4.974
gelesene Bytes, einen leeren Hardware-FIFO, keine aktive Zeile
und eine leere Bewegungsqueue mit Lese- und Schreibindex eins.
Die Treiber sind bereit, die E-Nachlaufzeit ist null. Die beiden
bestehenden Heizfreigaben reichen bis +34.013.722 und +34.021.146.
Es wird keine spätere Verlängerung angerechnet.

1. Vor dem letzten Byte von N238 bei frühestens +31.160.757 kann
   der Erzeuger nichts veröffentlichen. Die fünf ersten Leerlaufflags
   liegen zwischen +31.148.403 und +31.160.407. Selbst die späteste
   Auswahl des fünften Dienstes bei +31.160.673 liegt noch 84 Takte
   vor dem frühesten vollständigen Paket. Während Timer1 läuft, kann
   der Vordergrund die Queue nicht befüllen.
2. Ab dem nächsten Flag **+31.163.408** darf Timer1 bereits vier
   Warteeinträge vorfinden. Diese Annahme kostet den Erzeuger null
   weitere Takte. Bei ein bis drei sichtbaren Einträgen wartet der
   erste weiter. Nach der ersten Entnahme genügen die verbleibenden
   drei, zwei und zuletzt ein Platz für die Schwellen 2, 1 und 0.
   Die 6.160 [Entnahmeprüfungen](wait_rxperiods.md) und die
   [Vergleichsfolge](wait_rxforkidle.md) 32.769 + 32.769 + 34.463
   gelten für jeden der vier Einträge. Eine spätere Veröffentlichung,
   ein leerer Ring nach der vierten Entnahme oder ein blockierter
   Kopf können den Beginn nur verzögern.
3. Damit liegt die erste Aktivierung frühestens bei
   +31.163.408 + 4 × 100.001 = **+31.563.412**. Nur die erste
   Entnahme braucht alle vier Warteeinträge gleichzeitig. Der erste
   reguläre Auftrag folgt ihnen im Ring und bleibt bis zur ersten
   tatsächlichen Bewegung belegt. Bei diesem Auftrag gibt es auch
   nach seinem letzten Warteeintrag keinen zweiten Aufruf zur
   Vorbereitung desselben G1.

## Erste Zeile und ruhende Achsen

Der [Aktivierungsprüfer](wait_rxforkwarmarm.py) führt N238 im
verknüpften Programm ab `0x341e8` bis vor die erste Veröffentlichung
bei `0x22ed6` aus. Die 270 vor dem ersten Schreiben benötigten
globalen Bytes kommen aus dem Eingang. Hinzu kommen die regulär
ausgewerteten Felder des Pakets. Der eine atomare Millisekundenabruf
darf um null bis 64 steigen. Höchstens 32 Überläufe mit je bis
zu zwei Inkrementen sind enthalten. Beide Befehlsplätze und alle
65 Werte ergeben dasselbe Profil. Das Alter der Nachschubmessung
bleibt bei 495 bis 559 ms.

Die direkten Schreiber vor der G1-Ausführung und in den möglichen
Diensten werden mit diesen Eingaben verglichen. Die Bewegungsfreigabe
bleibt eins. Der Leerlauf kann die Nachlaufzeit null nicht weiter
verringern. Der Stopp einer direkten Bewegung überspringt bei Zustand
null die Zuweisung. Bei den indirekten Objektzugriffen bleiben die
Bedingungen für den inaktiven direkten Auftrag und den ruhenden
Extrusionsausgang notwendig. Der Prüfer vergleicht die ursprüngliche
Geometrie mit einem verknüpften Veröffentlichungsweg. Die Erhaltung
der veröffentlichten Felder beruht auf dem regulären Queue-Protokoll.

* X hat 31 positive Schritte und E vier, Y und Z stehen. Die
  Beschleunigung beträgt 228.570, die Höchstrate 3.037, der
  Advance-Wert 147. Die [neutrale Intervallskala](wait_rxfirstscale.md)
  und das negative Schichtminimum bleiben erhalten.
* Aus der Ruhe ist die Energie null. Der Horizont ist aufgerundet
  3.037² / 457.140 = 21. Sowohl die Primärlänge als auch die
  Restlänge sind 31. Daher können Raster, Wiederholung, Austrittsrate
  und Verfügbarkeit des Nachfolgers die erste Energiegrenze 457.140
  nicht ändern. Die abgerundete Wurzel ist 676. Der erste TOP ist
  aufgerundet 32.000.000 / 676 = 47.338. Der Zähler umfasst den
  letzten Schritt, also folgen 47.339 Takte bis zum nächsten Flag.
* Die Aktivierung ruft die Advance-Berechnung mit Eintrittsrate null
  auf. Vorhalt und E-Schuld bleiben null, COMPA bleibt aus. Ein
  vorhandenes altes A-Flag ist maskiert. Die beiden möglichen
  Korrekturmeldungen B34500 und B34562 treffen X6796, Y0 bei
  unverändertem Z-Soll 256 und ausgeglichener Korrektur −5.
  Weder eine neue Z-Korrektur noch ein nomineller Schritt ist
  bis zur betrachteten Grenze nötig.

Der Timer1-Graph erweitert die [erste Aktivierung](wait_rxwakesuccess.md)
um Raster und Wiederholung bei bereits bereitem E0. Er enthält
3.312 Knoten und mindestens 624 garantierte Öffnungen. 36 verknüpfte
Proben prüfen die Kanten und die Salden. Die 4.215 eigenen Takte
ergeben mit [verschachtelten Diensten](wait_rxsettle.md) und 751 Takten
Anlauf höchstens 11.600 Takte ab Flag. Das vorläufige TOP steht
nach höchstens 751 + 163 Takten, der Rest ab Zählerprobe kostet
höchstens 115 von 128. Für den gesperrten Kopf gelten 6.306 Takte
ab Flag und 106 von 160 nach der Probe. Diese Schranken werden
nur bis zum Ende des betrachteten Intervalls benötigt.

## Lesefristen mit freien Folgeabständen

Bei höchstens 496 Takten für B und 80 für O reichen selbst mit
altem und frischem Timer1 **1.268 und 1.349 Takte** bis zum jeweiligen
Dienstende. Für die erste Lesung vor einer möglichen Aktivierung
gilt die [Trennung des Leerlaufs](wait_rxforkidlerx.md). Mit den
beiden teuersten B im ganzen Intervall sind es höchstens 2.812
Takte bis RETI und 2.991 bis zur Auswahl. Beides liegt vor dem
nächsten Leerlaufflag nach 3.001 Takten. Die kurzen erneuten
Warteversuche dürfen weiterhin einen frischen Timer1 überlappen.

| Lesung ab Beginn derselben Folge | Timer1 und Vordergrund | B + O | Frühere RX | Gesamt mit 84 + 33 | Grenze |
|---|---:|---:|---:|---:|---:|
| Erste, Byteende vor +31.562.166 | 489 | 576 | 0 | 1.182 | 1.279 |
| Erste, ab +31.562.166 | 691 | 419 | 0 | 1.227 | 1.279 |
| Zweite | 737 | 576 | 82 | 1.512 | 1.919 |
| Dritte | 738 | 576 | 164 | 1.595 | 1.919 |

Die erste Auswahl darf bis 1.279 − 33 = 1.246 Takte nach
Byteende liegen. Ab +31.563.412 − 1.246 = +31.562.166 ist deshalb
schon der Aktivierungspfad berücksichtigt. Einschließlich einer
alten B-Fälligkeit ab +31.562.166 − 1.268 = +31.560.898 kostet
B dann höchstens 339 Takte. Beide Gleichheiten gehören zur breiten
Rechnung. Die zweite und dritte Lesung dürfen jederzeit auf
Aktivierung treffen. Vor einem vierten Byte nach frühestens
1.920 Takten ist die Folge beendet.

## Wiederholung

Aus `research/task0032-ports` mit aktiven Assertions,
den Quellen zu #2995 und dem [Eingangsverzeichnis](wait_rxforkboot.md).
Es genügen `500-31146026` und die einzelne Zeile dieses Schnitts in
`500.json`. Auch das Format von [FORKFGBOOT](wait_rxforkfgboot.md)
ist lesbar. Das optionale vierte Argument vergleicht erst nach der
Rechnung die 330 Lesungen der unveränderten Referenzspur.
Deren größtes Einzelalter beträgt 340 Takte.

```sh
python3 -B -m unittest joint.wait_rxforkwarm_test
python3 -B -m joint.wait_rxforkwarm "$SOURCE" "$ZIP2995" "$NEW"
python3 -B -m joint.wait_rxforkwarm "$SOURCE" "$ZIP2995" "$NEW" "$W/observe4"
```

SHA-256 von WAIT_RXFORKWARM mit LF

* Mit dem Eingang allein `08900a283725aea3261f78d80dda0d53d3df5fbfbd9d079328fc226f0c11a6e7`
* Mit Referenzabgleich `45ec36ba6e67a57d4484961dd28a3761e87daafbe30a6ac143011f9e4c71eb32`

Die Bedingungen für die Modellfahrt und die offene Hardwareabnahme
bleiben bestehen. Für N253 beginnt mit dem Feature-Termin ein
[eigener Abschnitt](wait_rxforkidlearm.md).
