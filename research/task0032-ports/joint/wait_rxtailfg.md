# X44 · Vordergrund für N139 bis N158

In N139 wird B30107 bei 13.185.754 fällig. Bis dahin sind
seit dem ersten Byteende 2.748 Takte vergangen. Der
[Prüfer](wait_rxtailfg.py) kalkuliert den gesamten Abschnitt
von 13.182.954 bis 13.198.365 mit der [Temperaturkurve bei
Bettanforderung null](wait_rxpostfg.md). C ist 120.474.342,
angegeben sind CPU-Takte ab C auf #2995.

| Pakete | Geprüftes Intervall einschließlich | Probenzähler am Anfang | Eigene Takte ab RETI bis zur ersten Öffnung |
|---|---|---:|---:|
| N139 | 13.182.954 bis 13.198.365 | 1 | 368 |
| N140 bis N148 | 13.277.923 bis 13.988.569 | 2 | 170 |
| N149 bis N158 | 14.019.011 bis 14.787.289 | 0 | 170 |

Bei zwei bis sieben Öffnungen sind es für N139 höchstens
370, 372, 374, 376, 378 und 380 eigene Takte. Für die beiden
engen Abschnitte gelten 171, 173, 175, 177, 179 und 203 Takte.
Ein beliebiger Anschnitt kostet bis zu sechs Takte zusätzlich.

## Dritte Probe

Am [letzten Schleifenkopf nach B29912](wait_rxslowfg.md)
ist bereits eine Probe vorhanden. B30107 kann genau eine weitere
Meldung bewirken. Die dritte Probe bleibt vor B30303 unmöglich.
Bei 13.988.570 kann sich das ändern. Die enge Rechnung endet
deshalb einen Takt vorher. Erst am [Schleifenkopf](wait_rxtailcut.md)
bei 14.019.011 ist der Zähler wieder null.

Beide neuen Schleifenköpfe haben PC 0x36304 und SP 8687.
Alle 2.818 bzw. 3.016 Bytes sind gelesen. Die Tick-Bits
sind gelöscht. Bei E0 liegen 190 °C Ist und 210 °C Soll
vor. Damit greifen die [bisherigen Bedingungen für den
Kontexttest](wait_rxfirstrevoke.md) bis zur nächsten
Temperaturverwaltung bei B30498. Interruptkosten und die
gemeinsamen Lesefristen sind gesondert nachzuweisen.

## Timer3 und Timer5

Die [bisherigen Schutzgrenzen](wait_rxtailgrid.md) reichen
über den COMPB-Nachlauf bei 14.789.817 hinaus. Die neuen
Registerwerte sind ab dem ersten Schleifenkopf zusätzlich
an jedem späteren Paketanfang geprüft.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 14.789.817 |
|---|---:|---:|---:|---:|
| Timer3 | 14.858.010 | 35.775 | 16.454.938 | 6.509 |
| Timer5 | 14.867.994 | 35.800 | 16.469.018 | 6.564 |

## Wiederholung

`joint.wait_rxtailfg` liest SLOWFG, SLOWCUT, TAILGRID und
TAILCUT jeweils mit abschließendem LF. Die [Tests](wait_rxtailfg_test.py)
verwerfen das Überschreiten der Druckgrenze und einen
abweichenden Bettzustand. Keine Hardwarefreigabe.

SHA-256 von `WAIT_RXTAILFG` samt LF
`1494aba6b99fad2c343082500925a586896daf52827adda760104cbeb14b54f7`.
