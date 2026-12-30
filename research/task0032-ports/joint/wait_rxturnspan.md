# X44 · Gemeinsame Lesefristen von N107 bis N122

**352 weitere V2-Bytes je Referenzfahrt sind bedingt abgedeckt.**
Mit [N15 bis N106](wait_rxmorespan.md) ergibt das 2.376 Bytes.
Die vier Spuren haben hier denselben Präfix. Es gelten weiterhin
das ruhige Druckprofil, der verknüpfte X44-Build Arduino #2995 und
die festgehaltenen Eintrittszustände. Insbesondere braucht N107
einen weiteren leeren Empfangspuffer nach X3202.

Der [Prüfer](wait_rxturnspan.py) führt die [Schnitte](wait_rxturncut.md),
die [87 Schritte](wait_rxturnx.md), den [Vordergrund](wait_rxturnfg.md)
und den [Timer0-Kalender](wait_rxturngrid.md) zusammen. Die Tabelle
enthält obere Schranken in CPU-Takten ab dem ersten Byteende einer
zusammenhängenden Wartezeit. Die letzte Spalte ist der gemessene
Höchstwert ab dem jeweils eigenen Byteende. Die dritte Lesung darf
wie die zweite höchstens 1.919 Takte nach Beginn der Wartezeit liegen.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N107 | 1.159 | 1.573 | 1.712 | 700 |
| N108 | 1.253 | 1.511 | 1.650 | 389 |
| N109 | 1.159 | 1.417 | 1.556 | 556 |
| N110 | 1.025 | 1.283 | 1.422 | 214 |
| N111 | 1.025 | 1.283 | 1.422 | 239 |
| N112 | 1.047 | 1.283 | 1.354 | 220 |
| N113 | 1.025 | 1.283 | 1.422 | 485 |
| N114 | 1.025 | 1.283 | 1.422 | 297 |
| N115 | 1.159 | 1.417 | 1.556 | 242 |
| N116 | 1.230 | 1.488 | 1.627 | 576 |
| N117 | 1.025 | 1.283 | 1.422 | 339 |
| N118 | 1.188 | 1.485 | 1.569 | 356 |
| N119 | 1.250 | 1.508 | 1.647 | 523 |
| N120 | 1.025 | 1.283 | 1.422 | 352 |
| N121 | 1.025 | 1.283 | 1.422 | 187 |
| N122 | 1.270 | 1.506 | 1.645 | 482 |

## Nachweis an den Grenzen

* Der Abstand zum nächsten möglichen Timer1-Flag ist mindestens
  der früheste Anker zuzüglich der jeweiligen Periode abzüglich
  vier Takte. Für jede zugelassene Variante werden die TOP-Grenzen
  geprüft. In N121 schließt die Rechnung den ersten unbehandelten
  Schritt nur um vier Takte aus. Das ist die Reichweite des
  Bewegungsmodells und keine gemessene UART-Reserve.
* Bei N107 war die elfte RX-Rückkehr vor dem Schnitt. Bis dahin
  können nur frühere Timer0-Flags verdrängen. Nach dem Schnitt
  geht [O7965](wait_rxturncopy.md) als Rest in die 84 Takte Anfangslast
  ein. B29344 bleibt mit 495 Takten erhalten. Solange die Auswahl
  vor +9.734 relativ zu Byte 1 liegen muss, kann nur der frische
  X3203 stören. Danach gilt wieder die volle Kombination aus
  rückkehrendem und neuem Timer1. Die erste Lesung benötigt vor
  dem Schnitt höchstens 1.159 und danach höchstens 1.145 Takte.
* Der Saldo −1 in N111 verschwindet mit X3346 ohne Puls. Bei N114
  und N121 liefert die Rechnung für das offene Abschalten ein Ende
  vor dem ersten Byte. In N118 und N119 begrenzen die [frühen Pulse](wait_rxturnearly.md)
  die gleichzeitige Verdrängung durch Abschalten und Timer0-Paar.
* Die knappste erste Lesung dieses Blocks liegt in N122. Im
  buchenden Timer1 können 84 + 349 + 231 + 573 + 33 = 1.270
  Takte zusammenkommen. Neun Takte bleiben bis zur Grenze.
  Es gibt keine Übertragung auf fremde Zeitlagen oder andere Builds.

N122 endet bei C + 11.512.460. N123 beginnt bei +11.583.797,
357 Takte vor O8058 und 421 vor B29716. Die Temperaturentscheidung
kann in das Paket fallen. Dieser Nachweis endet vor N123.

## Wiederholung

Die Ergebniszeilen einschließlich LF müssen den SHA-256-Werten
in `PINS` entsprechen. Für `TURNCOPY` wird das Speicherabbild bei
+10.060.164 aus demselben Lauf wie `TURNCUT` benötigt.

```sh
python3 -B -m unittest joint.wait_rxturnspan_test joint.wait_rxturnearly_test joint.wait_rxturncopy_test
python3 -B joint/wait_rxturnspan.py "$W/observe4" "$W/morespan24.out" "$W/fg25-turncut.out" "$W/mot25-turnx.out" "$W/fg25-turnfg.out" "$W/cal25-turngrid.out" "$W/copy25.out" "$W/clk21-braketx.out"
```

SHA-256 von `WAIT_RXTURNSPAN` einschließlich LF
`375552950a680598aecdba803a6b54f81cb1351b76fa6c304adf4e3665095d38`.
