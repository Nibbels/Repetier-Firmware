# X44 · Timer1 und COMPA von X1555 bis X1676

**Die engste Folge zweier getrennter E-Buchungen hat 202 Takte
Reserve.** Der [Prüfer](wait_rxpostjoin.py) verknüpft die
[Bewegungspfade](wait_rxpostx.md) auf Arduino #2995 mit dem
[Timer0-Kalender](wait_rxpostgrid.md) und den drei
[Vordergrundkurven](wait_rxpostfg.md). C ist 120.474.342.
Der Anschluss setzt die Bedingungen der [Vorgängerrechnung](wait_rxrasterjoin.md)
einschließlich der normalen E-Ausgabe voraus. Für die enge Kurve
ist der Endezeitpunkt der Temperaturverwaltung gesondert nachzuweisen.

| Vordergrund | COMPA bis Auswahl | COMPB bis RETI | Überlauf bis RETI | Timer1 bis Auswahl |
|---|---:|---:|---:|---:|
| Temperaturverwaltung offen | 1.275 | 1.740 | 1.999 | 896 |
| Zusätzlich Bettanforderung null | 1.251 | 1.716 | 1.975 | 872 |
| Eng | 1.053 | 1.517 | 1.777 | 674 |

In der offenen Rechnung genügen für null bis drei verdrängte
Öffnungen 777, 779, 781 und 956 Takte. Das schließt die Rückkehr
aus einem alten Timer1 und den Eintritt in einen neuen ein.
Der Kalender erlaubt höchstens 498 Takte für B und 85 für den
Überlauf. Mit einem angeschnittenen Sperrdienst und dem folgenden
Puls sind für COMPA höchstens zwei Öffnungen und 145 + 231 Takte
nötig. Drei Dienste benötigen mindestens 2.470 Takte. Die höchste
Antwort einschließlich eines angeschnittenen Pulses bleibt mit
1.999 + 231 darunter. B und Überlauf zusammen bleiben unter 4.096.

## Wann die vorige E-Folge beendet ist

* X1548 bleibt auch unter den neuen Preisen weit genug vom
  nächsten Vorhalt entfernt. Bei X1555 endet der erste Puls
  spätestens 192 + 1.275 + 231 = 1.698 Takte nach der TCNT0-Probe.
  Bis RETI bleiben mindestens 1.905 eigene Takte. Bei X1556 darf
  noch ein Sperrdienst ausstehen.
* X1653 kann bei X1654 zusätzlich den ersten Puls offen lassen.
  Die Grundbuchung kann die laufende Freigabe übernehmen oder
  nach dem Sperren neu beginnen. Für die beiden Paare X1555/1556
  und X1653/1654 reichen ab der zweiten Rückkehr höchstens drei
  ganze Intervalle von je 184 + 38 × 64 + 1.275 und abschließend
  145 Takte. Das ergibt 11.818 Takte gegenüber mindestens 26.178
  Takten vor der nächsten Gruppe.
* Für eine einzelne Buchung liefern die [64 Phasen](wait_rxcruisea.md)
  und die drei wirksamen Zieldifferenzen höchstens 5.452 Takte
  von der TCNT0-Probe bis zur letzten Rückkehr. Von X1590 bis
  X1593 genügen schon die vollständigen Intervalle von X1591
  und X1592. Sie liefern 8.124 Takte gegenüber 5.452 + 2.470.
  In allen Gruppen zählt als nächste Grenze spätestens der
  Linienwechsel.

## Reichweite

Mit einer neuen Freigabe je Timer1-Dienst als Obergrenze ergeben
die [Dienstzahlen](wait_rxsecondservice.md) höchstens 13.919 Takte
ab Auswahl. Der Prüfer kontrolliert jeden TOP-Wechsel einschließlich
der offenen Pulsfälle. Aus der bisherigen Untergrenze +5.226.551
für X1555 folgen die frühesten Flagzeiten +5.358.389 für X1585,
+5.483.815 für X1616, +5.605.981 für X1646 und **+5.723.766 für X1677**.
Die Aussagen gelten bedingt bis zum Ende des Bewegungsabschnitts
oder des Kalenders bei +6.779.609, je nachdem, was zuerst eintritt.
Die Lesefristen und der konkrete Anschluss ab N66 sind separat zu prüfen.
Keine Hardwarefreigabe.

Die [Tests](wait_rxpostjoin_test.py) prüfen auch Gleichstand an beiden
Abstandsgrenzen. Wiederholung mit aktiven Assertions und Zeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxpostjoin_test
python3 -B joint/wait_rxpostjoin.py "$POSTX" "$POSTGRID" "$POSTFG" \
  "$RASTERX" "$RASTERJOIN" | sha256sum
```

SHA-256 von `WAIT_RXPOSTJOIN` mit LF
`5320e59c7d0ab8767d83564a220c6c8883b951b838ea0c3350e9e7046611109a`.
