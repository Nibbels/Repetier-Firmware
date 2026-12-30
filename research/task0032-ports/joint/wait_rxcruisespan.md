# X44 · UDR0 über B27456 bis einschließlich N46

**Die erste Lesung braucht höchstens 1.259 von 1.279 Takten.**
Die zweite und dritte Lesung folgen spätestens nach 1.517 und
1.656 Takten ab dem ersten Byteende einer zusammenhängenden Folge.
Damit sind unter den folgenden Bedingungen 704 V2-Bytes ab N15
in den vier Referenzfolgen auf Arduino #2995 erfasst.

## Anschluss an N44

Der [Vorlauf](wait_rxnextspan.md) deckt das letzte Byte von N44
bei C + 1.756.465 ab. C ist 120.474.342. Vor dem ersten Ende
von N45 bei +2.323.713 liegt kein weiteres Byteende. Am
[Schleifenkopf nach B27370](wait_rxcruisecut.md) ist die
Temperaturverwaltung abgeschlossen. Der [Vordergrund](wait_rxcruisefg.md)
bei belegtem Ring und E0 mit 190 und 210 °C kostet bis zu den
ersten fünf Öffnungen 170, 171, 173, 175 und 177 eigene Takte.

Für das Ende der ersten COMPA-Folge gibt es zwei hinreichende
Bedingungen. Für beide bleiben der abgeschlossene Temperaturdienst
und die Zustandsbedingungen des Vordergrunds erforderlich.

1. Im gebundenen Bild bei +2.245.911 ist X457 abgeschlossen, der
   E-Saldo ist null und COMPA gesperrt. Bis X702 fehlt die nächste
   Buchung. Diese Variante braucht keine zusätzliche TX-Mengengrenze.
2. Auch ohne den genauen X-Stand liefert die
   [Blockrechnung](wait_rxsecondgap.md) unter ihrer Grenze von
   512 TX-Diensten das Ende bis +2.321.960.

[Vor X702](wait_rxcruisetimer.md) sind beide Timer1-Längen,
X488, X489 und der Wiederverwendungsweg zugelassen. Frühestens bei
+2.573.249 ist die nächste E-Buchung möglich. Der Prüfer reserviert
1.919 Takte und deckt damit Byteenden von +2.323.713 bis
+2.571.329 ab. N45 endet bei +2.337.153, N46 bei +2.540.784.
Erst das erste Ende von N47 bei +2.717.326 liegt außerhalb.

## Gemeinsame Rechnung

Die zulässigen Raster- und Bewegungsbedingungen der verlinkten
Nachweise gelten weiter, insbesondere gültige Heizvergleiche,
normale ADC-Folge, neutrale Skala, kein Stopp und keine direkte
Fahrt. Ein alter Timer1, seine Rückkehr, der Pflichtbefehl und
ein frischer Timer1 sind gemeinsam eingerechnet. Bei null bis vier
verdrängten Öffnungen genügen 555, 557, 558, 734 und 791 eigene
Takte. Auch die älteren Pfade vor X457 sind enthalten.

Ab einem Byteende sind bis zur letzten zulässigen RX-Auswahl
1.919 − 33 = 1.886 Takte verfügbar. Die [Antwortzeiten](wait_rxcruisetimer.md)
erlauben einen Rückgriff um bis zu 2.109 Takte auf ältere Flags.
Die gesamte Spanne von 3.995 liegt unter 4.096 − 64. Somit passen
höchstens ein COMPB und ein Überlauf hinein. Falls beide stören,
müssen ihre Flagzeiten 64 Takte auseinanderliegen.

Der [Kalender](wait_rxcruisegrid.md) liefert höchstens 504 für
einen Dienst und 584 für ein Paar. O7493 bei +2.327.194 und
B27456 bei +2.327.258 liegen zwischen dem sechsten und siebten
Byteende von N45. Der Prüfer lässt den vollen Paarpreis sogar bei
jeder Lesung zu. Die erste kostet höchstens
84 + 558 + 584 + 33 = 1.259 Takte. Für Folgelesungen kommen je
82 Takte für den älteren RX hinzu und die Öffnungsnummer steigt.
Vor dem vierten möglichen Ende ist die Folge abgebaut.

Der [Prüfer](wait_rxcruisespan.py) erwartet die vier Spuren und die
neun markierten Ergebniszeilen in der Reihenfolge von `PINS`.
SHA-256 von `WAIT_RXCRUISESPAN` samt LF
`41cd27c8c45808cd3432f01841d81db43221ec40cabb94bb30ba1eb53f86faa0`.
Die [Grenztests](wait_rxcruisespan_test.py) prüfen auch ein
zusätzliches Taktrisiko und die Gleichheit am nächsten Flag.
Die 20 Takte Reserve gelten für diese Rechnung. Eine allgemeine
Freigabe für den Druckbetrieb folgt daraus nicht.
