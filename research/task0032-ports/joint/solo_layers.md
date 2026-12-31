# RF2000-X44 · Sechs Fahrten über dieselben 16 Schichten

**Bei 384 Eckvergleichen kein wachsender Versatz.** Alle 64 Ecken
je Fahrt stimmen mit den absoluten X/Y/Z-Zielen einschließlich
BedMesh überein. Nach M400 bleiben die bestellten 840 E-Schritte
plus genau die Zusatzmenge aus dem beobachteten ECMP-Verhältnis.
Beim Wiederanlauf nach N29 ist die Z-Korrektur bereits abgeschlossen.

## Wie viel Bewegung die Pause überbrückt

| #2995 | Pause vor | Kleinster Rest bei Freigabe in der Pause | Kontur in s | XY-Mittel in mm/s | Netto-E nach M400 |
|---|---|---:|---:|---:|---:|
| steady | keine | – | 5,3034 | 16,83 | 840 |
| pause | N119, 500 ms | 25 | 5,3039 | 16,83 | 840 |
| mesh | keine | – | 5,3037 | 16,83 | 842 |
| mesh-pause | N119, 500 ms | 25 | 5,3037 | 16,83 | 842 |
| mesh-drain | N39, 1.000 ms | 1 | 5,3378 | 16,73 | 842 |
| mesh-z | N30, 1.000 ms | 0 | 5,4849 | 16,28 | 842 |

Das Mittel teilt den nominalen Umfang von 16 × 5,58 mm durch die
Zeit zwischen abgeschlossener Anfahrt und letzter Ecke. Es enthält
alle Richtungswechsel, mögliche Wartezeiten und 15 Z-Fahrten. Die
Z-Fahrten belegen allein rund 1,14 s. Auf der ebenen Stelle ohne
Pause verbleiben für die kurzen XY-Seiten 4,16 s, entsprechend
21,45 mm/s. Die 98 mm/s Vorgabe für XY ist der programmierte
Vorschub. Auf einer 1,56 × 1,23 mm großen Bahn wird kein langes
Stück in Konstantfahrt gemessen.

Die Belegung ist jeweils der Rest bei der Freigabe eines
Bewegungsplatzes während der Sendepause. Alle sechs Fahrten
erreichen zeitweise die Kapazität von 40. `mesh-drain` erreicht
während des Drucks noch einen Eintrag. N39 ist erst danach
vollständig auf der Leitung. An Ecke sieben liegt die E-Ausgabe
bei 93 statt 94 Schritten. Der gebuchte Wert ist beide Male 92.
Mit Pause sind noch −1 offen bei Vorhalt 0, ohne Pause 0 bei
Vorhalt 2. Die unterschiedliche Ausgabe erklärt sich damit
vollständig aus dem Zustand am Übergang.

## Leere Queue mit offener Korrektur

Bei `mesh-z` endet der Vorrat nach dem ersten Schichtwechsel. N29
hat Z von 256 auf 410 Sollschritte angehoben. Der Motor steht
wegen der bisherigen Korrektur von −7 erst bei 403. Das neue Ziel
ist −4. Die drei offenen Schritte kommen noch während der Pause.

| Ereignis | Takt ab Reset |
|---|---:|
| Letzter Eintrag freigegeben, Soll-Z 410, Motor-Z 403 | 134.581.498 |
| Dritter positiver Z-Schritt, Motor-Z 406 | 134.732.726 |
| Sendestart N30 | 136.979.644 |
| Erster positiver X-Schritt nach Wiederanlauf | 137.486.355 |

Die Nachführung dauert 9,452 ms ab dem Leerwerden. Bis zum
Sendestart von N30 bleiben danach 140,432 ms. X, Y und E stehen
währenddessen. Der Durchlauf erreicht diesen Zustand ab dem
normalen Start des Modellauftrags, ohne einen Queue- oder
Korrekturwert einzusetzen. Andere Zeitlagen, insbesondere der
Empfang während einer noch ausstehenden Korrektur, bleiben separat
zu bewerten.

## Nachvollziehen

Mit dem [AVR-Lauf](solo_contour.md) sechs Aufzeichnungen erzeugen
und ab `research/task0032-ports` gemeinsam prüfen.

```sh
python3 -B -m joint.solo_layers "$out"
python3 -B -m unittest discover -s joint -p 'solo_*_test.py'
```

Der [gemeinsame Prüfer](solo_layers.py) verbindet [Empfang](solo_contour_wire.md),
[Geometrie](solo_contour_xyz.md), [E-Bilanz](solo_contour_e.md)
und [Wiederanlauf](solo_layers_test.py). Bei der Auswertung am
31.12.2026 teilten die Läufe den unveränderten Startzustand vor
dem ersten Binärpaket. Ein eigener Start ab Reset für `steady`
stimmte in allen gemeinsamen Feldern überein. Die frühere
Einzelaufzeichnung enthielt noch keine E-Buchungsadressen.

Über alle sechs Läufe stimmen 27.348 V2-Bytes und 1.270 Quittungen.
Das höchste beobachtete Lesealter ist 842 Takte. Je Lauf treten
drei `busy: processing` und kein `wait` im V2-Teil auf. Gegenstand
ist das Modell mit fünf offenen Paketen und gültigem Datenstrom.
Realer Repetier-Server, USB, Filament, mechanische Maßhaltigkeit
und allgemeine Zeitgrenzen sind damit nicht abgenommen.
