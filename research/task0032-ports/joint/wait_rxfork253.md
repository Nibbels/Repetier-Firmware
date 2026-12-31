# X44 · Die 500-ms-Pause bis zum ersten X-Puls

Der [Prüfer](wait_rxfork253.py) verbindet den [Eingang vor
N238](wait_rxforkwarm.md) mit N253 über B34604 hinweg. Er benötigt
**ein Zeitfenster für das Timer1-Flag der ersten Warteentnahme**.
Für den Referenzhost liegt das Flag bei +31.205.422
ab C = 120.474.342. Der [Phasenversuch](wait_rxforkforward.md)
bestätigt diesen Wert für alle 640 Startlagen. Der Paketstart von
N253 lässt sich im folgenden Zeitbereich frei verschieben.

## Von der ersten Entnahme zur Aktivierung

* Zugelassen sind erste Entnahmeflags von +31.203.000 bis
  +31.215.500. Die [vier Warteeinträge](wait_rxforkwarm.md)
  erzwingen nach der ersten Entnahme drei weitere im Abstand
  von 100.001 Takten. Die verbleibenden Warteeinträge genügen
  schon allein für die abnehmenden Schwellen.
* Vor dem ersten Byteende von N245 bei +31.274.503 hat der
  Referenzhost bei +31.273.223 bereits ACK240 erhalten. Für N238 bis N240
  braucht es drei Übernahmen in zwei Plätze. Die [Befehlsqueue](wait_arrival.md)
  gibt den ersten Platz erst nach der Ausführung von N238 frei.
  Bei regulärer erfolgreicher Verarbeitung ist der erste X-Auftrag
  somit vor der vierten Entnahme veröffentlicht und freigegeben.
  In [updateLookahead](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/Repetier/MotionPlanner.cpp)
  markiert der Planer die neue Zeile vor der Veröffentlichung als
  bereit und löscht die Sperre. Eine Änderung der Austrittsrate
  setzt diese Sperre später nicht erneut. Es gelten weiter die
  fünf Hostkredite, Platz im Softwarepuffer,
  geordnete G1 ohne Abbruch oder Verlust und die übrigen
  Voraussetzungen der Eingangsrechnung.
* Der Ring bleibt damit belegt. Die Aktivierung folgt genau
  400.004 Takte nach dem ersten Flag, hier bei +31.605.426.
  Der Aktivierungspfad benötigt einschließlich Auswahl und
  Unterbrechungen höchstens 11.600 Takte. TOP 47.338 ergibt
  das nächste Flag bei +31.652.765. Die drei späteren
  [Zustandsbilder](wait_rxforkidlearm.md) entfallen.

## Feature und Empfang

B34604 bei +31.605.466 ist das einzige neue Feature bis zur
Schranke für den Puls. Ein Temperatursignal fehlt. Ab dem
Eingangszähler eins erlaubt der [Feature-Dienst](wait_rxnextfg.md)
höchstens zwei Druckproben im Fenster. Die einzigen Z-Meldungen
B34500 und B34562 treffen noch auf dieselbe Zelle mit Korrektur
−5. Die beiden Heizfreigaben vom Eingang genügen. Bis zum ersten
Schritt bleiben E-Schuld und Vorhalt null. Für den Vordergrund ab
dem Feature gelten die sieben Schranken 225 bis 239 einschließlich
sechs Takten Anschnitt. Mit Aktivierung und den bisherigen Grenzen
für Timer1 bleiben 1.317 Takte für B und 1.399 für den Überlauf.

Das erste Byteende muss mehr als einen Rahmen hinter Aktivierung
einschließlich Dienst und möglichem Timer0-Rest liegen. Der Nachlauf
von 1.919 Takten muss vor dem nächsten Timer1-Flag enden. Bei
22 Bytes im 640er Raster lässt dies hier +31.619.066 bis
+31.637.405 für das erste Byteende zu. Ab +31.631.047 ergeben
die 63 [Rangprüfungen](wait_rxforkidlerx.md) **696, 780 und 864**
Takte. Gemessen wurden maximal 258. Der Nachlauf endet
6.359 Takte vor dem nächsten Flag.

