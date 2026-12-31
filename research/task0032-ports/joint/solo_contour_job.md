# RF2000-X44 · Wiederholte Kontur im AVR-Modell

[Das Testprofil](solo_contour_job.py) wiederholt 16 Schichten mit
je zwölf kurzen Bewegungen. Die vier Ecken liegen in jeder Schicht
an denselben Sollkoordinaten. Drei Teilstücke pro Seite fordern
sowohl gerade Übergänge als auch Richtungswechsel. Die Bahn ist
1,56 × 1,23 mm groß. Sie dient zum Vergleich von Schrittbilanzen
im Modell. Die Druckbarkeit eines realen Bauteils ist damit offen.

* Die Startposition ist X9,40 Y0 Z0,20 nach dem bisherigen
  [Vorlauf](../solo_endpoint_print.md). Die erste Kontur beginnt
  bei Y1,27. Auf der flachen Zelle beginnt sie bei X9,40, auf
  der geneigten Zelle bei X33,17. X und Y haben 152,38 Schritte/mm.
* Die Höhe wächst um 0,12 mm pro Schicht bis Z2,00. Bei 1.280
  Schritten/mm sind das 153,6 Schritte pro Schichtwechsel. Der
  Vergleich muss die absolute Sollhöhe runden. Pauschal 154
  Schritte zu addieren ergäbe am Ende sechs Schritte zu viel.
* Pro XY-Teilstück steigt der absolute E-Wert um 1/64 mm.
  Bei 280 Schritten/mm sind das 52,5 Schritte pro Schicht und 840
  insgesamt vor möglichen Flusskorrekturen. Das Ergebnis kann
  zwischen aufeinanderfolgenden Schichten um einen Schritt wechseln.
* Das [V2-Fenster](../solo_endpoint_binary.py) erlaubt fünf offene Pakete.
  Hier belegen sie höchstens 110 von 127 Bytes. Für jede Lage
  bleiben die Pakete unverändert. Bei der Pause in der Mitte wartet
  der Sender vor dem 105. Paket N119 zusätzlich 500 ms ab dem
  späteren Zeitpunkt von Leitungsende und Kreditfreigabe. Der zusätzliche Lauf
  `mesh-drain` wartet stattdessen 1.000 ms vor N39 auf der zweiten
  Schicht, während die BedMesh-Korrektur noch wirksam ist.
  Bei `mesh-z` liegt die Sekunde vor N30, dem ersten XY-Zug nach
  dem Anheben auf Z0,32. So lässt sich prüfen, ob eine offene
  Z-Korrektur bei leerer Queue noch ausgegeben wird. Der Vergleich
  `mesh-overlap` verkürzt diese Pause auf 852 ms. Das erste neue
  Paket soll noch während der offenen Nachführung eintreffen. Erst
  am Ende folgen M400, M114 und die Rücknahme des Heizziels.

[Die Tests](solo_contour_job_test.py) prüfen alle Ecken und Höhen,
die absoluten E-Werte, die Zeilennummern, die Feldmasken und beide
Fletcher-Summen. Sie binden die 4.546 bzw. 4.564 Bytes an je eine
Prüfsumme. Die Firmware läuft bei der reinen Eingabeprüfung noch
nicht.
