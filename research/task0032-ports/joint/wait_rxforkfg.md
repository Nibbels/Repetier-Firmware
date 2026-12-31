# X44 · Vordergrund über die ersten vier Folgen ab N238

**In allen vier aufgezeichneten Anfangsfolgen gilt unter den unten
genannten Bedingungen dasselbe Zeitlimit.** Vom RETI einschließlich
des Pflichtbefehls bis zu den ersten sieben Öffnungen sind es
170, 171, 173, 175, 177, 179 und 203 eigene Takte. Bei beliebigem
Anschnitt kommen sechs Takte dazu. Eingeschobene Interrupts und
ihre Rückkehr müssen separat berücksichtigt werden.

| Pause in ms | Paketende | Dispatcher | Schnitt | Erstes Byteende | Ende mit Nachlauf | Druckproben |
|---:|---|---:|---:|---:|---:|---:|
| 0 | N238 | 22.859.835 | 23.146.907 | 23.147.637 | 23.162.996 | 0 |
| 200 | N243 | 26.345.994 | 26.345.994 | 26.347.637 | 26.433.396 | 1 |
| 275 | N243 | 27.544.678 | 27.547.078 | 27.547.637 | 27.633.396 | 2 |
| 500 | N244 | 31.144.776 | 31.146.026 | 31.147.637 | 31.247.476 | 1 |

Der [Prüfer](wait_rxforkfg.py) bindet die vier
[Einstiegspunkte](wait_rxforkcut.md) an den letzten passenden
äußeren Schleifenkopf. Bei 0 ms wird der bereits geprüfte
[frühere Kopf](wait_rxlastfg.md) weiterverwendet. Die Zeiten sind
Takte ab C = 120.474.342 auf dem Arduino-Build #2995. Die
Vergleichswerte für die Heizfreigaben reichen vom jeweiligen
Kopf bis über das letzte Byteende mit 1.919 Takten Nachlauf
hinaus. Auch bei 500 ms ohne aktiven Eintrag ist die Wartefunktion
durch den [G1-Aufrufgraphen](wait_rxforkfgquiet.md) ausgeschlossen.
Die alternative strengere Zustandsannahme `zeroE` ist für die
gemeinsame Grenze nicht erforderlich.

## Einzelner gemeinsamer Termin bei 275 ms

Nur B33626 bei +27.599.578 kann seit dem jeweiligen Kopf bis zum
Ende der ersten Folge eine Temperatur- oder Feature-Meldung
erzeugen. Nach dem Ende, bei +27.636.184, sind beide Bytes gesetzt.
Die Zahl der Druckproben ist unverändert zwei. Zwischen dem Termin
und diesem Schnitt kann kein weiterer Setzer liegen. Bei den
[geprüften Schreibwegen](wait_rxforkfgquiet.md) folgt damit, dass
keine der beiden Meldungen vorher bedient wurde. **Diese Zeile ist
an die spätere Beobachtung gebunden.** Aus dem Anfangszustand
allein lässt sie sich bei 275 ms nicht ableiten. Ohne diese
Beobachtung ist ab B33626 bei belegtem Ring und unveränderter
Bettanforderung null die [breitere Zeile](wait_rxcruisefg.md)
368, 370, 372, 374, 376, 378 und 380 anzusetzen.

Es gelten das normale G1-Profil mit erfolgreicher Verarbeitung
der vorangehenden Befehle, unveränderte E0-Vorgabe und Messung,
negatives Schichtminimum und `unused_` null, keine externe
Bedienung, Abschaltung oder neue COMPA-Freigabe durch den
Vordergrund sowie der [bedingte Timer0-Kalender](wait_rxforkgrid.md).
Das Ergebnis allein schließt weder den gemeinsamen Empfang noch
die Hardwareabnahme ab.

## Wiederholung

`NEW` enthält die vier [Verlaufsdateien und die Einzelabbilder](wait_rxforkfgboot.md).

```sh
python3 -B -m unittest joint.wait_rxforkfg_test
python3 -B -m joint.wait_rxforkfg "$NEW" "$LASTFG" "$LASTCUT" "$FORKGRID" "$FORKX" "$FORKCUT" "$FORKFGQUIET"
```

SHA-256 von `WAIT_RXFORKFG` einschließlich LF
`98141bc17f85c3d8e34e7e1e2d40e875f0b8eddd30e6c57a9a7a556b37962626`.
