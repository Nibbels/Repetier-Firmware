# X44 · Vordergrund für N159 bis N175

**Die enge Kurve bleibt auch beim gesetzten Feature-Bit in N168
anwendbar.** Der [Prüfer](wait_rxnexttailfg.py) rechnet ab
dem letzten vollständig beobachteten Schleifenkopf vor dieser
Meldung. Das Ergebnis gilt von 14.821.732 bis einschließlich
16.388.825, jeweils in CPU-Takten ab C = 120.474.342 auf #2995.

| Zeitpunkt | Ereignis | Geprüfter Zustand |
|---:|---|---|
| 14.019.011 | Voriger Schleifenkopf | Druckzähler und Tick-Wort null |
| 14.787.290 | B30498 | Temperaturverwaltung möglich |
| 14.821.732 | Neuer Schleifenkopf | Druckzähler und Tick-Wort null, 3.236 Bytes gelesen |
| 15.590.106 | B30694 | Einzige neue Feature-Meldung bis B30889 |
| 15.592.034 | N168 nach X4700 | Tick-Wort 0x0100, Druckzähler null |
| 15.654.252 | Zweiter Schleifenkopf | Druckzähler und Tick-Wort null, 3.456 Bytes gelesen |

Ab dem [vorigen Schleifenkopf](wait_rxtailfg.md) sind höchstens
zwei Meldungen möglich. Nach der ersten Rückkehr bleibt nur
B30694. Auch eine erfolgreiche Probe löst damit keine dritte
Messung aus. Ein Einstieg mit gesetztem Bit allein wäre kein
gültiger Anfang dieser Zählung. Die [Tests](wait_rxnexttailfg_test.py)
verwerfen genau diesen Fall.

An beiden [neuen Schleifenköpfen](wait_rxnexttailcut.md) steht
der PC auf 0x36304 und der SP auf 8687. Bei E0 liegen 190 °C
Ist und 210 °C Soll vor. Unter den bisherigen G1- und
[Schreiberbedingungen](wait_rxfirstrevoke.md) reicht die Kurve
170, 171, 173, 175, 177, 179 und 203 für eine bis sieben
Öffnungen ab RETI.
 Für einen beliebigen Anschnitt kommen sechs
Takte hinzu. Alle Interruptkosten bleiben gesondert anzusetzen.

## Timer3 und Timer5

Die [bisherigen Schutzgrenzen](wait_rxnexttailgrid.md) reichen
über den COMPB-Nachlauf bis 16.391.353 hinaus. Die neuen
Ziele sind an beiden Schleifenköpfen und in allen Paketen
festgestellt.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 16.391.353 |
|---|---:|---:|---:|---:|
| Timer3 | 16.454.938 | 41.830 | 18.005.018 | 6.308 |
| Timer5 | 16.469.018 | 41.832 | 18.013.210 | 6.340 |

Das letzte Paketfenster endet bei 16.388.048, 778 Takte vor
B30889. Die Prüfung umfasst die Vordergrundkosten. Gemeinsame
RX-Fristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

## Wiederholung

`joint.wait_rxnexttailfg` liest TAILFG, TAILCUT, NEXTTAILGRID und
NEXTTAILCUT jeweils mit abschließendem LF.

SHA-256 von `WAIT_RXNEXTTAILFG` samt LF
`5900228235aeb6fe13f56b9506945c12e0b15b1a582d3fc0749d832c4e7ab1dd`.
