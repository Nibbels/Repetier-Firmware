# X44 · Gemeinsame Lesefristen von N123 bis N138

**Die vier Referenzfahrten erfüllen unter den gebundenen
Bedingungen die Lesefristen für weitere 352 V2-Bytes.** Mit
[N15 bis N122](wait_rxturnspan.md) sind es 2.728 je Fahrt.
Der knappste Fall dieses Abschnitts ist N136. Bis zur Grenze für
die erste Lesung bleiben vier Takte. Das ist eine rechnerische
Reserve auf Arduino #2995 unter den angegebenen Bedingungen.

Der [Prüfer](wait_rxslowspan.py) verbindet [Eingangszustände](wait_rxslowcut.md),
[Timer1-Pfade](wait_rxslowx.md), [Timer0-Termine](wait_rxshiftgrid.md)
und [Vordergrundkosten](wait_rxslowfg.md). Die drei Schranken
laufen ab dem ersten Byteende einer zusammenhängenden Wartezeit.
Die Beobachtung in der letzten Spalte beginnt beim jeweils eigenen
Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N123 | 1.258 | 1.621 | 1.760 | 441 |
| N124 | 1.238 | 1.485 | 1.569 | 330 |
| N125 | 1.025 | 1.283 | 1.422 | 261 |
| N126 | 1.025 | 1.283 | 1.422 | 354 |
| N127 | 1.159 | 1.417 | 1.556 | 598 |
| N128 | 1.025 | 1.283 | 1.422 | 345 |
| N129 | 1.090 | 1.417 | 1.556 | 212 |
| N130 | 1.238 | 1.485 | 1.556 | 533 |
| N131 | 1.025 | 1.283 | 1.422 | 224 |
| N132 | 1.025 | 1.283 | 1.422 | 465 |
| N133 | 1.013 | 1.118 | 1.354 | 290 |
| N134 | 1.255 | 1.513 | 1.652 | 428 |
| N135 | 1.025 | 1.283 | 1.422 | 373 |
| N136 | 1.275 | 1.713 | 1.797 | 918 |
| N137 | 1.013 | 1.096 | 1.354 | 204 |
| N138 | 1.159 | 1.417 | 1.556 | 367 |

* Bei N123 ist [B29716](wait_rxshiftpost.md) bereits 421 Takte
  nach dem ersten Byteende fällig. Die breitere Vordergrundkurve
  gilt für das ganze Paket, das Bett bleibt abgeschaltet.
* In N124 und N130 liegt der Linienwechsel vor dem einzigen Puls.
  Für die [Dreifachverdrängung](wait_rxleveltail.md) mit OFF
  kann der alte Timer1 deshalb frühestens der Buchende sein.
  Für die übrigen Preise bleibt der Wechsel enthalten.
* Der [frühe Puls](wait_rxturnearly.md) in N127 und N129 wird
  vom ersten Timer1-Flag aus über höchstens 3.350 Takte geprüft.
  Sämtliche früheren Timer0-Flags ab dem Eingang und alle
  Byteenden bis zum Horizont sind enthalten. Das Abschalten ist
  spätestens bei +7.475 bzw. +4.619 abgeschlossen.
* Die [durchgehende Wartezeit auf B30048](wait_rxshiftcarry.md)
  betrifft in N136 den 14. und 15. möglichen Beginn. Hier muss
  auch die kombinierte Last mit O8141 und OFF passen.
* Das [offene Bit für die Z-Berechnung](wait_rxslowz.md) nach
  dem N137-Fenster und die ausgeglichene Korrektur bei N138 sind
  zusätzliche Zustandsbedingungen. Der Schritt X4068 liegt in
  der Empfangslücke. Die Zuordnung gilt für die geprüfte Folge.

N138 endet bei C + 13.117.403. N139 beginnt bei +13.183.006.
B30107 liegt 2.748 Takte später und fällt in das folgende Fenster.
Andere Phasen, andere Binärstände und die Hardware bleiben offen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxslowspan_test joint.wait_rxslowz_test joint.wait_rxshiftpost_test joint.wait_rxshiftcarry_test
python3 -B joint/wait_rxslowspan.py "$W/observe4" "$W/turnspan25.out" "$W/fg25-slowcut.out" "$W/mot25-slowx.out" "$W/cal25-shiftgrid.out" "$W/fg25-slowfg.out" "$W/slowz25.out" "$W/clk21-braketx.out"
```

SHA-256 von `WAIT_RXSLOWSPAN` einschließlich LF
`9512ba536a63a0b722b0d4a3aaec8aebda3b3e07b910e536580ad9caf19e1456`.
