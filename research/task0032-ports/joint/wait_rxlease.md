# X44 · Timer5 vom Start bis zum Ende der vier Fahrten

**Die Timer5-Frist blieb in allen vier Referenzfahrten auf Arduino
#2995 durchgehend gültig.** Der kleinste Abstand zur Schutzgrenze
beträgt 1.463.422 CPU-Takte oder 91,46 ms bei 16 MHz. Damit ist eine
Voraussetzung der [Sendefristen](wait_activeclock.md) für diese
Verläufe geprüft. Der Befund umfasst den Abschnitt vor G28 und den
letzten Abschnitt ohne weitere Erneuerung.

| Pause vor N238 | Erneuerungen | Ende der Simulation | Takte vom Ende bis zum nächsten Vergleichsflag |
|---|---:|---:|---:|
| 0 ms | 88 | 152.266.570 | 2.236.854 |
| 200 ms | 89 | 153.024.757 | 3.068.171 |
| 275 ms | 89 | 153.797.327 | 2.312.753 |
| 500 ms | 91 | 157.049.279 | 2.259.521 |

Der [Beobachter](wait_rxlease.py) protokolliert jeden Schreibabschluss
des niedrigen OCR5A-Bytes ab dem Start bei 10.339.106. Der folgende
Programmzähler muss `0xefd2` sein. Die Erneuerung bei `0xefce`
übernimmt den 16-Bit-Wert. Der Timer läuft im Normalmodus mit
Teiler 256 und der gemeinsamen Phase null. Der Prüfer fordert für
jeden Lauf die [gebundene Hauptspur und alle RX-Intervalle](wait_rxchain.md).
Er führt das Peripheriemodell bis zum letzten Schleifenkopf fort.
Für OCF5A darf es kein einziges physisches Ereignis gegeben haben.

Zusätzlich zählt eine zweite Rechnung die globalen Takte des
Vorteilers über alle 16-Bit-Umläufe hinweg. Das erste Ziel ist
12.500. Bei jeder Erneuerung prüft sie Zählerstand und Abstand des
neuen Ziels. Vom Zähler beim Schreibabschluss aus bleiben 12.499
oder 12.500 Zählschritte bis zur Gleichheit. Das Vergleichsflag
folgt einen Schritt später. Die [verknüpfte Schutzabfrage](wait_activeclock.py)
kann bereits bei vier verbleibenden Schritten zur Gleichheit sperren.
Die zweite Rechnung zieht deshalb fünf Schritte vom Flagtermin ab.
Auch der folgende Schreibabschluss muss strikt vor diesem Zeitpunkt
liegen. Ein früher abgelaufener Vergleich kann so nicht durch einen
späteren Zählerumlauf verdeckt werden.

Der längste Abstand zwischen Erneuerungen beginnt bei 120.875.787
und endet bei 122.611.074. Bis zum Flag verbleiben 1.464.702 Takte,
davon 1.280 als Reserve für die Abfrage. Die [Tests](wait_rxlease_test.py)
decken eine Überschreitung erst im Nachlauf, exakten Gleichstand,
falsche Zielwerte, einen fremden Schreiber und einen Umlauf ab.

## Wiederholung

Mit aktiven Assertions und denselben Eingaben wie die
[Empfangsprüfung](wait_rxwindow.md), in ein neues Verzeichnis.
Die vier T5-Protokolle bleiben lokal und sind an ihre Prüfsummen gebunden.

```sh
python3 -B -m unittest joint.wait_rxlease_test
python3 -B joint/wait_rxlease.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" "$OUT" | grep '^WAIT_RXLEASE ' | sha256sum
```

SHA-256 der Ergebniszeile mit Kennung und LF
`d59d1b159418d74942b6424f6542d2d19303192930422cac22a8478bf1fa17c2`.
Vorausgesetzt sind die regulären Timerzugriffe und der Start des
Referenzmodells. Andere Zeitlagen, abweichende Software, tatsächliche
Watchdog-Bedienung und Hardware bleiben eigene Fragen.