## Wie weit sich N253 verschieben darf

Für ein erstes Entnahmeflag W liegt die Aktivierung bei
A = W + 400.004. Das erste Byteende von N253 darf zwischen
A + 13.640 und A + 31.979 liegen. Das ergibt **18.340 Startlagen
je W**. Die beiden Grenzen wandern mit jedem Takt von W um einen
Takt. Die Zeitvorgaben für ACK240, den ersten Empfang von N245
und das Ende des N252-Nachlaufs bei +31.599.255 gelten im
gesamten betrachteten Bereich.

| Gültigkeit für W von +31.203.000 bis +31.215.500 | Erstes Byteende von N253 |
|---|---:|
| Für jedes der 12.501 möglichen W | +31.629.144 bis +31.634.983 |
| Für mindestens ein W | +31.616.644 bis +31.647.483 |

Das Referenzbyte bei +31.631.047 liegt im gemeinsamen Bereich
von 5.840 Takten. Die Rechnung kann deshalb für die Lesefrist
auf die genaue Lage des ersten Entnahmeflags verzichten. Der
Zeitbereich selbst bleibt Voraussetzung. Für die Startlagen am
Rand der Vereinigung muss jeweils die Bedingung zu A gelten.

Der Prüfer untersucht die Vereinigung einschließlich beider
Grenzen. Für jeden Rang und jedes Byte übersetzt er die erste
mögliche Fälligkeit und den ersten Takt nach dem spätesten
Dienstende in Zeiten des ersten Bytes. Zwischen diesen Stellen
bleibt die Liste der möglichen Timer0-Dienste gleich. An den
414 ausgewählten Startpunkten genügen dieselben **696, 780 und
864 Takte** wie bei der Referenz. Die Rechnung prüft auch den
spätestmöglichen Puls und die Heizfreigaben bis dahin. Sie sagt
nicht voraus, welche Startlagen der Host tatsächlich erzeugt.

## Erste steigende Flanke

Der [erste Schrittdienst](wait_rxfirstx.md) läuft hier in positiver
X-Richtung. Die erste E-Buchung aus 4 auf 31 bei Anfangsfehler null
ergibt +1 gegen die alte Richtung −1. Bei aktivem Advance ohne
Entleerung reicht das nicht zum Einschalten von A. Die Zusatzrate
ist null. Der Prüfer schneidet den verknüpften Timer1-Graphen am
X-SBI bei 0x2d65e ab. Die 438 Knoten erlauben 657 bis 717 eigene
Takte einschließlich Eintritt und bis zu zwei Takten für das SBI.
Mit 751 Takten Auswahl und der [Störlast](wait_rxsettle.md)
im 9.000-Takte-Fenster reicht das bis **+31.659.373**.
Die beobachtete erste Flanke bei +31.653.469 dient nur zum Abgleich.
Über das gesamte Fenster für das erste Entnahmeflag liegt die
Obergrenze bei **+31.669.451**. Die Rechnung endet an der Flanke
und erteilt keine Hardwarefreigabe.

## Wiederholung

Mit den Quellen zu #2995, dem [Kaltstart](wait_rxforkboot.md)
und der [Empfangsspur](wait_observe.md)
aus dem Verzeichnis research/task0032-ports ausführen.

```sh
python3 -B -m unittest joint.wait_rxfork253_test
python3 -B -m joint.wait_rxfork253 source arduino2995.zip snapfg30c observe4
```

SHA-256 der Zeile WAIT_RXFORK253 einschließlich LF
`9c5662d62c152f5e43af312d0301be6e5d10f37721fe5c36b0c2ddaa2c758e1a`.
