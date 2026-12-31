# X44 · Die letzten 44 einzelnen Empfangsfenster

**Die gemeinsame Rechnung für Bewegung, Timer0 und UART erfasst
weitere 872 Bytes auf drei Sendefolgen.** Der [Prüfer](wait_rxforklater.py)
verbindet die [28 Fenster mit konstanter Rate](wait_rxforkmoremove.md)
und die [16 Fenster nach dem Wiederanlauf](wait_rxforkidleflat.md)
mit den [Vordergrundzuständen](wait_rxforkfgspan.md). Die Zeile ohne
Pause ist bereits [bis N273](wait_rxforkflat.md) geprüft.

| Pause | Pakete | Bytes | Erste Lesung | Zweite | Dritte | Größtes beobachtetes Einzelalter |
|---:|---|---:|---:|---:|---:|---:|
| 200 ms | N259–261, N263–273 | 276 | 1.275 | 1.713 | 1.797 | 648 |
| 275 ms | N260–273 | 276 | 1.238 | 1.485 | 1.569 | 568 |
| 500 ms | N258–273 | 320 | 1.268 | 1.710 | 1.792 | 525 |

Die drei Grenzen zählen ab demselben ersten Byteende einer
Wartezeit. Es gibt 2.484 Kombinationen aus Start und Rang.
Für die beiden späteren Ränge entfallen pro Fenster zusammen
drei Kombinationen am Ende. Die Takte bis zu einer beobachteten
Lesung gehen erst in die anschließende Gegenprobe ein.
Bei 200 ms ist [N262](wait_rxforkdecel.md) getrennt erfasst.

## Die engsten Stellen

- **200 ms, N269.** B steht am Eingang seit 139 Takten aus.
  Der erste Rang mit E-Puls erreicht in der Rechnung
  84 + 33 + 231 + 498 + 80 + 349 = 1.275 Takte. Das lässt
  vier Takte bis zur Grenze. Ohne A sind es höchstens 1.253.
  Die zugehörigen späteren Ränge benötigen die Abschaltklasse.
- **500 ms, N258.** An Position 14 ab null liegt das Byteende
  bei +31.949.838. B34688 ist seit +31.949.530 fällig, O9301
  seit 64 Takten vor B34688. Beide Termine liegen nach dem
  vorigen Byteende. Sie können nicht allein wegen der vorigen
  Lesung entfallen. Die [gemeinsame Rechnung](wait_rxforkflat.py)
  für die Abschaltung zieht die 308 bereits verstrichenen Takte
  ab. Es bleiben 84 + 145 + 33 + 734 + 493 + 80 − 308 =
  1.261 Takte. Hier genügen 290 Takte Vorlauf gerade noch.
  Für den ersten Rang im ganzen Paket sind es mit Puls 1.266.
  Das Maximum bei 500 ms fällt mit 1.268 auf N269.
- **Z-Korrektur.** Der Wechsel von −5 auf −4 liegt bei 200,
  275 und 500 ms nach N262, N264 bzw. N262. Der Prüfer gleicht
  den Timer1-Besitzer X8260, X8255 bzw. X8266 mit den
  [beiden Flanken](wait_rxforkz.md) ab. Die frühere Höhe gilt
  bis einschließlich des vorherigen Nachlaufs. Jede spätere
  Eingangsgrenze muss hinter der Rückkehr des Besitzers liegen.

Die Rechnung ist auf Arduino #2995, die vier Aufzeichnungen und
die Voraussetzungen der jeweils verwendeten Timer-, Bewegungs-
und Vordergrundgrenzen beschränkt. Insbesondere wird für N269
bei 275 ms hier noch der spätere Befund zu B34017 verwendet.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforklater_test
python3 -B -m joint.wait_rxforklater observe4 FORKGRID.out FORKFGSPAN.out FORKZ.out FORKMOREMOVE.out FORKIDLEFLAT.out
```

SHA-256 von WAIT_RXFORKLATER einschließlich LF
`3a1efa1dde1f1c2415e0875f0d67cf70dfb95450d668c1654aa6db43b67f825b`.
