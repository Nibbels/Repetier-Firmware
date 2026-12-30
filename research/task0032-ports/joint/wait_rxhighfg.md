# X44 · Vordergrund für N91 bis N97

**Ab C + 8.421.651 gilt wieder die enge Schranke von 170 eigenen
Takten für die erste Öffnung nach RETI.** Bei zwei bis sieben
Öffnungen gelten 171, 173, 175, 177, 179 und 203 Takte. Für einen
beliebigen Anschnitt kommen sechs Takte hinzu. Alle unterbrechenden
Dienste sind getrennt zu berechnen. C ist 120.474.342.

## Temperatur und Druck

Die Rechnung für [N90](wait_rxhighspan.md) reicht bis zum letzten
Byteende bei 8.327.530 zuzüglich 1.919 Takten. B28934 ist bei
8.381.146 fällig. Bis zur Rückkehr zum Schleifenkopf kann die
Temperaturverwaltung laufen. Der [Prüfer](wait_rxhighfg.py)
übernimmt für diese Zeit die [breiten Kurven](wait_rxlatefg.md)
und erlaubt die enge Schranke erst nach der Rückkehr.

Am [geprüften Schleifenkopf](wait_rxhighcut.md) bei 8.421.651
stehen PC auf 0x36304 und SP auf 8687. Alle 1.740 Bytes sind
gelesen. Der Tick-Speicher ist leer, der COMPB-Zähler steht auf
neun. E0 ist ausgewählt und hat 190 °C Ist bei 210 °C Soll.
Damit ist die [Ablehnung der Druckbeobachtung](wait_rxfirstrevoke.md)
unter den bisherigen Schreiberbedingungen erneut belegt.

Der vorherige Schleifenkopf bei 7.706.678 liefert den
Druckzähler null. Ab dort sind vor B29325 höchstens zwei
Feature-Meldungen möglich. Nach der neuen Rückkehr bleibt nur
B29130 bei 9.183.962. Das reicht auch bei erfolgreicher Messung
nicht für die dritte Probe. Der nächste Temperaturtermin B29325
liegt bei 9.982.682.

## Timer3 und Timer5

Die seit 7.308.325 quittierte Timer3-Überlaufmeldung bleibt frei.
Am neuen Schleifenkopf und an allen sieben RX-Schnitten sind TOV3
und OCF3A gelöscht. Der nächste Timer3-Umlauf liegt erst bei
24.074.778. Die [bereits belegten Fristen](wait_rxlatelease.md)
decken auch die Zeit bis 9.982.681 zuzüglich 2.528 Takten für
einen noch laufenden COMPB ab. Dieser Vergleich setzt keine
Erneuerung durch B28934 voraus.

| Timer | Bisherige Schutzgrenze | Neues Vergleichsregister | Neue Schutzgrenze | Verbleibende Zählschritte bei 9.985.209 |
|---|---:|---:|---:|---:|
| Timer3 | 10.040.602 | 16.803 | 11.598.106 | 6.305 |
| Timer5 | 10.051.354 | 16.831 | 11.612.954 | 6.363 |

Die neuen Schutzgrenzen sind aus den am Schleifenkopf erfassten
Registern abgeleitet. Die Rechnung verlangt den bisherigen
Timerbetrieb und die geprüften Schreiber für die Heiz- und
Fortschrittsüberwachung.

## Reichweite

Für jedes Paket N91 bis N97 liegt der vollständige Abschnitt
vom beobachteten Timer1-Schnitt bis zum letzten Byteende zuzüglich
1.919 Takten innerhalb des engen Fensters. Der letzte Abschnitt
endet bei 9.050.749, noch vor B29130. Unter den bisherigen
Bedingungen reicht die Vordergrundkurve bis einschließlich
9.982.681. Dazu gehören die belegte Queue, der reguläre
G1-Vordergrund, der fortgesetzte Timer0-Kalender und das
Ausbleiben von Bedienaktionen, zusätzlichen Temperaturbefehlen,
Fehlerpfaden und neuer COMPA-Freigabe im Vordergrund.

Die Prüfung ordnet die Vordergrundkosten zu. Bewegungswege,
gemeinsame RX-Fristen und eine Freigabe am Gerät bleiben
gesonderte Aufgaben.

## Wiederholung

Die Argumente sind die Ergebniszeilen `WAIT_RXLATEFG`,
`WAIT_RXLATELEASE`, `WAIT_RXHIGHCUT` und `WAIT_RXHIGHSPAN`
in dieser Reihenfolge jeweils mit LF. Der Prüfer und die
[Tests](wait_rxhighfg_test.py) verlangen aktive Assertions.

SHA-256 von `WAIT_RXHIGHFG` samt LF
`055af3dbc2866bb479776d949b9bfca7b42b2a4e1daba175c6a1ad1c831fc735`.
