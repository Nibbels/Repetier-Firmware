# X44 · Vom binären G1 zur Länge in der Queue

**Die vollständigen Bewegungssegmente des V2-Profils haben mindestens
30 Primärschritte und eine geplante Höchstrate von mindestens 26 Schritten/s.**
Das liefert die Längen- und Ratengrenzen der [Timer1-Rechnung](wait_activeamort.md).
Für positive innere Wurzeln bleiben die dort genannten Bedingungen
an Energie und Aktivierung erforderlich. Die geplante Höchstrate gibt
keine Mindestgeschwindigkeit des Druckers vor.

## Geltungsbereich

Arduino #2995, gültige Objekte, ungestörte Verarbeitung der [V2-Daten](wait_job.py)
ab N15. Zu Beginn ist die Bewegung aus dem Vorlauf abgeschlossen,
der letzte X-Zielwert des Planers beträgt 1.432 Schritte und E steht
logisch auf null. Die G1 bis zur betrachteten Stelle werden in Reihenfolge
einmalig mit den dekodierten X-, E- und F-Werten zugelassen. Keine
weiteren Erzeuger, keine Änderungen der Koordinaten oder der Kalibrierung.

* Absolute Koordinaten in mm, X-Arbeitsoffset null, Wobble aus,
  keine Begrenzung am Software-Endschalter. Y und Z des Planers
  bleiben unverändert. Eine separate Z-Korrektur ist erlaubt.
* X mit 152,38 und E mit 280 Schritten/mm, zugehörige Kehrwerte in
  binary32. E zulässig, effektiver Flussfaktor positiv und höchstens
  vier. Gültiger E-Rest im halboffenen Intervall [−0,5, 0,5).
* Positiver ganzzahliger Vorschubmultiplikator, zulässige
  Achsvorschübe für X und E mindestens 1 mm/s. Reguläre Queue,
  kein vorzeitiger Abbruch oder Wiederanlauf.

## Länge und Wiederholung

`stageModalCoordinate` löscht bei absolutem X die Jog-Referenz.
`prepareDestinationSteps` rundet das jeweilige absolute Ziel.
`prepareQueueMove` bildet die Differenz zum letzten zugelassenen Ziel
und speichert den neuen Endpunkt. Die 256 Differenzen ergeben
**einmal 1.402, 133-mal 30 und 122-mal 31**, zusammen 9.174.
Selbst mit maximalem Fluss liegt die Anforderung je E-Zuwachs unter
14,5 Schritten. Nach Runden und einmaliger Restkorrektur bleiben
höchstens 15. X ist damit strikt primär. `setSegmentGeometry`
schreibt den Betrag der X-Differenz als `stepsRemaining`.

Bei gesetztem Bewegungsbit ab `0x229d6` führen beide Veröffentlichungswege
über Geometrie, Planprüfung und Lookahead. Der lokale Aufrufgraph schließt
eine zweite Ausführung der Geometrie und der Bewegungsveröffentlichung
im selben Auftrag aus. Der Aufruf bei `0x22ed6` legt nur Warteeinträge
ohne Bewegung an. Die Bewegung geht entweder über `0x23292` in einen
neuen Platz oder setzt bei `0x234d6` das Wiederholungsbit des Vorgängers.
Abweichende Deltas im 16-Byte-Vergleich oder ein auf weniger als drei
Einträge gesunkener Füllstand schließen die Wiederholung aus.
`FLAG_REPEAT_DONE` lässt sie nur einmal zu und der Zähler erhält
erneut dieselbe Primärlänge. Die vierzig Plätze können daher bis zu
achtzig Segmente darstellen.

## Warum auch die Höchstrate ausreicht

Für jede der drei Längen n prüft der [Prüfer](wait_activesize.py)
die obere Grenze n/32 mm für alle Achsdistanzen und die Planerlänge.
Beim schnellen Wurzelverfahren reicht der mögliche Ausgangsexponent
einschließlich Übertrag, unabhängig von der Interpolation. F5880 liefert
schon bei Multiplikator eins mehr als 0,95 mm/s. Unterhalb von 250.000
Takten kann die Korrektur bei niedriger Belegung die Dauer höchstens
auf 750.000 erhöhen. Damit bleiben Anforderung und Achsenintervalle
unter 600.000 Takten pro Schritt. Beide Berechnungen des ganzzahligen
Quotienten liefern mindestens ⌊16.000.000 / 600.000⌋ = 26.
Eine angewandte Nachschubgrenze beginnt bei mindestens 8n und zieht
höchstens ein Achtel ab. Für 1.402 greift sie gar nicht.

## Kontrolle am verknüpften Programm

Der Prüfer führt jedes Paket vom Leser bis nach der Veröffentlichung
in der vorbereiteten Umgebung aus [wait_preheat](wait_preheat.md) aus.
Zwischen Aufrufen übernimmt er Queue, Zielkoordinaten, Planerzustände
und Nachschubfilter. Beim ersten Aufruf übernimmt er den [AVR-Wert von X9.4](wait_activeascii.md)
mit den Bits `0x41166667`. Der Vergleichslauf mit `0x41166666`
liefert dieselben Schritte, Wiederholungen und dieselbe kleinste
Höchstrate. Bei voller Queue entfernt er den ältesten Platz
synthetisch. 252 neue Plätze und vier Wiederholungen bei N57, N141,
N223 und N265 ergeben alle 256 erwarteten Längen. Die kleinste
beobachtete Höchstrate von 1.383 gilt nur für diese vorbereitete Folge.
Kein zeitgetreuer Ablauf und kein Beleg der genannten Anfangsbedingungen.

Ein abweichendes Paket erzeugt tatsächlich einen Einzelschritt.
Auch ein beliebiger Ausfall von Befehlen ist nicht abgedeckt.
Bei Auslassung von N15 bis N60 stimmt X bei N61 mit dem Vorlauf
überein und E könnte allein übrig bleiben. Die [Tests](wait_activesize_test.py)
prüfen diesen Sonderfall, verkürzte Ziele und Raten. Sechs geänderte
Operanden müssen am verknüpften Bild scheitern.

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und Quellstand `1b16d032`. Bei einem vollständigen Quellbaum als
erstem Argument kann das dritte entfallen.

```sh
python3 -B -m unittest joint.wait_activesize_test joint.wait_activeamort_test
python3 -B joint/wait_activesize.py "$W/source" "$W/2995.zip" "$W/Csrc" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt Kennung und LF
`75155df545ecd76a124e7078f324b9dc282c385e175b20e27b5867ed347f923c`.
Keine Hardwarefreigabe.
