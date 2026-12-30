# X44 · Vordergrund nach B28543 und Timer3-Umlauf

Die enge Vordergrundschranke gilt auf Arduino #2995 unter den
bisherigen Betriebsbedingungen für **zwei getrennte Zeitfenster**.
Alle Zeiten sind Takte ab C = 120.474.342. Beide Grenzen sind
eingeschlossen.

| Fenster | Von | Bis | Eintritt | RX-Schnitte |
|---|---:|---:|---|---|
| 0 | 6862605 | 7297561 | Rückkehr nach B28543 | N77 bis N80 |
| 1 | 7355838 | 8381145 | Rückkehr nach TOV3 | N81 bis N83 |

Für eine bis sieben Öffnungen nach RETI gelten 170, 171, 173,
175, 177, 179 und 203 eigene Takte. Für einen beliebigen Anschnitt
kommen sechs Takte hinzu. Die Kosten aller unterbrechenden
Dienste sind separat zu rechnen. Das gesamte für eine Rechnung
benötigte Intervall muss in einem Fenster liegen. Der
[Prüfer](wait_rxlatefg.py) ordnet jeden Schnitt bis zum ersten
Byteende zu. Er leitet daraus keine Frist für das ganze Paket ab.

## Rückkehr aus der Temperaturverwaltung

Am [Schleifenkopf](wait_rxnextcut.md) bei 6.491.105 stehen die
beiden Tick-Bits und der Druckzähler auf null. Die nächsten
möglichen Meldungen vor B28934 sind B28543 bei 6.779.610 und
B28739 bei 7.582.426. Unter den [Schreiberbedingungen](wait_rxpostfg.md)
ist die dritte Druckprobe ausgeschlossen. B28543 kann die
Temperaturverwaltung beginnen. Die Rückkehr zum Schleifenkopf
bei 6.862.605 belegt ihr Ende im beobachteten Lauf. Das aktive
Hotend zeigt 190 °C bei 210 °C Sollwert. Ohne weiteren
Temperaturtick, Werkzeugwechsel oder neuen Sollwert bleibt die
[Ablehnung der Druckbeobachtung](wait_rxfirstrevoke.md) erhalten.

## Unterbrechung der Gültigkeit

Bei 7.297.562 läuft Timer3 um. Die [Kurve ohne
Synchronisierung](wait_rxfront.md) darf ab hier vorerst nicht
weiterverwendet werden. Der Timer5-Umlauf bei 7.305.242 liegt
ebenfalls in dieser Lücke. Die [Heizfristen](wait_rxlatelease.md)
decken beide Umläufe ab.

Im Referenzlauf wurde TOV3 bei 7.308.325 quittiert. Der
[Kontrollfluss](../solo_adc_wrap.py) enthält den Test vor jeder
ADC-Veröffentlichung, auch bei B28672. Allein eine Quittierung
würde eine im Vordergrund noch offene Synchronisierung zulassen.
Erst der erneute Schleifenkopf bei 7.355.838 schließt diesen
Überhang aus. Dort sind TOV3 und das Compare-A-Flag von Timer3
frei. Der nächste Umlauf folgt erst 16.777.216 Takte nach dem
vorigen. Der erneute Abgleich von Temperaturwerten, Tick-Bits und
Druckzähler erlaubt daher Fenster 1 bis unmittelbar vor B28934.
Das gilt auch bei der offenen Feature-Arbeit nach B28739.

Es gelten ein belegter Ring, freie Heiz- und Fortschrittsfristen,
das fortgesetzte Timer0-Raster, der aktive G1-Vordergrund und die
übrigen Voraussetzungen von POSTFG. Der Nachweis bleibt an die
bestätigten Rückkehrpunkte gebunden. Keine Hardwarefreigabe.

## Wiederholung

Der Prüfer benötigt die Ergebniszeilen `WAIT_RXPOSTFG`,
`WAIT_RXNEXTCUT` und `WAIT_RXLATELEASE` samt LF in dieser
Reihenfolge. Die [Tests](wait_rxlatefg_test.py) prüfen auch
Intervallgrenzen, ausstehende Meldungen, falsche Timer-Epochen
und die dritte Druckprobe. Aktive Assertions sind erforderlich.

SHA-256 von `WAIT_RXLATEFG` samt LF
`db97a24d56028da583db9e926e974be92bedcc212dcfc35918a7032d6bd7bc79`.
