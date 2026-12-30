# X44 · Empfang nach der dritten E-Buchung und im Bremsabschnitt

**Die UDR0-Frist gilt unter den gebundenen Bedingungen bis N49.**
Die vier Sendefolgen umfassen bis dahin jeweils 770 V2-Bytes
ab N15. Der [Prüfer](wait_rxbrakespan.py) erweitert die
[Rechnung bis N46](wait_rxcruisespan.md) in zwei getrennten
Zeitfenstern. C ist 120.474.342 auf Arduino #2995.

| Abschnitt | Erstes Byteende ab C | Abgedeckt bis | Erste Lesung | Zweite | Dritte |
|---|---:|---:|---:|---:|---:|
| N47 und N48 | 2.717.326 | 3.025.973 | 1.253 | 1.511 | 1.650 |
| N49 | 3.264.773 | 3.307.643 | 1.079 | 1.337 | 1.476 |

Die Lesezeiten zählen ab dem ersten Ende einer zusammenhängenden
Folge. Die beiden Abschnitte setzen die [Rückkehrpunkte](wait_rxlatercuts.md)
nach X705 bzw. X986 voraus. An beiden ist COMPA bereits gesperrt.
Die vier Spuren enthalten im Zwischenraum nach dem Ende von N48 bei
+2.941.651 kein weiteres Byteende bis N49. Nach N49 bei +3.278.213
folgt erst N50 ab +3.622.829.

* Vor dem ersten Fenster ist der Dienst aus X702 am gebundenen
  Schnitt erledigt. Das erste mögliche Flag von X913 bei
  +3.027.893 lässt beide Pakete einschließlich der Reserve von
  1.919 Takten auf dem Wiederverwendungsweg. Bei B27552 sind
  498 und mit O7517 insgesamt 578 Takte möglich.
* Das zweite Fenster liegt nach X986 und vor dem
  [frühesten X1052](wait_rxbraketimer.md) bei +3.309.563.
  Hier passt das Paar B27688 und O7551 mit 350 Takten hinein.
  Ein einzelner COMPB kann dagegen 404 Takte benötigen.
  Der Prüfer verwendet vorsorglich 404 auch für zwei Dienste.

Mit den bisherigen Voraussetzungen für den Normalbetrieb bleiben
die [Heiz- und Fortschrittsfristen](wait_rxcruiselease.md) gültig.
Ab der [ersten Rückkehr nach B27370](wait_rxcruisecut.md) steht
der Druckzähler auf null. Auch mit B27566 bei +2.777.818 gilt
der [enge Vordergrund](wait_rxcruisefg.md) bis vor B27761.
Die beiden Timer1-Varianten liefern in beiden Fenstern dieselben
gemeinsamen Kosten wie bei N45. Andere zeitliche Lagen oder eine
noch laufende E-Ausgabe erfordern eine eigene Rechnung.

Die vier Referenzspuren und die acht Ergebniszeilen in der Reihenfolge
von `PINS` ergeben für `WAIT_RXBRAKESPAN` einschließlich LF den
SHA-256-Wert `103f88083b95811a15e189fd559858082bfc8297685c1de75e51a8a00b0b29b6`.
[Grenztests](wait_rxbrakespan_test.py) prüfen auch überlappende
Schnitte und einen teureren Einzeldienst.
