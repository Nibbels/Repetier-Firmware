# X44 · Sieben Z-Korrekturen zwischen den letzten Empfangsfenstern

Der [Prüfer](wait_rxforkz.py) verbindet die [vier Eingänge](wait_rxforkcut.md)
mit den [124 Folgezuständen](wait_rxforkfgspan.md). Die Zeitangaben
sind CPU-Takte relativ zu C = 120.474.342 auf Arduino #2995.

| Pause in ms | Nach Paket | X-Schritt | Neues Z relativ | Abstand zum Nachlauf | Bis zum nächsten Schnitt |
|---:|---|---:|---:|---:|---:|
| 0 | N248 | 7.124 | −7 | 78.427 | 16.832 |
| 0 | N261 | 7.497 | −6 | 3.162 | 88.112 |
| 0 | N272 | 7.886 | −5 | 92.248 | 20.315 |
| 200 | N248 | 7.899 | −5 | 62.302 | 16.890 |
| 200 | N262 | 8.260 | −4 | 54.328 | 14.731 |
| 275 | N264 | 8.255 | −4 | 29.734 | 13.736 |
| 500 | N262 | 8.266 | −4 | 44.809 | 12.841 |

Links zählt der Abstand zwischen letztem Byteende plus 1.919 Takten
und Timer1-Flag. Rechts zählt der Abstand von RETI zur nächsten
offenen Eingangsgrenze. Auch die beiden zugehörigen Speicherbilder
liegen jeweils strikt in der Lücke. Unmittelbar vor und nach dem
Puls stimmen Ziel und Istposition überein. Das nächste Flag des
linken Schnitts gehört zur Rückkehr des rechten. Die beiden
Z-Flanken liegen nach der Auswahl und vor dieser Rückkehr.

Die Interpolation bei Y = 0 mit unveränderten Offsets liefert die
Stufen −7 bis −3 ab X7086, X7467, X7848, X8229 und X8610.
Die tatsächliche Übernahme kann später erfolgen. Zum Beispiel
liegt X7497 hinter der Schwelle X7467, aber sein Flag bei
+25.561.956 liegt noch **3.162 Takte hinter dem Nachlauf von N261**.
Der Test kontrolliert zusätzlich die X-Zählung ab jedem Eingang,
beide X-Koordinaten und die fünf Z-Werte im Speicher. Die letzte
beobachtete Position bleibt auf jeder Spur vor der nächsten Stufe.

Die Zuordnung gilt für die gebundenen Zustände und Pulsfolgen.
Eine andere zeitliche Lage der Zielübernahme kann einen anderen
Timer1-Pfad erfordern. Für die Lesefristen muss die Kombination
mit den übrigen Diensten gesondert geprüft werden.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkz_test
python3 -B -m joint.wait_rxforkz "$W/observe4" "$NEW" "$FORKCUT" "$FORKGRID" "$FORKFGSPAN"
```

SHA-256 von `WAIT_RXFORKZ` einschließlich LF
`4ce910ede834a464573fc03abe748e2cc3328473b6758f3adf309144b9f50c82`.
