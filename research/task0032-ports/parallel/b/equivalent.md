# Erneuter Bildabgleich und Diagnose auf 137bd167

**Keine Freigabe.** [Arduino #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604/job/164615294004)
lieferte einen erfolgreichen Z-Kettenbericht, scheiterte später im
verschachtelten E-Test. [Native #1439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083509)
und [Simulation #1959](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083546)
bestanden. Die Simulation wurde auf beide Archivprüfsummen und
checkout-sha geprüft. Bezug ist jeweils der Push von
`137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3`.

| Eingabe | Artefakt | SHA-256 ZIP |
|---|---:|---|
| Arduino | 18411340317 | `3dac854bfd8642159b767793d1b2a0063f144e2d002dfe22d7842721815db69a` |
| Native | 18411415141 | `28df25934b4a5a5eb49fd27f35fb826e6ca476f13048c106884ff6849bc6439a` |
| Simulation Phase | 18408868127 | `ae9fbc0717ec257f38e1b7ee5df2d001007799ffa4e2b5ca9294a6805f165ca6` |
| Simulation Kosten | 18409880598 | `931c588af4fd193449f8e204f3aaab3dc307adca48ce47de2ff975984874844d` |

Der [Prüfer](equivalent.py) verlangt je Bauweg dasselbe X44-ELF
und HEX wie in [28e18589](revised.py), die identische Symboltabelle
und denselben disassemblierten Inhalt ab der dritten Zeile.
Zeile zwei enthält den jeweiligen temporären ELF-Pfad. Er bindet
außerdem die zehn Python-Module und Ui.h der Planung sowie die fünf
Module der Zeitrechnung. Die 99.000 bzw. 99.001 dekodierten Einträge
und 1.869 Symbole je Bild stimmen mit den Eingaben der bisherigen
[Diagnose auf 1f6acee1](deposition.md) überein. Verglichen wird je
Bauweg. Ein leeres Fehlerfeld in summary.json betrifft ausschließlich
die darin abgebildeten Prüfungen.

Ab `research/task0032-ports` das Modul `parallel.b.equivalent`
mit aktiven Assertions, dem passenden Quellbaum und den Original-ZIPs
#3003 und #1439 aufrufen. Ohne weiteres Argument prüft es nur die
Bindung. Mit der Gruppe `hop` wurden [alle fünf Folgen](onlyxy.md)
auf beiden Bildern erneut ausgeführt und verglichen. Auch der
fehlerhafte Z-Hub ist weiterhin reproduzierbar.

Die weiteren Gruppen erlauben eine gezielte Wiederholung der
entsprechenden früheren Diagnosen auf diesem Archivpaar.

| Gruppe | Test |
|---|---|
| service, arm | M400, Saldo, Aufwärmen, Neustart und letzte COMPA |
| credit, lines | Untergrenzen im Timer1-Graphen und 513 X-Linien |
| pressure, capacity | Abweisung, Wiederzulassung und reine E-Fahrt |
| mixed, dense, held | Mischfahrten und gehaltener Gegenschritt |
| deposit, layers | Achsen, Vorzeichen und Konturbilanzen |
| span, end | 20-mm-Ausblendprobe bis zur ersten Bahn bzw. M400 |

Diese Übertragung gilt nur für die nachweislich gleichen Eingaben
der jeweiligen Prüfer. Die anderen Ziele, das Verhalten auf echter
Hardware und das Ergebnis eines gesamten Workflows folgen daraus
nicht. Die Vorlagen bleiben auf ihrem ursprünglichen Quellenstand
reproduzierbar.

## Abbruch in der gemeinsamen Prüfung

Der [Aufruf mit vier neuen E-Schritten](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/nested_e_linked.py#L1449-L1465)
erreicht die [strikte ADS-Statusprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/twi_peripheral.py#L48-L71).
Das dritte Byte beginnt bei 2.079.881. Die angenommene Fertigstellung
bei 2.080.000 liegt 119 CPU-Takte danach, im ersten der neun
SCL-Zeiträume zu je 160 Takten. Byteende bei 2.081.321.
Das Modell verweigert ohne explizite Reihenfolge den Statuswert.
Im separaten Test mit anhaltendem Nachschub existiert bereits eine
[Verzweigung für beide Lesarten](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/nested_e_linked.py#L1384-L1413).
Der Abbruch allein belegt weder einen verlorenen Schritt noch eine
bestimmte Statusantwort des Sensors.
