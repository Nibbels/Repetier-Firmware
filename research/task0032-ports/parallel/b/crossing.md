# Letzte anteilige Ablage trotz vorgeplanter Folgeschichten

**Für A zum [offenen Punkt aus 03218968](https://github.com/Nibbels/Repetier-Firmware/blob/03218968a49b80b015a0f058fdc5517c0b5b5d8a/coordination/tasks/Task0032-abschluss.md#nachtrag-zum-ausblendende).**
Bei streng steigenden ebenen Drucklagen reicht für jede neue
Berechnung ein einziges getrenntes Paar von Schichthöhen aus.
Die letzte Höhe vor dem Ausblendende und die erste Höhe darauf
oder darüber müssen erhalten bleiben. Die Gleichheit der zweiten
Höhe mit dem **ausgeführten Nenn-Z** entscheidet über die
Zurechnung. Getestet als unabhängige Hostreferenz. Keine
Firmwareänderung.

## Drei nicht unterscheidbare Vorgeschichten

RF2000-X44. Höhen in Nennschritten. Erste Modelllage S = 256,
festes Relief 16, Ausblendende T = 576. Im ebenen Tal beträgt
der Anstieg zum höchsten Punkt 16. Bei Nenn-Z 768 sind die
XY-Lagen 1.024 und 1.280 bereits geplant. In allen Fällen sind
die letzten beiden bestätigten Höhen damit 1.024 und 1.280.
Der Kandidat für eine neue Höhe ist null. Auch Nenn-Z und X/Y,
Mesh und Ausblendbereich sind identisch.

| Geplante Lagen nach 256 bis einschließlich 768 | Letzte unter T | Erste ab T | Soll bei Z 768 in Q23 | Aktuell |
|---|---:|---:|---:|---:|
| 512, 768 | 512 | 768 | 104.858 | 0 |
| 384, 768 | 384 | 768 | 209.715 | 0 |
| 512, 640, 768 | 512 | 640 | 0 | 0 |

Die ersten beiden Zeilen erfordern verschiedene Gewichte für
dieselbe obere Lage. Die erste und dritte Zeile erfordern eine
Unterscheidung der oberen Lage bei gleicher unterer. Ein einzelnes
Bit für die Überschreitung oder eine der beiden Höhen allein genügt
nicht. Eine bloße Abfrage der letzten zwei geplanten Höhen kann die
drei Fälle nicht wieder unterscheiden. In der [20-mm-Probe](revised_span.md)
genügt bereits eine einzige nachfolgende Lage für den Verlust.

## Hinreichende Information für das engere Profil

* Nur gültiges Mesh mit positivem Relief, unveränderte Grenzen
  S und T = S + 20 × Relief. Erste Drucklage bei S, weitere
  bestätigte XY-Ablagen auf streng höheren Ebenen. Innerhalb
  einer Ebene beliebig viele Segmente. Keine Materialablage
  während der Bewegung von Z. Identisches Koordinatensystem.
* Die einzige bestätigte Folge P < T ≤ H beim Planen aufbewahren.
  Für S < z < T ist die bisherige Rechnung mit dem normalen
  Schichtpaar ausreichend. Dessen vorherige Lage kann bei diesem
  Profil nicht mehr unter S liegen. Für z ≤ S gelten die
  bisherigen Regeln. Bei z ≥ T nur für z = H das aufbewahrte Paar
  verwenden. Ohne Paar oder auf einer höheren Lage ist ECMP null.
* Bei z = H ist der Faktor im Tal mit örtlichem Anstieg r gleich
  r × (T − P) / ((T − S) × (H − P)). Für H = T ist das
  mathematisch der volle Faktor. Die [bestehende Reihenfolge](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/BedCompensation.h#L40-L65)
  aus ganzzahligen Produkten und anschließendem binary32 erhalten.
  Ein einziger gespeicherter Q23-Wert reicht bei variierender
  Mesh-Tiefe nicht. Der Z-Sollwert ist vom Grenzpaar unabhängig.

Zwei getrennte int32-Werte kosten zusammen acht Byte pro
Schichtverwaltung, einmalig ohne Vervielfachung in der Queue.
P ≥ H kann ein ungültiges Paar kennzeichnen. Das ist eine
hinreichende Darstellung, keine bewiesene minimale Bytezahl.
Die [regulären Höhen](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/PrintLayers.h#L34-L69)
müssen weiterlaufen. Sie dienen auch dem Abbruch eines Hubs, dem
Erkennen eines neuen Objekts und der [Anzeige](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/UiFormatting.cpp#L726-L737).
Ein falsch verschobener Beginn beeinflusst außerdem den
[Höhenvergleich von Digit Flow](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/PressureFeatures.cpp#L21-L26).

## Regression und Grenzen

[Prüfer](crossing.py) als Modul `parallel.b.crossing` mit dem
[Originalarchiv #3002](deposition.md), aktive Assertions,
C++17. Der [Quelltest](crossing.cpp) verwendet die drei
unveränderten Header PrintLayers, BedCompensation und
ExtrusionCompensation. Für Relief 1, 2, 4, 8, 16, 128 prüft er
jede untere Höhe von S bis T − 1 und jede obere von T bis T + 320.
Dann folgen weitere Lagen H + 160 und H + 320. Jeweils drei
Tiefenproben und drei ausführende Höhen P, H und H + 160.
Die Tiefen 0 und halbes Relief fallen bei Relief 1 zusammen.
Die Referenz ist die Berechnung ohne Vorplanung weiterer Lagen
für denselben Eingabepunkt. Die Varianten sind eine Prüfung des
Datenbedarfs, keine Slicerstatistik und keine Bewegungszeitachse.

Alle **9.187.020** Vergleiche mit dem gehaltenen Paar und passender
Z-Prüfung stimmen einschließlich Z-Ziel und Q23 mit der Referenz
überein. Das letzte geplante Paar allein liefert 2.035.140-mal
null statt eines positiven Faktors. Das betrifft ausschließlich
die obere Lage der Überschreitung.

**Zeitliche Grenze.** Ein vorübergehender Hub über H ohne
Bestätigung darf das Paar nicht verwerfen. Ein auf der Hubhöhe
veröffentlichter Wert kann bei der Rückkehr bis zum nächsten
[periodischen Abgleich](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/BedMesh.cpp#L58-L92)
fortgelten. Auch ein Tick unmittelbar vor dem Erreichen von H
kann einen anderen Faktor liefern. Bei k betroffenen positiven
XY-Grundbuchungen und normaler ECMP kostet dieser Zeitversatz bei
sonst gleichen Buchungen höchstens ⌈k × 419.431 / 2²³⌉ Schritte
einschließlich Restwirkung. Die Zahl k ist separat zu begrenzen.
Ein Paar sichert nur den jeweils neu berechneten Wert.

Bei Z-Reset, Objektwechsel, Änderung des Reliefs oder der Grenzen,
Abbruch einer Veröffentlichung oder echter Abwärtsfolge muss die
Zuordnung neu geprüft werden. Keine Übertragung auf gleichzeitige
XYZ-Ablage oder auf vorgeplante neue Objekte mit anderen Grenzen.
