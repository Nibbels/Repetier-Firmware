# X44 · Dispatcher und Interrupt-Rückkehr ab N238

Der [Sampler](wait_rxforkfgboot.py) wiederholt den gemeinsamen
[Start](wait_rxforkboot.py) des Arduino-Builds #2995 und
prüft die vier alten Einstiegspunkte einschließlich Steuerzustand,
SRAM und Registern unverändert nach. Er schreibt zusätzlich einen
Datensatz am äußeren Schleifenkopf `0x36304` sowie an der ersten
beobachteten offenen Grenze bis fünf Takte nach einem RETI von
Timer1 oder COMPA. Liegt die Grenze schon am Schleifenkopf, wird
sie nur dort gezählt. COMPA kann nach Timer1 zurückkehren. Dann
fehlt das Ende von Timer1 in `last17` und der Datensatz trägt
`irq=1`. Das ist keine Öffnung des Vordergrunds.

Die Messung beginnt 18.000 Takte vor dem ersten Byteende und
endet mit dem [Nachlauf von N273](wait_rxforkgrid.md). Zeiten
gelten ab C = 120.474.342. Der Ringindex berücksichtigt die
beobachteten Entnahmen seit Eintrag 190 und den Versatz um fünf
Plätze. Die Timer0-Probe läuft auf einer Kopie ohne die beiden
bereits geschriebenen Verlaufslisten. Der Simulator behält seine
eigenen Listen. Alle vier Zweige verwenden denselben Stand vor
der Pause. Die alternativen Zweige verwenden Kopien, die Fahrt
ohne Pause läuft im ursprünglichen Simulator weiter.

| Pause in ms | Kopf | Timer1 | COMPA | COMPA im Timer1 | Gesamt |
|---:|---:|---:|---:|---:|---:|
| 0 | 36 | 1109 | 80 | 119 | 1344 |
| 200 | 34 | 712 | 65 | 62 | 873 |
| 275 | 33 | 287 | 52 | 41 | 413 |
| 500 | 35 | 280 | 38 | 25 | 378 |

## Wiederholung

Wie beim [ersten Einstieg](wait_rxforkboot.md) sind die
Boot-Eingaben und die Simulationsumgebung erforderlich. Das
Zielverzeichnis muss neu sein.

```sh
python3 -B -m unittest joint.wait_rxforkfgboot_test
python3 -B -m joint.wait_rxforkfgboot "$NEW" "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995"
```

Jede Zeile `BRANCH` enthält Pause, Anzahl und SHA-256 der
JSON-Datei einschließlich LF. Zu jedem Eintrag gehören 8.736
Bytes aus dem simulierten Zustand. Der Leser prüft deren
SHA-256 sowie die Grenzen und den alten N238-Schnitt. Die
Beobachtungspunkte belegen jeweils einen Zustand der Simulation.
Sie ersetzen weder die gemeinsame Zeitrechnung noch den Nachweis
einer bestimmten Reihenfolge auf realer Hardware.
