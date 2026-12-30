# X44 · Nach X1263 bis vor B27957

**Ab C + 3.798.920 gilt wieder die enge E0-Kurve** auf Arduino
#2995 für die gebundene Fahrt. C ist 120.474.342. Der letzte
eingeschlossene Takt ist C + 4.379.353. Für eine Anwendung auf
N56 oder N57 muss das jeweilige Zeitfenster gesondert belegt sein.

| Öffnungen ab RETI | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Eigene Vordergrundtakte | 170 | 171 | 173 | 175 | 177 | 179 | 203 |
| Bei beliebigem Anschnitt | 176 | 177 | 179 | 181 | 183 | 185 | 209 |

Für j verdrängte Öffnungen gilt die Spalte j+1. Die Interrupts
kommen gesondert hinzu. Vor dem Schnitt bleibt die
[breite Rechnung](wait_rxbrakefg.md) mit offener Temperaturverwaltung
anwendbar.

## Was die Rückkehr belegt

Der [Prüfer](wait_rxbrakecut.py) setzt die Fahrt mit den
[früheren Beobachtungen](wait_rxlatercuts.md) bis zum äußeren
Schleifenkopf `0x36304` nach X1263 fort. Er bindet Stapel, Adresse,
Takt, 38 Kommandos, 860 Lesungen und den Fingerabdruck von Speicher
und Registern. Es läuft kein Interrupt. Damit ist auch die
[Aufrufkette der Temperaturverwaltung](wait_rxgrant.md) verlassen.
Die Speicherbilder bleiben privat.

N15 ist auf Platz 20 aktiv. Der Ring enthält 31 Einträge. Gegenüber
X986 hat sich im geprüften Deskriptor nur die Restzahl geändert.
Von 1.402 Schritten bleiben 139. Bei Austrittsrate 987 ist die
Energie für den Folgeschritt 987² + 138 × 457.140 = 64.059.489.
Die ganzzahlige Wurzel beträgt 8.003 und das vorbereitete Intervall
1.996 Takte. Der E-Fehler ist 556. Der Saldo und die Sperrmaske
sind null, die Skala ist neutral und COMPA ist gesperrt.

## Warum die enge Kurve wieder gilt

B27815 ist der letzte fällige COMPB. Der Zähler steht auf 54.
Bis einschließlich B27956 kommen höchstens 141 Dienste hinzu,
also bleibt der Stand unter 196. Beide Tick-Bits und der
Druckzähler sind am Schnitt null. Das nächste Feature ist bei
B27957 frühestens ab C + 4.379.354 möglich. Für B28152 ergibt
das [fortgesetzte Raster](wait_rxbrakegrid.md) den nächsten
Temperaturtermin bei C + 5.178.074.

E0 ist ausgewählt. Die Messung ergibt 190 °C bei 210 °C Soll.
Das Schichtminimum ist negativ und `unused_` null. Bis vor B27957
gelten damit die Voraussetzungen der [engen Kurve](wait_rxcruisefg.md)
einschließlich [DMS-Widerruf und Planersperre](wait_rxfirstrevoke.md)
erneut. Die Rechnung setzt weiterhin den regulären G1-Betrieb,
einen belegten Ring und unveränderte Konfiguration ohne neuen
Sollwert, Pause, Bedienaktion, Direktfahrt, Fehler, Abschaltung
oder neue COMPA-Freigabe durch den Vordergrund voraus. Die
Beobachtung gilt für diese Fahrt. Die gemeinsame RX-Frist und
eine Hardwarefreigabe bleiben getrennte Fragen.

## Wiederholung

Mit aktiven Assertions und denselben sechs Eingaben wie bei der
[Referenzfahrt](wait_rxphase.md) ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_rxbrakecut_test joint.wait_rxlatercuts_test joint.wait_rxcruisecut_test joint.wait_rxcruisefg_test joint.wait_rxbrakefg_test
python3 -B joint/wait_rxbrakecut.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXBRAKECUT ' | sha256sum
```

Der Lauf reproduziert zuerst die beiden markierten Vorgängerzeilen.
SHA-256 der Zeile `WAIT_RXBRAKECUT` samt LF
`4024e0cbf36091ca68f6582343938f06faa9c503ad6f1c17472975d31485a644`.
