# X44 · Durchgehende Wartezeiten mit mehreren E-Buchungen

Der [Prüfkern](wait_rxforktrain.py) erweitert die
[Rechnung je Paket](wait_rxnextjoint.md) auf zusammenhängende
Folgen von bis zu 154 Bytes. Die Eingaben sind die Timer1-Pfade,
Vordergrundkosten und die Termine der betreffenden Folge. Der
Prüfkern allein trifft keine Aussage darüber, ob diese Pfade und
Termine in einer Fahrt gelten.

## Wiederholte Buchungen

In der positiven Konstantfahrt kann mehr als ein Timer1 einen
E-Schritt buchen. Vor jeder Buchung muss die vorige Folge
abgeschlossen sein. Die Terminprüfung muss jeweils mindestens
2.470 Takte zwischen A-Auswahlen sichern. Damit kann innerhalb
einer Wartezeit von bis zu 1.886 Takten zur letzten Auswahl
höchstens ein A-Dienst stören, auch bei 231 Takten Übertrag.
Jeder positive Puls muss [im buchenden Timer1](wait_rxpostpulse.md)
liegen. Für dessen Abschaltung darf ein alter Timer1 zurückkehren
und ein neuer vor RX beginnen.

Für die erste Lesung mit Abschaltung und beiden Timer0-Diensten
wird die [Dreifachverdrängung](wait_rxleveltail.md) für jedes
verbleibende Paar überprüft. Die zusätzliche Begrenzung auf
Pfade ab der ersten Buchung gilt nur bei dieser Abschaltung.
Die vorausgesetzte positive A-Auswahl lag dann bereits vor dem
Byteende. Ihr Timer1 oder ein späterer kann zurückkehren.
Die früheren Pfade bleiben in den allgemeinen Preisen enthalten.
Fehlt der Vorgänger eines benötigten B-Termins, weicht sein Preis
ab oder liegt die mögliche A-Auswahl vor dem Eingang, bricht
die Zuordnung ab.

## Kontrolle an der Paketgrenze

Solange die vorige Lesung noch aussteht, bleibt die Uhr auch
beim nächsten Paket auf das erste Byteende bezogen. Gleichheit
der Lesung mit dem neuen Byteende zählt zum selben Durchgang.
Bei der unabhängigen Kontrolle wird außerdem jedes Byte mit der
eigenen 1.279-Takte-Grenze verglichen. Der [Grenztest](wait_rxforktrain_test.py)
verbindet dafür Byte 22 und 23 mit einer Lesung genau auf dem
nächsten Byteende. Er verwirft auch ein fehlendes letztes
Timerpaar und eine um einen Takt zu frühe zweite A-Auswahl.

```sh
python3 -B -m unittest joint.wait_rxforktrain_test
```
