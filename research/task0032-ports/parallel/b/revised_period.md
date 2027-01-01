# Letzte Ausblendlage nach Umstellung auf positive XY-Deposition

**Der Vorlauf kann der laufenden Schicht weiterhin den letzten
Zuschlag nehmen.** Wechselt der Faktor zwischen den ersten beiden X-Schritten, sind
es über die gesamte X-Linie 35 statt 36 E-Nettoflanken. Nach Bedienung der Rückpulse sind
Restauftrag und Vorhalt in beiden Fällen null.

**Nur Diagnose.** Die Workflows Arduino #3001 und Native #1437
sind fehlgeschlagen. Arduino meldet einen Fehler im Hosttest
`task0032-refill-arrival`. Bei Native ist der Vergleich fehlgeschlagen
und `build-comparison.json` im Archiv leer. Die
[festen Prüfsummen](revised.py) identifizieren die verwendeten
Archive und die X44-Programme. Eine Abnahme ist damit ausgeschlossen.

Prüfziel `28e1858993da11ef2d3a5470f8c3ee63fc26de21`,
RF2000-X44. Der [geänderte Buchungspfad](https://github.com/Nibbels/Repetier-Firmware/blob/28e1858993da11ef2d3a5470f8c3ee63fc26de21/Repetier/StepExecutor.cpp#L1011-L1024)
begrenzt ECMP auf positive E-Schritte in XY-Fahrten der Queue.
Die [periodische Gegenprobe](contour_period.md) umfasst genau eine
solche Fahrt. Ihre Schichtgrenzen sind 2.560 und 2.880 Schritte,
der nächste Zielwert ist 3.200. Während des Versuchs bleibt
die ausgeführte Z-Position 2.880.

## Wiederholte Zeitfenster

Die gewählten Eingaben sind X65,25 E0,125 F150, danach Z2,50 bei
unverändertem E, dann X65,50 E0,25 F150. Die letzte Linie wird früh
nach dem vierten Aufwärmeintrag oder spät erst nach der ersten
X-Linie angenommen. Beide X44-Programme liefern dieselben Werte.

| Ereignis | Früh | Spät |
|---|---:|---:|
| ECMP vor der ersten X-Flanke | 419.430 | 419.430 |
| ECMP nach Dienst für COMPB 125 | 0 | 419.430 |
| Grundbuchungen mit Zuschlag | 1 von 35 | 35 von 35 |
| Motorstand vor sechs Rückpulsen | 41 | 42 |
| Netto nach Rücklauf | 35 | 36 |
| Verbleibender ECMP-Rest in Q23 | 419.430 | 6.291.442 |

Der erste produktive Timer1-Aufruf braucht auf beiden Bildern
1.749 Takte. Das sind drei Takte mehr als in der früheren
Zeitrechnung. Der lokale Ansatz für den Dienst der sieben
offenen E-Schritte einschließlich sechs Schritten Vorhalt steigt
damit auf 23.861 von 27.784 verfügbaren Takten. Die Marke bei
512.000 bleibt zwischen den X-Terminen 484.216 und 526.323.
Für den periodischen Dienst verbleiben 14.323 Takte. Er benötigt
früh 2.839, spät 7.201. Auch die geprüften Aufrufe des Dispatchers
und die eingeplanten PWM-Anteile passen weiterhin in ihre Fenster.

## Für A und D

Für einen durchgehend positiven XY-Druckzug ist die Anzahl der
Grundbuchungen **bis zum wirksamen Faktorwechsel** entscheidend.
Der Z-Auftrag allein bestätigt die folgende Schicht noch nicht.
Der erste positive Druckauftrag auf der neuen Höhe bestätigt sie
beim Planen. Erst die Neuberechnung veröffentlicht den neuen Faktor.
Die Berechnung verwendet damit bereits das neue Schichtpaar für die
noch laufende vorherige Schicht.

## Kontrollen

* Die [acht kurzen Druckaufträge](contour_input.md) führen bei
  absolutem E ab 32.768 mm weiter zu den vier inneren Halten nach
  G1 Nummer 1, 3, 5 und 7. Ab 0 und 16.384 mm gibt es keinen
  inneren Halt. Alle drei Varianten schließen mit vier
  E-Nettoflanken.
* Beim [achtlagigen Lauf](contour_edges.md) stimmen die
  vorzeichenrichtigen X-, Y- und Z-Bilanzen an allen 40 Zielen.
  Bei 15 von 32 Ecken unterscheidet sich die lokale E-Ausgabe je
  nach Nachschub um bis zu drei Schritte. Der Vorhalt erklärt
  jede Differenz. Die Gesamtzahlen bleiben bei 150 vor und 89
  zurück bzw. 151 vor und 90 zurück. Beide Varianten schließen
  mit 61 Nettoflanken und einem Viertelschritt Rundungsrest.

## Nachprüfung

[revised_period.py](revised_period.py) als Python-Modul
`parallel.b.revised_period` mit dem zugehörigen Quellbaum und den
beiden Originalarchiven. Das Modul prüft ausschließlich die neue
Fassung. Es verwendet die Eingabefolgen, Auswertungen und
Zeitannahmen der verlinkten Versuche. Dekodierte G1, Interruptdienste
und periodische Aufrufe werden separat ausgeführt. Die Timerachse
projiziert OCR1A-Werte und eine ununterbrochene COMPB-Folge auf
einen gemeinsamen Ursprung. Es gelten weiterhin die Einschränkungen
für UART, zusätzliche Last und reale Interruptverschachtelung.
