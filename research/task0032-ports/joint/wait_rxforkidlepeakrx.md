# X44 · N256 und N257 bis zum ersten Bremsabschnitt bei 500 ms

Die [gemeinsame Empfangsrechnung](wait_rxforkidlepeakrx.py)
für Arduino #2995 lässt in diesen Fenstern sowohl einen alten
als auch einen neuen Timer1 pro Lesefolge zu. Es gelten die
[Bewegungsbedingungen](wait_rxforkidlepeak.md) und die beiden
[gebundenen Eintritte](wait_rxforkfgspan.md). Zeitangaben
relativ zu C = 120.474.342.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Einzelalter gemessen | Ende mit Nachlauf |
|---|---:|---:|---:|---:|---:|
| N256 | 1.251 | 1.509 | 1.648 | 247 | +31.817.534 |
| N257 | 1.031 | 1.289 | 1.428 | 403 | +31.887.117 |

## Warum der Vorhalt keine weitere A-Freigabe benötigt

Bei X8184 gibt der Grundschritt den Kanal frei. Eine zweite
Freigabe im gleichen Timer1 würde vor der Abfrage bei
`0x2eea4` einen Puls und anschließend den Abschaltdienst
erfordern. Wie beim [gleichzeitigen Auftrag X1739](wait_rxfastx.md)
wird ab der frühesten möglichen Pulsauswahl gerechnet.

Die Frist bis zur Auswahl von A beträgt 900 Takte. Für B gelten
1.218 und für den Überlauf 1.303 Takte bis zur Rückkehr.
In den nächsten 2.469 Takten können deshalb höchstens ein B
und ein Überlauf auftreten. Nach der ersten A-Auswahl braucht
das nächste Flag mindestens 2.553 Takte. Bis zur Abfrage
reichen 364 eigene Takte, 231 für den Puls, 339 für B,
85 für den Überlauf und sieben Paare aus RX und TX.
Die Summe von **2.181 Takten** bleibt unter 2.469.
Der Kanal ist bei der Abfrage folglich noch aktiv.
Auch die zweite E-Buchung wird von diesem einen Start bedient.

## Gemeinsame Lesefristen

* Für N256 beginnt die mögliche A-Belastung frühestens
  bei +31.806.134. Bis dahin können B34652 und O9292
  keine erste Lesung mehr gemeinsam mit A verdrängen.
  Für jeden möglichen A-Dienst einschließlich der Abschaltung
  werden volle 231 Takte berechnet. Mit einem einzelnen B
  von 339 Takten liegt die engste erste Lesung bei
  84 + 33 + 231 + 339 + 564 = 1.251.
* Bei N257 bleibt A aus. Die Rechnung umfasst den Übergang
  in den Bremszustand bei X8197. Das Paar B34672 und O9297
  kostet zusammen 350 Takte.
* Der [Timer1-Nachweis](wait_rxforkmovetime.md) rechnet mit
  den Kontingenten für 14.700 Takte. Die Anlaufgrenzen
  betragen 521 und 527. Die ersten ausgeschlossenen Flags
  liegen bei +31.818.346 und +31.891.183, also 812 und
  4.066 Takte nach dem jeweiligen Nachlauf.

Die 126 Rechnungen nutzen die gemessenen Lesezeiten ausschließlich
zum anschließenden Vergleich. Seit N238 sind für die 500-ms-Fahrt
440 Bytes bedingt abgedeckt. Die Eingänge, Lücken zwischen den
Fenstern und Bedingungen für den Hardwareversuch bleiben gesonderte
Anforderungen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidlepeakrx_test
python3 -B -m joint.wait_rxforkidlepeakrx observe4 idle30-uprx.out idle30-peak.out fg30-forkfgspan.out cal28-forkgrid.out
```

SHA-256 von `WAIT_RXFORKIDLEPEAKRX` samt LF
`f8b7ad25803e77269eda6c14bb36adc11a27c9eb1b9608bd534201965b5e6097`.
