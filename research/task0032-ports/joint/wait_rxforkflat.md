# X44 · Die Fahrt ohne Pause bis N273 und 200 ms bis N257

Nach den [vier ersten Folgen](wait_rxforkspan.md) prüft
[die gemeinsame Rechnung](wait_rxforkflat.py) 49 weitere Fenster.
Alle Zeitangaben sind CPU-Takte des Arduino-Baus #2995.

| Pause | Neue Pakete | Weitere Bytes | Bytes ab N15 | Rest | Höchste Schranken je Leserang | Beobachtetes Einzelalter höchstens |
|---:|---|---:|---:|---:|---|---:|
| 0 ms | N239–273 | 738 | 5.666 | 0 | 1.253 / 1.511 / 1.650 | 712 |
| 200 ms | N244–257 | 308 | 5.346 | 320 | 1.253 / 1.511 / 1.650 | 690 |

Der letzte Nachlauf endet bei +26.926.239 bzw. +27.689.113 ab
C = 120.474.342. Die Zahlen in den letzten beiden Spalten gelten
für die neuen Fenster. N271 und N272 enthalten je zehn Bytes,
N273 vierzehn. Die drei kurzen Endbefehle sind hier nur bis zur
Lesung erfasst. Ihre spätere Ausführung braucht einen eigenen Nachweis.

## Welche Arbeit kann die Lesung verdrängen?

Die 2.991 Start- und Rangkombinationen verwenden den
[Timer0-Kalender](wait_rxforkgrid.md), die
[Öffnungen des Vordergrunds](wait_rxforkfgspan.md) und die
[Timer1-Pfade](wait_rxforkmovezero.md) mit 30 möglichen
Buchungen. Die [Z-Grenzen](wait_rxforkz.md) binden auch die
verzögerte Übernahme einer neuen Höhe. Die erste Lesung muss
binnen 1.279 Takten erfolgen, die beiden weiteren binnen 1.919
Takten ab demselben ersten Byteende. Die 33 Takte ab Auswahl
sind jeweils enthalten. Der Ansatz umfasst 84 Takte TX und bis
zu zwei ältere RX-Dienste mit je 82 Takten.

* Bei einer ersten Lesung nach einem vorher gelesenen Byte
  entfällt ein höher priorisiertes Flag, das strikt vor dem
  vorigen Byteende gesetzt war. Gleichstand bleibt enthalten.
  Für die erste Position des Pakets und für Folgelesungen gilt
  diese Kürzung nicht.
* Bei N257 mit 200 ms sind B und O bereits 63 und 127 Takte alt.
  Ab dem Schnitt ist noch einmal die volle Antwortzeit zulässig.
  Mit dem Alter ergeben sich 1.275 und 1.424 Takte. Das nächste
  Flag jeder Quelle bleibt weit genug entfernt.
* Beim Temperaturdienst N250 ohne Pause gilt die breitere Kurve
  für das ausgeschaltete Bett im ganzen Fenster. Sie liefert
  1.224, 1.481 und 1.620 Takte. Die engste erste Lesung liegt
  bei N262 ohne Pause und N251 mit 200 ms mit je 26 Takten Reserve.

## Zwei Formen der COMPA-Abschaltung

Bei N240, N244, N255 und N261 ohne Pause sowie N245 und N246 mit
200 ms läuft die Abschaltung des letzten Pulses noch aus. Es gibt
keine weitere Buchung im Fenster. Selbst wenn die Lesefolge erst
bei Rückkehr der Abschaltung beginnt, liegt das zweite mögliche
Timer1-Flag mindestens 145 Takte hinter der spätesten Auswahl.
Für diese Überlappung genügt die Kurve mit einem Timer1.

Bei neuen Buchungen liegt der Puls innerhalb seines Timer1.
Für die spätere Abschaltung zusammen mit B und O an 22 möglichen
Startpositionen in neun Paketen gilt der
[Nachweis für drei Verdrängungen](wait_rxleveltail.md). Die
beteiligten Timer1-Pfade beginnen frühestens mit dem Besitzer des
Pulses. Ihre weite Kurve und die Antwortzeiten müssen mit denen
des ganzen Fensters übereinstimmen. Der Preis für die erste Lesung
beträgt dann höchstens 1.238 Takte.

B32875 vor dem Paar bei N251 ohne Pause kostet bis zu 407 Takte.
Der zulässige Abstand von Puls bis frischer Timer1-Auswahl reicht
damit bis 3.578. Die feste Periode liefert 231 + 346 + 3.200 =
3.777 als Untergrenze mit einem weiteren langen Timer1 dazwischen.
Die Differenz von 199 Takten schließt diesen Verlauf aus.

Die Rechnung ist bedingt auf die geprüften Eingänge, Timerphasen,
Queue- und Z-Zustände. Die Beobachtungen der Lesungen werden erst
im Anschluss verglichen. Der Übergang durch sämtliche Lücken
und der reale Host sind weiterhin offen. Keine Hardwarefreigabe.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkflat_test
python3 -B -m joint.wait_rxforkflat observe4 span30.out cal28-forkgrid.out fg30-forkfgspan.out z30.out mot30-forkmovezero.out
```

SHA-256 von `WAIT_RXFORKFLAT` einschließlich LF
`bc18c544dd550197ce8a08614c1fa03fe1c1c3dfc7861beb73fb8ccdbc4228ff`.

## Erweiterungen für spätere Fenster

Für B mit 276 statt 270 Takten verwendet die Paarrechnung den
tatsächlichen Preis. Ist der Pulsbesitzer der erste Timer1 ab
dem Schnitt und liegt bereits die späteste Auswahl strikt vor
dem nächsten möglichen Flag, genügt wieder ein Timer1.

Bei 500 ms und N258 liegt das Byteende an Position 14 bei
+31.949.838. B34688 und O9301 kosten 493 und 80 Takte.
Beide Flags liegen vor dem Byteende. Falls eines noch stört,
läuft die [Rechnung ab dem späteren Flag](wait_rxforkearly.md)
bereits ab +31.949.530. Vom frühesten berücksichtigten A-Start
bis zur letzten Auswahl sind es weniger als 2.470 Takte.
Im Fall einer überlappenden Abschaltung ist deshalb für A
nur diese Abschaltung anzusetzen. Damit bleiben höchstens
84 + 145 + 33 + 734 + 573 − 308 = 1.261 Takte. Für den
Puls selbst gilt weiterhin die eigene Rechnung im Timer1.
Der Prüfer verlangt für die Kürzung eine vorherige RX-Lesung
und schließt weitere Flags im relevanten Bereich aus.
