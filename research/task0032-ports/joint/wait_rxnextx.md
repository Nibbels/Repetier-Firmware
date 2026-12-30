# X44 · Timer1 mit 8.522 Schritten pro Sekunde in N77 bis N80

**Der Vorhalt bleibt in allen vier Fenstern bei 20.** Der
[Prüfer](wait_rxnextx.py) verbindet auf Arduino #2995 je sieben
Schritte mit den [Ausgangszuständen](wait_rxnextcut.md) und den
[stabilen Einträgen](wait_rxrasterz.md) des Rasters. Es gelten die
bisherigen Voraussetzungen der normalen Bewegung ohne Eingriff,
mit freiem Endschalter, ausgeglichener Z-Korrektur, gesundem E-
und Timer0-Betrieb. Die letzten beiden Spalten gelten unter den
[Zeitvoraussetzungen](wait_rxnextjoint.md) des jeweiligen Fensters.
C entspricht 120.474.342 CPU-Takten.

| Paket | Linie | Grundschritt E | Letzter erfasster X-Schritt | Nächstes Flag frühestens ab C |
|---|---|---|---|---:|
| N77 | N38 | X2089 | X2095 | +6.896.098 |
| N78 | N39 und N40 | X2135 | X2136 | +7.005.591 |
| N79 | N41 | X2172 | X2176 | +7.113.653 |
| N80 | N42 | X2216 | X2216 | +7.221.557 |

## Die Rundungsentscheidung

Bei beiden Faktoren 147 und 152 ist der ganzzahlige Anteil von
Rate mal Faktor geteilt durch 65.536 jeweils 19 und der Rest
positiv. Bei Vorhalt 20 entscheidet deshalb der E-Saldo, ob die
Routine bei `0x3130e` aufrundet. Im Ausgangszustand ist der Saldo
null und COMPA abgeschaltet.

Bei einem Grundschritt steigt der Saldo zunächst auf eins.
Die [Öffnungsprüfung](wait_rxlevelx.py) ermittelt nach der
TCNT0-Probe bis zur ersten der gesicherten Öffnungen unmittelbar
vor `cli` mindestens 212 bzw. 226 eigene Takte. Das übertrifft
die 192 Takte bis zur Bereitschaft einschließlich sechs weiterer
Takte für den Anschnitt. COMPA hat Vorrang vor den übrigen
zugelassenen Einschüben. Der Puls ist damit vor der Rundung
abgeschlossen. Bei Saldo null bleibt der Vorhalt 20. Der
Sperrdienst kann noch ausstehen. Das gilt auch bei X2135 nach
dem Linienwechsel X2134.

Eine absichtliche Gegenprobe unterdrückt COMPA bei X2089. Dann
sinkt der Vorhalt auf 19 und der neue Grundschritt wird verrechnet.
Die Öffnungsprüfung schließt diese Reihenfolge im Zeitmodell aus.
Ein negativer E-Puls folgt aus diesem Versuch ebenfalls nicht.

## Kosten und Wiederholung

| Pfad | Ab Anker höchstens | Eigene Takte bis RETI höchstens |
|---|---:|---:|
| Wiederverwendung des Intervalls | 764 | 1.390 |
| E, Ziel erhalten | 764 | 1.510 |
| E, Ziel neu | 764 | 1.528 |
| Wechsel X2134 | 3.451 | 4.073 |

Der Abstand ab Anker ist 1.878 Takte, vor der Sicherungsanhebung
des TOP. Die 336 Maschinenproben decken beide TOP-Zweige jeweils
mit und ohne Anhebung ab. Sie verwenden für die Grundschritte den
[synthetischen Einschub](wait_rxlead.md) und prüfen auch einen
zurückgehaltenen Sperrdienst. Die [Tests](wait_rxnextx_test.py)
verwerfen einen anderen Anfangssaldo des Vorhalts, eine andere
E-Phase und eine zusätzliche mögliche Timer1-Auswahl am Fensterrand.

Mit aktiven Assertions ab `research/task0032-ports`, Ergebniszeilen
samt LF und dem Speicher- und Registerpaar von [JOINCUT](wait_rxjoincut.md)
oder dessen sechs Simulationseingaben.

```sh
python3 -B -m unittest joint.wait_rxnextx_test
python3 -B joint/wait_rxnextx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$NEXTCUT" "$FASTX" "$MEM" "$REG" | sha256sum
```

SHA-256 von `WAIT_RXNEXTX` mit LF
`6b7295a35791ac2f0dca10c4b9163c352f81e55b5bf3c0b9fdcb7e826c96d26a`.
Keine Hardwarefreigabe.
