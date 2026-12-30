# X44 · N188 mit Temperaturtermin und N197 nach X5579

Der [Empfangsprüfer](wait_rxrisehot.py) liefert unter den
[Kalenderannahmen](wait_rxrisegrid.md) des verknüpften Arduino-Baus
#2995 folgende Grenzen. Eine Folge beginnt mit dem ältesten noch
ungelesenen Byte. Alle Werte zählen ab dessen Byteende bis zum
jeweiligen Registerzugriff.

| Paket und Vordergrund | Erster Zugriff | Zweiter | Dritter |
|---|---:|---:|---:|
| N188 mit abgeschaltetem Bett | 1.258 | 1.615 | 1.754 |
| N188 mit der längeren Temperaturkurve | 1.258 | 1.639 | 1.778 |
| N197 mit kurzer Schleife | 1.250 | 1.710 | 1.794 |

## N188

Ab dem ersten Byteende bei +17.986.252 kommen B31279 bei +14,
O8449 bei +4.046, B31280 bei +4.110 und B31281 bei +8.206.
X5304 darf den Impuls frühestens ab +8.525 vorbereiten.
Damit sind alle diese Flags beim Timer1-Anker des Impulses oder
eines späteren Schritts bereits eingetreten. Die
[Timer1-Pfade](wait_rxrisex.md) verlangen die Öffnungen vor dem
Anker. Die alten Flags können den nachfolgenden Teil nicht belasten.

Für den ersten Zugriff bei Byteindex 18 bis 21 bleibt B31282 bei
+12.302 neben dem Abschalten des Impulses möglich. Wie bei
[N123](wait_rxshiftpost.md) prüft der Helfer die Last ab dem
älteren Anker bis zum neuen. Alle Verteilungen von B31282 und
Abschalten auf die beiden Seiten sind enthalten. Bei mindestens
2.757 Takten Abstand fehlen der Last mindestens 189 Takte mit
abgeschaltetem Bett und 165 mit längerer Temperaturkurve, um den
ersten Zugriff über 1.258 Takte hinaus zu verzögern. Fälle mit nur
einem Timer1-Dienst oder ohne Abschalten werden direkt berechnet.

## N197

Nach X5579 bei +18.971.299 ist der Einschaltpfad beendet und Byte drei
seit 42 Takten ungelesen. Der Helfer bindet den
[zusätzlichen Zustand](wait_rxrisecut.md) an Speicherabbild,
Schrittfolge, Ring, Z-Korrektur, Timer- und FIFO-Zustand. Zwei
Bytes wurden gelesen. Der Zugriff auf das dritte lässt sich im
ersten Teil mit denselben Leseschranken wie für die ersten beiden
abdecken.

Bis spätestens +18.971.557 ist auch die dritte Empfangsroutine
beendet. Vor Byte vier bei +18.971.897 ist damit der FIFO leer.
In allen vier Spuren lagen Auswahl, Lesen und Rückkehr bei
+18.971.299, +18.971.332 und +18.971.381 relativ zu C = 120.474.342.

Das Abschalten wird bei +18.972.762 fällig. Die ersten beiden
Byteenden nach dem Schnitt erlauben die Auswahl vor X5580 und
O8509. Danach kann ein noch ausstehendes Abschalten nur die ab
seiner Fälligkeit verbleibende Zeit beanspruchen. Der zweite
Timer1 wäre frühestens bei +18.976.431 möglich. Die Rechnung
berücksichtigt B31520 und O8509 mit zusammen bis zu 575 eigenen
Takten. Sie bindet keine weitere Impulsbuchung bis Paketende ein.

## Kontrolle

```sh
python3 -B -m unittest joint.wait_rxrisehot_test joint.wait_rxrisegrid_test
```

Die [Tests](wait_rxrisehot_test.py) prüfen auch den letzten Takt
Reserve der Ankerrechnung, fremde Empfangszustände und einen zu
kurzen Timer1-Horizont. Die gemeinsame Rechnung ruft `n188` und
`n197` nach `motion` auf. Die Ergebnisse sind bedingt und geben
keinen Hardwareversuch frei.
