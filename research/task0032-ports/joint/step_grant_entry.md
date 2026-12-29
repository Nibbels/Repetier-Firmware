# X44 · Timer1-Eintritt vor der unterbrochenen Heizfreigabe

Erreicht der alte Timer1 im [regulären Bewegungspfad](../solo_tx_print.md)
die Stelle `0x2d216` (STEP), genügen vom Auswahlzeitpunkt bis zum ersten
NOP bei `0xe7a4` **196 Takte**. Ohne Aufruf der Fehlerabschaltung bei
`0xe604` sind es 170. In beiden Zahlen sind die acht Takte für Eintritt
und Vektorsprung im [wachen Betrieb](timer.md) enthalten. Der Test bei
`0xe638` hat auf diesem Weg das Terminalbyte null gesehen.

[Die Prüfung](step_grant_entry.py) schneidet aus dem Timer1-Graphen
von Arduino #2995 die mit den MOVING-Zweigen verträglichen Wege zu
STEP aus. Bis zur ersten Öffnung ist der Eintritt gesperrt. Ab dort
bleiben die bisherigen Zugriffs-, Objekt-, Stack- und Registerbedingungen
für die verschachtelten Dienste erforderlich. Insbesondere dürfen
die indirekten Zugriffe die hier gelesenen Bewegungszustände nicht
verändern.

* Alle Wege lesen bei `0xe87a` das Byte der Direktfahrt. Sowohl der
  Test bei `0xe888` als auch der bei `0xe8b6` verlangt im verwendeten
  Zweig null. Der andere Schreiber der verschachtelten Interrupts bei
  `0x2223a` kann nur 3, 8, 9 oder 10 schreiben. Die Direktfahrt muss
  also schon am Eintritt null sein.
* Ein gesetztes Terminalbyte bei `0xe638` würde vor der ersten
  Öffnung eine erfolgreiche Abfrage des mechanischen Rückzugs
  bei `0xe6f4` erfordern. Bei Direktfahrt null führt `0xe58e`
  jedoch zum Rückgabewert null. Die Rückkehr aus Timer1 würde vor
  STEP erfolgen.
* Das unveränderte Terminalbyte null erzwingt bei `0xe884` die
  erneute Abfrage von Stoppbremsung und Pause. Für STEP müssen
  beide frei sein. Die frühe Abfrage ab `0xe718` würde dieselben
  Werte lesen. Damit kann `0xe730` die Restzeit zwischen den beiden
  Vergleichen bei `0xe716` und `0xe7c4` nicht löschen. Der zweite
  Vergleich verlangt null, also überspringt schon der erste die
  Abfrage.

Die Gegenrechnung lässt zunächst alle Zweige des Eintritts offen und
ergibt 374 Takte. Allein mit der Restzeit null bleiben 239, zusammen
mit dem Terminalbyte null die genannten 196. Erst der getrennte
Ausschluss der Abschaltung bei `0xe604` spart die letzten 26 Takte.
Zusätzlich verwirft der Prüfer neun veränderte Operanden.

Aufruf mit den [Eingaben](../solo_auto.md#wiederholen) und aktivierten
Assertions in `research/task0032-ports`.

```sh
python3 -B joint/step_grant_entry.py "$W/source" "$W/2995.zip"
```

Der Befund setzt den verknüpften Build und den genannten Bewegungspfad
voraus. Er liefert keine allgemeine UART-Freigabe. `releaseProof=False`.
