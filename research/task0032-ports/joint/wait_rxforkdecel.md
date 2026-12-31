# X44 · Die beiden Bremsfenster nach 200 ms Pause

[Die Rechnung für N258 und N262](wait_rxforkdecel.py) setzt die
[Empfangsprüfung bis N257](wait_rxforkflat.md) für zwei verschiedene
Teile der Abbremsung fort. Die dazwischen liegenden gleichförmigen
Fahrten werden gesondert verbunden.

| Paket | Mögliche X-Schritte | Perioden in Takten | Erste und zwei weitere Lesungen | Größtes gemessenes Einzelalter |
|---|---|---|---|---:|
| N258 | 8148–8152 | 2.632, 2.632, 2.632, 2.640, 2.657 | 1.159 / 1.417 / 1.556 | 371 |
| N262 | 8243–8247 | 3.134, 3.162, 3.190, 3.219, 3.250 | 1.025 / 1.283 / 1.422 | 422 |

## Verlauf

* N258 beginnt noch bei 6.080 Schritten pro Sekunde.
  Die Austrittsenergie ist 5.405². Ab X8151 fällt die Energie
  für den Folgeschritt auf 36.528.265. Der Grundschritt X8149
  erzeugt den einzigen E-Puls. Bis zum Vorhaltvergleich bleiben
  nach der oberen Grenze für die Pulswahl 14 Takte. Das nächste
  ausgeschlossene Timer1-Flag liegt mindestens 1.478 Takte hinter
  dem Nachlauf.
* N262 bremst weiter bis zur Austrittsenergie 4.306².
  Der Vergleich bei Vorhalt 12 rundet für alle fünf Schritte auf.
  Weder eine neue Buchung noch eine ausstehende Abschaltung ist
  nötig. Der Abstand zum ersten ausgeschlossenen Flag beträgt
  2.462 Takte.
* Die Höhenschwelle X8229 liegt schon vor N262. Bei B33750 um
  +28.107.482 wird die nächste Korrektur fällig. Die 33 aufeinander
  folgenden Rückkehrzustände X8228–8260 belegen die offene
  Anforderung bei X8238, das Löschen bei X8258 und die Korrektur
  bei X8260. Das [zugehörige Flag](wait_rxforkz.md) liegt bei
  +28.198.603 und damit 54.328 Takte nach dem Nachlauf von N262.

Die Rechnung nutzt die gebundenen Speicherbilder und den verknüpften
Arduino-Bau #2995. Sie übernimmt die [Bremswege](wait_rxturnx.md),
prüft 120 Ausführungen einzelner Schritte am Maschinenprogramm und
rechnet erst danach alle 126 möglichen RX-Starts und Ränge. Die
Zeitlage der Anforderung und der Vordergrund bleiben bedingt.
Keine Freigabe für die Hardware.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkdecel_test
python3 -B -m joint.wait_rxforkdecel source 2995.zip Csrc snapfg30c observe4 fg30-forkfgspan.out z30.out
```

SHA-256 von `WAIT_RXFORKDECEL` mit LF
`80b191bf655ba6b594d7dbfbacc7635aa4bbdc73d3c247ea2d9afcf91fec04ff`.
