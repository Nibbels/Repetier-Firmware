# Richtungs- und Achsprüfung für den Fehler in #3002

Der [Arduino-Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159/job/164609065961)
auf `1f6acee1620b7bbcfa29eea233b76f39011e60a2` scheitert in
[Zeile 241 des verketteten Z-Tests](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/tools/task0032/current-z-compare-linked.py#L236-L246).
Die alte Erwartung für einen Rückzug enthält bereits beim ersten
Schritt einen Zusatz. Der Faktor 0,25 ist ein künstlicher Testwert
außerhalb der normalen automatischen Ausblendung.

Der [separate Prüfer](deposition.py) bildet die gemischte Geometrie
des Tests mit dem echten G1-Planer nach. X, Y, Z und E erhalten
vorzeichenrichtig 100, 61, 73 und 23 Schritte. Die Gegenprobe erhält
nur Z und E mit 73 und 23 Schritten. Ab (50, 50, 5) mm, E null,
F300, DIR jeweils anfangs entgegengesetzt. Ohne Mesh-Nachführung,
bei fest vorgegebenem ECMP-Faktor. Das ist eine Funktionsprüfung
mit nacheinander aufgerufenen Vektoren. Die Bewegungsgeometrie
stimmt, die eingesetzte Profilgeschwindigkeit und das Zeitmodell
weichen vom CI-Prüfer ab.

| Fahrt | Eingangsrest 0 | Eingangsrest 8.388.607 |
|---|---:|---:|
| XYZE positiv | +28 und Rest 6.291.456 | +29 und Rest 6.291.455 |
| XYZE negativ | −23 und Rest 0 | −23 und Rest 8.388.607 |
| ZE positiv | +23 und Rest 0 | +23 und Rest 8.388.607 |
| ZE negativ | −23 und Rest 0 | −23 und Rest 8.388.607 |

Je Ziel, Vorzeichen und Rest laufen beide Vorhaltmodi. Bei ausgeführten
j von N Primärschritten sind ⌈23 j/N⌉ Grundbuchungen erforderlich.
Nur bei positiver XY-Deposition kommen pro Buchung 2.097.152
ECMP-Einheiten hinzu. Vor und nach dem jeweiligen COMPA-Dienst
stimmt Motor + p − h mit der gerichteten Sollsumme. Nach M400
werden zusätzlich die gerichteten Flanken aller Achsen verglichen.
Die 16 Fälle pro Bild liefern die Werte der Tabelle.

## Eingaben und Stand

Python 3.12 mit aktiven Assertions ab `research/task0032-ports`.
Quellbaum des angegebenen Commits, Arduino #3002 und Native #1438.

```sh
python3 -B -m parallel.b.deposition "$W/source" "$W/3002.zip" "$W/1438.zip"
```

| Lauf | Artefakt | SHA-256 des ZIP |
|---|---:|---|
| Arduino #3002 | 18407884894 | `8b47f4e8edbf6537ed2f4f62ae912f1e442f9608bc302323a9fb4c83cab755c4` |
| Native #1438 | 18408974721 | `bae30778c3fdd80fc294535cbef207846070944f1fc9b962dad0a75951904ee9` |
| Simulation #1958 Phase | 18409110790 | `96a4386db6f60dcb25dd09f4b82fc7c631ac172ce0a85dec0d43c6df0493aae0` |
| Simulation #1958 Kosten | 18408063154 | `ded6b7e227986030c02dae5ff37c05610a2bab0e666ed0160bc976f369f3d446` |

ZIP-Inhalte und beide checkout-sha.txt der Simulation geprüft.
X44-ELF, HEX und Symbolliste sind je Bauweg identisch mit
[#3001 bzw. #1437](revised.py). Im Disassembly unterscheidet
sich allein der temporäre Pfad der ELF-Datei in Zeile zwei.
Native und Simulation sind erfolgreich. Trotz leerer Fehlerliste
in summary.json ist Arduino in einer späteren Stufe gescheitert.
Daher **nur Diagnose**. Die Anpassung der gemeinsamen Prüfung
erfolgt durch [A in 137bd167](https://github.com/Nibbels/Repetier-Firmware/commit/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3).
