# X44 · Timer1 und der Ringumlauf von N139 bis N158

[TAILX](wait_rxtailx.py) untersucht die 95 Schritte in 20
Empfangsfenstern von #2995. Ausgangspunkt ist [SLOWCUT](wait_rxslowcut.md)
bei C + 13.103.529 nach X4073. Die Prüfsumme über N102 bis N126
verwendet für N102 die volle Länge 30. Im tatsächlichen Schnitt hat
die Linie noch 11 Schritte. Die Geometrie und die Energiegrenzen
von N102 bis N105 stimmen mit [SLOWX](wait_rxslowx.md) überein.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N139 | X4095–4098 | – | – |
| N140 | X4123–4127 | – | X4123 |
| N141 | X4145–4149 | X4145 | X4146 |
| N142 | X4168–4171 | – | – |
| N143 | X4195–4199 | – | X4199 |
| N144 | X4218–4222 | – | – |
| N145 | X4235–4239 | X4237 | X4238 |
| N146 | X4256–4260 | – | X4260 |
| N147 | X4274–4278 | – | X4278 |
| N148 | X4291–4295 | – | – |
| N149 | X4311–4315 | – | – |
| N150 | X4331–4335 | – | – |
| N151 | X4349–4353 | – | X4352 |
| N152 | X4367–4371 | – | X4370 |
| N153 | X4388–4391 | X4389 | X4390 |
| N154 | X4406–4410 | – | – |
| N155 | X4426–4429 | – | X4428 |
| N156 | X4446–4450 | X4450 | – |
| N157 | X4467–4470 | – | – |
| N158 | X4485–4489 | – | X4489 |

## Preis des Ringumlaufs

X4450 wechselt von N114 auf N115. Die beiden Abfragen des
Nachfolgers sehen zuerst Platz 39 und danach Platz 0. Die erste
nimmt bei `0x30de4` den Zweig zu `0x30e50`, die zweite den zu
`0x30de6`. Der Kopf selbst wird über `0x2845c → 0x28486`
zurückgesetzt. Die Klasse `roundJoin` erfasst diese Zweige nur
teilweise. Die zusätzliche Klasse `wrapJoin` lässt beide Varianten
offen und begrenzt den Aufruf auf 3.283 bis 4.082 eigene Takte.
Die AVR-Proben prüfen bei jedem Linienwechsel die Reihenfolge der
beiden Abfragen und die Änderung des Kopfes.

## Energie und Vorhalt

N139 bis N143 verwenden 2.953 Takte ab Anker, N144 bis N154
3.092 und N155 bis N158 3.080. Schon vor der Bremsung berechnet
X4195 bis X4199 die Wurzel erneut. Der erste Energieabzug bei
X4200 beträgt 310.075. Beim Übergang auf N107 setzt X4206 den
Vorhalt von 13 auf 12 herab. Der Saldo −1 verrechnet sich bei
X4207 mit dem nächsten Grundschritt. Der Nettozähler bleibt
dabei auf 339. In der Gegenrichtung steigt die Energie nach
X4420 um 217.791. Dieser Zuwachs ist kleiner als die zulässigen
457.140 und führt direkt von 5.175 auf 5.196 Schritte je Sekunde.

Die Übertragung zwischen Fenstern ist eine Modellrechnung. In den
20 Fenstern prüfen drei Belegungen (3, 30, 40), drei AVR-Zustände
und vier OCR0A-Differenzen insgesamt 3.420 gekoppelte Aufrufe.
Alle zwölf Pfadklassen werden gegen die gewichteten Befehlsgraphen
geprüft. N144 und N154 beginnen mit aktivem Ausschalttermin.
Dort prüfen die Proben das Abschalten vor und nach dem ersten
Timer1-Aufruf. Die positiven E-Pulse setzen den rechtzeitigen
[COMPA-Einschub](wait_rxlead.md) voraus.

Bis N155 enthält der geprüfte Z-Block `[255, 256, 0, -1, -1]`,
ab N156 `[254, 256, 0, -2, -2]`. Der Prüfer fordert die passenden
Koordinaten bei Eintritt und den unveränderten Block nach jedem
Aufruf. Die Z-Korrektur bei X4441 liegt zwischen den Fenstern.
Sie ist separat nachzuweisen. Vor der gemeinsamen Zeitrechnung
müssen die beobachteten Schnitte mit `bind` bestätigt werden.
RX-Fristen und Hardwarefreigabe bleiben offen.

## Reproduktion

Die [Tests](wait_rxtailx_test.py) behandeln auch falschen
Vorhalt, fehlende Ausschalttermine und eine offene Z-Korrektur.
Eingaben sind die Ergebniszeilen mit LF und das Speicherbild nach
X4073 mit 8.704 Bytes und 32 Registern. Alternativ ersetzen die
sechs Simulationseingaben von TURNCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxtailx_test
python3 -B joint/wait_rxtailx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$SLOWX" "$SLOWCUT" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXTAILX` mit LF
`c3880c1fd57584e4fe941a63da1e0cf79bf73cfc7dff3e71455b4da60292131e`.
