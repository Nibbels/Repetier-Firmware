# X44 · Welche Timer1-Aufrufe den Empfang nach G28 verzögern können

**Die ersten sechs Timer1-Perioden schließen zehn weitere Positionen
für das erste wartende Byte und Position 7 für das zweite aus.** Die
[verbleibenden Fälle](wait_rxcarry.md) lassen sich damit nach dem
Zeitpunkt der ersten Warmup-Veröffentlichung trennen.

Es gelten das engere Profil der [Rückstaurechnung](wait_rxbusy.md),
die [gebundene Ausgangslage am dritten Z-Schritt](wait_rxepoch.md)
und deren reguläres Timer- und Z-Modell für Arduino #2995. Die dort
vorausgesetzte Antwortzeit von 2.667 Takten wird hier hergeleitet.
Der Ursprung ist das erste Byteende bei 114.638.895. Positionen im
64-Byte-Block zählen ab eins. Bei einer Zweierfolge wird die Position
des zweiten Bytes angegeben, die Bedingung für Timer1 gilt beim ersten.

| Gültigkeit des Leerlaufs | Erstes wartendes Byte noch offen | Zweites noch offen |
|---|---|---|
| Erste sechs Entscheidungen aus dem G1-Zeitpunkt | 12, 30, 31, 32, 37, 38, 43, 44, 45, 50, 51, 56, 57, 58, 63, 64 | 33, 57, 58, 59 |
| Zusätzlich Entscheidungen 6 bis 10 bei leerer Queue | 12, 31, 44, 45, 50, 56, 57, 58, 63, 64 | 57, 58, 59 |

## Zeit vom Flag bis zur Rückkehr

Sei f die Fälligkeit. Vorausgesetzt ist jeweils nur der intakte
Präfix bis zur ersten untersuchten Verspätung. Mit einem spätestens
1.919 Takte nach einem älteren Timer0-Flag abgeschlossenen Dienst
darf man rechnen, wenn dafür schon ein [früheres Byte](wait_rxpoll.md)
als Zeuge zur Verfügung steht. Für Flags vor f − 1.919 ist das bei
einem betrachteten Byteende ab f immer der Fall. Für das erste f bei
−12 liefern die vier Startzustände den bereits abgeschlossenen COMPB.

Der [verknüpfte Graph](wait_rxtimeline.py) hat im Leerlauf ohne
Z-Impuls auf jedem Weg genau zehn zulässige Auswahlen. Er prüft für
jede Befehlsgrenze sowohl die sicher offenen als auch die überhaupt
möglichen Eintritte. Das einzige OUT auf SREG stellt den beim Eintritt
gesicherten Zustand mit gesperrten Interrupts wieder her. Die zehnte
Stelle folgt spätestens nach 517 eigenen Takten, RETI nach 1.118.

* Beim Flag darf noch ein anderer Dienst laufen. Er und jede der
  zehn Stellen kosten zunächst je 82 Takte für RX, TX oder Überlauf.
  Der erste COMPB bis zur letzten Stelle kostet höchstens 355,
  also 273 zusätzlich. Für den Vordergrund bis zur Auswahl des
  höchstpriorisierten Timer1 genügen [374 Takte](wait_rxfront.md).
* Bis zur zehnten Stelle ergibt das höchstens
  517 + 374 + 10 × 82 + 273 = **1.984**. Mit den 1.919 Takten
  Rückblick bleibt die Spanne unter 4.096. Ein zweiter COMPB kann
  diese Grenze daher nicht zuerst verletzen. Der teurere B25472
  liegt selbst für den letzten hier geprüften Aufruf zu spät.
* Bis RETI genügen 1.118 + 374 + 11 × 82 + 273 = **2.667**. Der
  Ansatz gilt auch für das Präfix bis zur ersten möglichen Abweichung.
  Bis zum Vergleich der Z-Frist bei `0x3119a` kann jeder Pfad noch
  ohne Impuls fortgesetzt werden. Deshalb ist schon dieser Vergleich
  vor der frühesten erlaubten Flanke. Der Impuls entfällt, der
  Vergleichswert bleibt 3.000 und die Rechnung beginnt am nächsten
  Flag erneut. Das Argument startet mit der Fälligkeit bei −12.

## Zeit vom Byteende zur Auswahl

Ohne laufenden Timer1 am ersten Byteende s gilt die bisherige Grenze
von 1.278 Takten bis UDR0. Ein laufender Timer1 stammt aus dem
betrachteten Intervall. Bei zwei wartenden Bytes entfällt damit die
[alte Fortsetzung](wait_rxcarry.md), weil der Auftrag mit Rest null
begann. Die Rechnung lässt einen beliebig frühen neuen Timer1 zu.

Beim ersten wartenden Byte kann die Wahl noch im alten Timer1
stattfinden. Für bis zu zwei Timer0-Dienste genügen dann 73 + 341
eigene und angefangene UART-Takte zuzüglich der Dienste und 33 für
die Lesung. Bei den zehn ausstehenden Schritten, freiem Vergleichsflag
und regulärer Altersbuchung erreicht die CPU die achte Öffnung
frühestens bei f + 378. Liegt s davor, bleiben also drei Stellen
für höchstens zwei Verdrängungen. Nach f + 2.667 ist der betrachtete
alte Aufruf bereits ausgeschlossen.

Für die Auswahl nach der Rückkehr bildet der Prüfer zwei Obergrenzen.

1. Ab s zählen bis zu 73 UART-Takte, die Rückkehr nach bis zu m
   belegten Stellen und F(m + 1) Vordergrund. Dabei umfasst m die
   noch möglichen Timer0-Dienste.
2. Ab f zählen die ganze Timer1-Zeit und alle elf Dienstplätze.
   Ein früherer COMPB vor s − 640 konnte nur vor dem vorigen RX
   laufen. Für ihn genügt der Mehrpreis auf einem dieser Plätze.
   Vor Timer1 und ab seiner Rückkehr läuft dieselbe Vordergrundfolge.
   Daher reichen insgesamt 6 + F(m + 2). Die seit f verstrichene
   Zeit wird abgezogen.

Beide Wege bezahlen die m Dienste voll. Das Minimum entscheidet,
ob die nächste Fälligkeit noch vor der Auswahl liegen kann. Bei
Gleichstand wird sie belastet. Dasselbe gilt für später fällige
Timer0-Dienste. Wenn kein neuer Timer1 eingreifen kann und die
älteren offenen Timer0-Flags nicht vor f liegen, gilt zusätzlich
die Rechnung ab der letzten möglichen alten Fälligkeit. Bei einer
Auswahl erst nach RETI musste der Timer1 bei Beginn dieser durchgehenden
Anforderung bereits laufen. Sonst hätten zehn Stellen für RX gereicht.

## Nachprüfung

Mit denselben Eingaben wie die [Z-Rechnung](wait_rxepoch.md) und
aktiven Assertions ab `research/task0032-ports`. Die [Tests](wait_rxtimeline_test.py)
prüfen auch die Grenzen der beiden Intervalle und eine zeitgleiche
erneute Timer1-Fälligkeit.

```sh
python3 -B -m unittest joint.wait_rxtimeline_test
python3 -B joint/wait_rxtimeline.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeile einschließlich Kennung und LF
`ff1ca67a219dacd25cad35aad2b4aaaa3a673988b30a481ce0430f9c01dfd6b7`.
Keine Freigabe für einen Hardwareversuch.
