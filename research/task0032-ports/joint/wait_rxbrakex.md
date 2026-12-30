# X44 · Timer1 an der Bremsgrenze X913 bis X1051

**Die 139 Schritte brauchen höchstens 2.197 eigene Takte auf dem
langen und 2.088 auf dem kurzen Weg.** Das gilt für alle ganzzahligen
wirksamen Austrittsraten e von 0 bis 14.939. Die Ankerlesung beginnt
nach 575 bis 629 eigenen Takten. Die Zeit der eingeschobenen Dienste
kommt hinzu.

Der [Prüfer](wait_rxbrakex.py) übernimmt die Bedingungen der
[Konstantfahrt](wait_rxcruisex.md) für N15 auf Arduino #2995.
Eintrag und Auftragsgeometrie bleiben erhalten, die Intervallskala
bleibt null, der Zielwert 14.939. Es gibt keine direkte Bewegung,
Bremsanforderung, Pause, Sperre oder Änderung der Z-Korrektur.
Die planmäßige Verzögerung am Segmentende ist im Modell enthalten.

## Warum Nachplanung die Reservierung nicht ersetzt

* N15 ist weder Wiederholung noch Rasterübergang. N16 kehrt die
  X-Richtung um. Bei der [Aktivierung](wait_rxwakesuccess.md)
  entsteht für einen nutzbaren Anschluss die Reservierung e².
  Ohne positiven nutzbaren Anschluss ist sie null.
* `initializeQueuedPath` fixiert beide Enden. Die Nachplanung
  eines neuen Eintrags verlangt mindestens drei veröffentlichte
  Einträge. Vor dem Schreiben prüft sie die Zahl unter
  Interruptsperre erneut. Die Ersetzung einer Wiederholung schützt
  ebenfalls die ersten beiden Plätze. Eine Rastererweiterung
  prüft für den ersten Vorgänger mindestens vier Plätze, mit
  jedem weiteren erhöht sich die Mindestzahl um eins.
* Für den Zeitnachweis zählt die bei der Aktivierung gespeicherte
  Energie. Der Prüfer bindet die fünf Gruppen direkter Schreibstellen
  für `0x0792…0x0795` an Initialisierung und Segmentende. Keine
  liegt in der laufenden Bewegung. Das Bremsmerkmal bei `0x078f`
  löscht die Initialisierung bei `0x2cec2`. Erst `0x2ac3e` setzt
  es wieder. Die Aussage setzt gültige Queue- und Speicherobjekte,
  exklusive Schreiber und einen ununterbrochen aktiven Eintrag
  voraus. Die Rechnung umfasst auch Raten, für die keine konkrete
  Vorgeschichte nachgewiesen ist.

## Energien und Wege

Für die beim Eintritt in Schritt k vorliegende Energie gilt

`E(k) = min(14.939², e² + (1.402 − k) × 457.140)`.

Bei X913 liegt E(k) noch an der Höchstgrenze. Ein Schritt später
bleibt die Bremsgrenze gleich oder liegt höchstens 457.140 unter
der bisherigen Energie. Die Multiplikation verwendet höchstens
488 Restschritte und auch mit e² bleibt die Summe unter 2³¹.
Daraus folgen drei zugelassene Wege.

* Für e = 14.939 ist der gespeicherte Abstand weiter verwendbar.
* Für kleinere e berechnet `0x2aad0` die Grenze, solange das
  Bremsmerkmal fehlt. Der Zielwert ist die Höchstenergie. Die
  begrenzte Fortschaltung erreicht das Minimum aus Ziel und
  Grenze direkt. Die Differenz passt in eine Absenkung. Bei
  Gleichheit setzt sie ebenfalls das Merkmal.
* Danach genügt die Subtraktion von 457.140 bei `0x2cd78`.
  Die ausgeführte Rate sinkt bei jeder echten Absenkung.
  So kann ein Vergleich gleicher aufeinanderfolgender Raten
  nur innerhalb der Konstantfahrt eintreten.

Die kleinste nächste Energie ist 350 × 457.140. Für alle
Wurzelaufrufe liegt sie damit im schnellen Bereich ab 2²⁴ und
unter 2³⁰. Der Vergleich bei `0xddb8` führt über `0xddc6` nach
`0xd2c0`. Auch die Wurzelsumme bleibt größer als 8.192. Der
zum Anker addierte Abstand liegt zwischen 1.072 und 1.265.
`period(k)` bestimmt die beiden Grenzen über die Endwerte des
monotonen Ratenbereichs. Der Anstieg des tatsächlichen TOP durch
den abschließenden Schutz bleibt davon unabhängig.

## Messpunkte und Gegenproben

| Messpunkt ab Auswahl | Lang | Kurz |
|---|---:|---:|
| Vorläufiger TOP fertig | 163 | 163 |
| X-Pulsbefehl | 546–600 | 546–600 |
| Anker | 575–629 | 575–629 |
| Letzte Öffnung spätestens | 1.982 | 1.981 |
| TCNT1-Probe spätestens | 2.082 | 1.982 |
| OCR1A fertig spätestens | 2.096 | 1.996 |
| RETI fertig spätestens | 2.197 | 2.088 |

Die E-Phase sinkt von 558 auf 2. Es entsteht keine Buchung.
Der Prüfer lässt die zusätzliche COMPA-Öffnung zu, ohne sie für
RX einzuplanen. Er prüft zehn wirksame Austrittsraten, je zwei
künstliche TCNT1-Verschiebungen und alle 139 Schritte. Die 2.780
Proben bestätigen die einzelnen Graphkanten und die Zustände.
Die Obergrenzen ergeben sich aus den vollständigen Graphen über
allen zugelassenen Zweigen.

Bei e = 987 liegt die erste kleinere Energie nach X915 an. Nach
X986 bleiben 416 Schritte. Für die nächste Grenze stehen dann
987² + 415 × 457.140 = 190.687.269 bereit. Die aktuelle Rate
beträgt 13.825 und die vorbereitete 13.808. Die E-Phase ist 262
bei Saldo und Vorhalt null. Diese Probe legt e für andere
Vorgeschichten nicht fest.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxbrakex_test joint.wait_rxcruisex_test
python3 -B joint/wait_rxbrakex.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`89886a6a4176213d96ad04dcadc5346abca78d96fd5f583ef700ffa2e0db3f62`.
Die [Tests](wait_rxbrakex_test.py) prüfen Rundung, Bremseinsatz
und Eingabegrenzen. Keine Hardwarefreigabe.
