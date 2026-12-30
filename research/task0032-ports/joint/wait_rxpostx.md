# X44 · Timer1 auf N21 bis N24

**X1555 bis X1676 kosten je Dienst höchstens 4.410 eigene Takte.**
Ohne Linienwechsel sinkt die Grenze auf 2.324 und bei
Wiederverwendung des Intervalls auf 1.520. Der [Prüfer](wait_rxpostx.py)
verbindet die [Einträge des Rasters](wait_rxrasterz.md) auf Arduino #2995
mit den [vorigen Linien](wait_rxrasterx.md). Deren Bedingungen bleiben
erhalten. Dazu gehören die normale G1-Folge ohne Eingriff, positive
X-Richtung, freier Endschalter, ausgeglichene Z-Korrektur und gesunder
Extruder. Die [Zeitrechnung](wait_rxpostjoin.md) behandelt die Einschübe.

| Wechsel | Neue Linie | Tatsächliche Eintrittsrate | Grundschritte E | Erhöhung des Vorhalts | Wiederverwendung des Intervalls |
|---|---|---:|---|---|---|
| X1555 | N21 | 3.933 | 1556, 1566, 1576 | 1555 | X1562–1584 |
| X1585 | N22 | 4.217 | 1586, 1593, 1601, 1609 | 1590 | keine |
| X1616 | N23 | 4.581 | 1617, 1627, 1637 | keine | X1617–1645 |
| X1646 | N24 | 4.581 | 1647, 1654, 1662, 1670 | 1653 | X1657–1676 |

## Übergang von Beschleunigung zu Bremsung

Für jede Linie zählt der Wechsel als Index null. Die aktuelle
Energie ist das Minimum aus Eintrittsenergie plus Index × 457.140,
Höchstenergie und reservierter Austrittsenergie plus Restweg × 457.140.
Die Eintrittsrate entspricht der erreichten Vorgängerrate. Die
Sonderbehandlung eines kurzen Hügels entfällt wie bei den
[vorigen Wechseln](wait_rxrasterjoin.md). Bei N23 stimmen Ein- und
Austrittsenergie überein. Beide Wege bei `0x3168c` bleiben zugelassen.

* Die nächste Energie übersteigt bei X1557 erstmals 2²⁴.
  Der Nenner aus den beiden abgerundeten Quadratwurzeln ist noch
  kleiner als 8.192. Ab X1558 nimmt jede Neuberechnung den höheren
  Zweig bei `0x2ca5a`.
* N22 hat nur 4.581² für den Austritt reserviert. Auch bei
  konstanter Rate 4.703 muss Timer1 die Reststrecke prüfen. X1613
  begrenzt auf 4.581² + 2 × 457.140, X1614 und X1615 nehmen je
  457.140 zurück. Der Graph enthält beide Richtungen der Rechnung.
  Der Bremsmerker ist nach genau diesen drei Diensten gesetzt.
* Erst bei gleicher voriger und aktueller Höchstrate und ausreichender
  Reservierung gilt der Pfad über `0x2dd98`. Bei N23 greift er schon
  beim ersten inneren Schritt. Der Vorhalt aus ganzzahliger Rate mal
  Faktor geteilt durch 65.536 fällt auch im Bremsabschnitt nie ab.
  Nach X1676 beträgt er elf.

| Gruppe | Ab Anker höchstens | Eigene Takte bis RETI höchstens |
|---|---:|---:|
| Wechsel mit Vorhalt | 3.727 | 4.349 |
| Wechsel ohne Vorhalt | 3.788 | 4.410 |
| X1556 und X1557 | 1.361 | 2.125 |
| N22 innen | 1.648 | 2.324 |
| Übrige Neuberechnungen innen | 1.253 | 1.929 |
| Wiederverwendung | 756 | 1.520 |

## Wiederholung

1.464 verknüpfte Proben prüfen Zustände, Pfadkanten und Taktkosten.
Die Reihenfolge der COMPA-Dienste ist künstlich gewählt. Die
[Tests](wait_rxpostx_test.py) prüfen auch Bremswerte, Pfadwahl
und Intervallrundung. Ab `research/task0032-ports` mit aktiven Assertions
und Ergebniszeilen samt LF. Anstelle des letzten Speicher- und
Registerpaars gehen die sechs Eingaben von [JOINCUT](wait_rxjoincut.md).

```sh
python3 -B -m unittest joint.wait_rxpostx_test
python3 -B joint/wait_rxpostx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$RASTERX" "$RASTERJOIN" "$RASTERZ" "$MEM" "$REG" | sha256sum
```

SHA-256 von `WAIT_RXPOSTX` mit LF
`676b74a36544c5a995c3bd02e251db3350bd9f9c9f4a8e350823bf5dd547ad3b`.
Keine Hardwarefreigabe.
