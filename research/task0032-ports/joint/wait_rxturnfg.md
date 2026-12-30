# X44 · Vordergrund für N107 bis N122

**B29521 kann die dritte Druckprobe auslösen.** Der [Prüfer](wait_rxturnfg.py)
grenzt diesen Abschnitt aus. Die nächste Prüfung beginnt erst an
einem neu beobachteten Schleifenkopf mit leerem Tick-Speicher und
zurückgesetztem Probenzähler. Die Zeiten sind CPU-Takte ab
C = 120.474.342.

| Pakete | Enges Intervall einschließlich | Probenzähler | Letztes Byteende plus 1.919 |
|---|---|---:|---:|
| N107 bis N114 | 10.037.538 bis 10.785.497 | 2 | 10.785.057 |
| N115 bis N122 | 10.845.612 bis 11.584.217 | 0 | 11.514.379 |

An beiden [Schleifenköpfen](wait_rxturncut.md) steht der PC auf
0x36304 und der SP auf 8687. Das Empfangsregister ist leer.
Die 2.092 bzw. 2.268 angekommenen Bytes sind gelesen. Der
COMPB-Zähler steht auf 13 bzw. 210. B29325 bei 9.982.682
und B29521 bei 10.785.498 liegen vor der jeweiligen Rückkehr.
Im ersten Intervall bleibt der letzte Paketabschluss 441 Takte
vor dem möglichen dritten Messwert. Im zweiten Intervall ist
bis B29716 bei 11.584.218 keine weitere Meldung fällig.

Damit gilt in beiden Intervallen die [enge Vordergrundkurve](wait_rxhighfg.md)
von 170, 171, 173, 175, 177, 179 und 203 eigenen Takten für
eine bis sieben Öffnungen nach RETI. Ein beliebiger Anschnitt kostet
bis zu sechs zusätzliche Takte. Das setzt den geprüften G1-Pfad,
die belegte Queue und die bisherigen Schreibergrenzen voraus,
einschließlich der [ausgeschlossenen Freigabe im Vordergrund](wait_rxfirstrevoke.md).
Temperaturdienst und mögliche Druckentscheidung zwischen den
Intervallen sind von der engen Kurve ausgenommen.

## Timer3 und Timer5

Die bisherige [Schutzrechnung](wait_rxturngrid.md) deckt beide
Intervalle bis 11.586.745 einschließlich des COMPB-Nachlaufs.
Die neuen Ziele sind am ersten Schleifenkopf und an allen 16
Paketgrenzen geprüft. Die Schutzgrenzen sind aus dem jeweiligen
letzten Umlauf, einem Teiler von 256 und vier Zählschritten
Abstand berechnet.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 11.586.745 |
|---|---:|---:|---:|---:|
| Timer3 | 11.598.106 | 23.123 | 13.216.026 | 6.369 |
| Timer5 | 11.612.954 | 23.131 | 13.225.754 | 6.407 |

Der nächste Timer3-Umlauf liegt bei 24.074.778. Die Timer3-Flags
für Überlauf und Vergleich A sind an beiden Schleifenköpfen und
allen Paketgrenzen gelöscht. Bewegungszeiten, gemeinsame
RX-Fristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

## Wiederholung

`joint.wait_rxturnfg` liest HIGHFG, TURNGRID und TURNCUT in
dieser Reihenfolge, jede Ergebniszeile mit LF. Die [Tests](wait_rxturnfg_test.py)
verwerfen insbesondere die Überbrückung der dritten Druckprobe und
eine verkürzte Schutzfrist.

SHA-256 von `WAIT_RXTURNFG` samt LF
`840261586a8efb03ac4e9a85ce221a687e1d2c84b03ad2e544db62d645661dce`.
