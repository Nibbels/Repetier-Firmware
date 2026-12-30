# X44 · Letzte gemeinsame Lesefristen vor N238

**4.906 von 5.666 V2-Bytes je Referenzfahrt** einschließlich der
[4.840 vor N235](wait_rxflowspan.md). Die vier Fahrten haben
denselben Hostverlauf bis Ende N237. Der [Kalender](wait_rxlastgrid.md)
bindet die unterschiedlichen nächsten Startbits. Die [Eingänge](wait_rxlastcut.md),
[17 Schritte](wait_rxlastx.md) und [Vordergrundkosten](wait_rxlastfg.md)
betreffen noch den gemeinsamen Abschnitt.

Die Grenzen im [Prüfer](wait_rxlastspan.py) gelten auf Arduino #2995
für die gebundenen Zustände und Zeitlagen. Die drei Ränge zählen
ab dem ersten Byteende einer Wartezeit. Die Messwerte zählen ab
dem jeweils eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N235 | 1.238 | 1.485 | 1.569 | 629 |
| N236 | 1.159 | 1.417 | 1.556 | 228 |
| N237 | 1.238 | 1.485 | 1.569 | 356 |

N235 und N237 erlauben jeweils B und Überlauf zusammen mit OFF.
Für N237 liegt der Wechsel X6766 vor der Buchung X6767. Nach
der [achten Z-Korrektur](wait_rxfullz.md) zwischen N236 und N237
sind Soll und Ist bei −8. Die letzte Lesefrist bei +23.073.094
liegt 73.903 Takte vor dem frühesten Startbit des nächsten Pakets.

Der Prüfer vergleicht jeden Bytewert, die UDR-Lesung und die
Intervalle der RX-Routine in den vier Fahrten. Am Ende des
gemeinsamen Abschnitts hat der Bericht nur noch Anzahl und
letztes Byteende unter `observed`. Die Tabelle `next238` enthält
Pause in ms, Startbit und erstes Byteende für jede Fahrt.
O8763 bleibt im Bericht als möglicher Übertrag erhalten.
Die Voraussetzungen des gemeinsamen Abschnitts dürfen nicht
ohne erneute Prüfung über die vier Pausen hinweg benutzt werden.

Ab N238 fehlen noch 33 Pakete zu je 22 Bytes, zweimal zehn und
einmal 14 Bytes. Das sind 760 je Fahrt. Bei lückenlos aufeinander
folgenden Paketen kann sich eine Wartezeit über die Paketgrenze
hinweg erstrecken.

## Wiederholung

Die Dateien sind lokale Ergebniszeilen mit LF. An die Stelle des
Abbildverzeichnisses können die sechs Boot-Eingaben treten.

```sh
python3 -B -m unittest joint.wait_rxlastspan_test joint.wait_rxlastgrid_test
python3 -B -m joint.wait_rxlastspan observe4 flowspan27.out fg27-lastcut.out mot27-lastx.out cal25-lastgrid.out fg27-lastfg.out clk21-braketx.out snap28
```

SHA-256 von `WAIT_RXLASTSPAN` samt LF
`8e3471b64eb27ba553ca875001645222cf21016290d27dbfce87409b9c66b99c`.
