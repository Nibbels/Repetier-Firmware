# X44 · Druckschutz und Position 12 im zweiten ASCII-Block

**Für das zwölfte Zeichen als erstes wartendes Byte reichen genau
1.279 Takte bis zur UDR0-Lesung.** Das Ergebnis gilt unter den
[Timer1-Voraussetzungen](wait_rxtimeline.md) für Arduino #2995, der
[engeren UART- und Timer0-Rechnung](wait_rxcarry.md) und den
[Vordergrundbedingungen](wait_rxfront.md) der Zeile ohne Besuch von
`0xe438`. Insbesondere muss der aktive Queue-Zeiger bei jeder
Vordergrundfortsetzung null sein. Die Voraussetzungen umfassen eine
bereits begonnene Sperre. Der [Prüfer](wait_rxnull.py) leitet die
Abwesenheit von `0xe438` nicht selbst her.

## Vordergrund

Die Sperre bei `0x32fe2` behält beide Ausgänge der Druckentscheidung
bei `0x32fe6`. Auf dem gesperrten Weg laden `0x33278` und `0x3327c`
den aktiven Zeiger aus `0x168b/0x168c`. Der Prüfer schließt weitere
Einstiege zwischen den beiden Ladungen, `sbiw` und `breq` aus. Damit
führt `0x33282` zu `0x332ac`. Alle übrigen Zweige bleiben erhalten.

Die unveränderte Rechnung liefert für diese Sperre 300 und 301 Takte.
Nach dem Ausschluss reichen 274 und 275. Mit den bisherigen
[DMS-Grenzen](../solo_tx_dms_null.py) und sämtlichen übrigen Sperren
begrenzt nun `0xef26` die ersten beiden Werte. Die Gesamtkurve F(1)
bis F(7) beträgt **284, 286, 316, 317, 321, 323, 325**. Sie gilt bei
leerem Ring und mit vorangestellten Warteeinträgen.

## Nur eine Verdrängung

Gezählt wird ab dem M von M104 als Position 1. Das zwölfte Byte
endet bei 7.040. Der ältere Timer1 wurde bei 5.990 fällig. Bis zum
nächsten Termin 8.991 bleiben 1.951 Takte. Für den Fall ohne alten
Timer1 gilt bereits die [Rückstaurechnung](wait_rxbusy.md).

Seit dem vorigen Byteende bis zur spätesten rechtzeitigen RX-Auswahl
kann nur ein COMPB bei +529 mit 286 Takten stören. Der UART-Überhang
beträgt höchstens 73 Takte. Innerhalb des alten Timer1 reichen somit
73 + 434 + 286 + 33 = 826 Takte bis zur Lesung. Bei Auswahl nach
dessen RETI entscheidet der Ort des einzigen COMPB.

| Zugelassener Ort | Alter Timer1 bis RETI | Vordergrund ab RETI | Summe beider |
|---|---:|---:|---:|
| Erst im Vordergrund oder gar nicht | 601 | F(2) = 286 | 887 |
| Im alten Timer1 | 602 | F(1) = 284 | 886 |

Die zweite Zeile ist vorsorglich enthalten. Schon 73 + 433 < 529
verhindert die Belegung der ersten garantierten Öffnung durch COMPB.
Der Pflichtbefehl nach RETI ist jeweils in F enthalten. Somit gilt
73 + 887 + 286 + 33 = 1.279 < 1.951. Ein weiterer Timer1 kann die
Auswahl nicht mehr verzögern. Ein Takt mehr beim UART-Überhang oder
bei F(2) ließe die Rechnung offen. Die Aussage gilt bis zur ersten
verspäteten Lesung unter den genannten Bedingungen. Sie liefert keine
allgemeine Freigabe.

## Wiederholung

```sh
export PYTHONPATH=$PWD/research/task0032-ports
python3 -B -m unittest joint.wait_rxnull_test
python3 -B research/task0032-ports/joint/wait_rxnull.py SOURCE 2995.zip observe4 | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`b4d2f322e4ab63932e4a3c950535ecef504d3fa4308fee4427697d1e80ba8da6`.
