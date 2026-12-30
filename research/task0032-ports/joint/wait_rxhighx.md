# X44 · Timer1 mit 7.673 Schritten pro Sekunde in N84 bis N90

**Die Bewegung bleibt in allen sieben Fenstern bei 7.673.**
Der [Prüfer](wait_rxhighx.py) verwendet auf Arduino #2995 die
neun vollständigen Warteschlangeneinträge N48 bis N56 aus dem
[Speicherbild nach X2340](wait_rxnextcut.md) bei C + 7.590.407.
C ist 120.474.342. Der frühere [N16-Schnitt](wait_rxrasterz.md)
garantierte die Austrittsenergie nur bis N47. Für N48 bis N51
stehen jetzt jeweils 58.874.929 statt der kleineren alten Werte
im Raster. Der neue Wert entspricht dem Quadrat der Höchstrate.

Die Abstände der Zielpunkte ergeben abwechselnd 30 und 31
Schritte. Die Linie N56 enthält zwei Läufe zu je 30 Schritten.
Deshalb beträgt der für ihren Vorgänger N55 gespeicherte
Energiegewinn 60 × 457.140 = 27.428.400. Die Prüfung umfasst
das Wiederholungsbit und diese Reservierung. Die tatsächliche
Wiederholung liegt außerhalb der sieben Zeitfenster.

| Paket | Erfasste Schritte | Linienwechsel | Grundschritt E |
|---|---|---|---|
| N84 | X2386–2391 | keiner | X2386 |
| N85 | X2419–2424 | keiner | X2424 |
| N86 | X2456–2461 | keiner | X2460 |
| N87 | X2488–2493 | keiner | X2493 |
| N88 | X2524–2529 | keiner | keiner |
| N89 | X2558–2563 | X2561 | X2562 |
| N90 | X2591–2597 | X2591 | X2592 |

## Buchungen und Zeitkosten

Die beiden Faktoren 147 und 152 ergeben bei der ganzzahligen
Division von Rate mal Faktor durch 65.536 jeweils 17 mit Rest.
Der Vorhalt steht bereits auf 17. Damit überspringt `0x312fe`
die Aufrundung und es entsteht keine weitere E-Buchung.
Der Grundschritt startet bei leerem Saldo und abgeschalteter
COMPA-Freigabe genau einen positiven Puls. Die [Öffnungsprüfung](wait_rxlevelx.md)
liefert vor der Rundung mindestens 212 bzw. 226 eigene Takte
ab der TCNT0-Probe. Ein Sperrdienst darf nach Timer1 noch ausstehen.

Der Abstand ab Anker beträgt 2.086 Takte vor der Sicherungsanhebung.
Die Graphen enthalten beide TOP-Zweige. Der Anker beginnt beim
Grundschritt frühestens nach 684 eigenen Takten und sonst nach
572. Für die Wiederverwendung des Intervalls genügen bis RETI
höchstens 1.382 Takte ohne Buchung und 1.520 mit Buchung. Beim
Wechsel auf die nächste Linie sind es höchstens 4.071 Takte.
Die 516 verknüpften Proben decken drei Belegungen der Warteschlange,
vier OCR0A-Differenzen und beide TOP-Wege ab.

Es gelten die Bedingungen der positiven G1-Bewegung ohne Eingriff,
mit freiem Endschalter, ausgeglichener Z-Korrektur und gesundem
E-Betrieb. Die [späteren Beobachtungen](wait_rxhighcut.md) müssen
vor jeder Zeitrechnung durch `bind` mit dem aktiven Eintrag und
den beiden Nachfolgern abgeglichen werden. Der Bewegungsprüfer
allein belegt weder die RX-Frist noch die zeitliche Lage des
[synthetischen Einschubs](wait_rxlead.md). Keine Hardwarefreigabe.

## Wiederholung

Die [Tests](wait_rxhighx_test.py) verwerfen unter anderem veraltete
Austrittsenergien und eine fehlende Wiederholung. Mit aktiven
Assertions und Ergebniszeilen samt LF. Als letztes Argument dient
das zusammenhängende Bild aus 8.704 Speicherbytes und 32 Registern
nach X2340. Alternativ sind die sechs Simulationseingaben von NEXTCUT
möglich.

```sh
python3 -B -m unittest joint.wait_rxhighx_test
python3 -B joint/wait_rxhighx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$NEXTCUT" "$RASTERZ" "$NEXTX" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXHIGHX` mit LF
`19124a9397fac9455bbf96bd92118dab9d0f1388ea4c8ea120cc18584f48324c`.
