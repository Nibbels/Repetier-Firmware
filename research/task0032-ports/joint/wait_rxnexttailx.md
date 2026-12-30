# X44 · Timer1 bei voller Warteschlange und im Bremsfenster N173

[NEXTTAILX](wait_rxnexttailx.py) verwendet die Berechnung aus
[TAILX](wait_rxtailx.md) für 81 Schritte der Pakete N159 bis N175.
Das Speicherbild von [TAILCUT](wait_rxtailcut.md) bei C + 14.735.289
zeigt nach X4484 noch 27 von 30 Schritten auf N116. Die Prüfsumme
über N116 bis N132 verwendet die ursprüngliche Länge. Geometrie
und Energiegrenzen stimmen für N116 bis N126 mit TAILX überein.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N159 | X4509–4513 | X4511 | X4512 |
| N160 | X4532–4536 | – | X4532 |
| N161 | X4556–4559 | – | X4558 |
| N162 | X4578–4581 | – | – |
| N163 | X4597–4601 | – | – |
| N164 | X4617–4621 | – | – |
| N165 | X4639–4643 | – | X4641 |
| N166 | X4658–4661 | – | – |
| N167 | X4678–4682 | – | – |
| N168 | X4701–4705 | – | X4702 |
| N169 | X4721–4724 | X4724 | – |
| N170 | X4745–4749 | – | X4748 |
| N171 | X4776–4780 | – | X4776 |
| N172 | X4806–4810 | – | X4809 |
| N173 | X4844–4848 | X4846 | X4847 |
| N174 | X4867–4871 | – | X4870 |
| N175 | X4897–4901 | – | X4898 |

## Bremsung und Übergang

Die Intervalle ab Anker vor der TOP-Sicherung betragen für
N159 bis N164 3.080 Takte. X4633 erhöht die Energie um 344.025.
Für N165 bis N172 ergeben sich 3.060 Takte. Der Vorhalt bleibt
über die ganze Rechnung von X4484 bis X4901 bei zwölf Schritten.
Der Nettozähler steigt von 370 auf 418.

X4843 zieht zunächst 367.136 ab. N173 beginnt danach mit aktivem
Bremsbit, Restlänge drei, Energie 26.975.305 und Rate 5.193.
Die folgenden zwei Abzüge betragen jeweils 457.140. X4844
verwendet den [ungerundeten Bremsweg](wait_rxturnx.md) mit
1.372 bis 2.207 eigenen Takten. X4845 rundet den Vorhalt auf
und kostet 1.380 bis 2.215 eigene Takte. X4846 wechselt auf N128
bei 5.105 Schritten je Sekunde. Die fünf Intervalle betragen
3.095, 3.121 und dreimal 3.135 Takte. Für N174 und N175
bleibt das Intervall bei 3.135.

## Kopplung und Grenzen

Die neun Pfadklassen werden für drei Belegungen (3, 30, 40),
drei AVR-Ausgangszustände und vier OCR0A-Abstände geprüft.
Die 2.916 Timer1-Aufrufe schließen die volle Warteschlange ein.
Bei 40 Einträgen sind Kopf und Schreibindex gleich. Der separate
Belegungszähler und die zwei Nachfolger müssen trotzdem stimmen.

Für N159 bis N172 wird der Z-Block `[254, 256, 0, -2, -2]`
gesetzt und nach jedem Schritt geprüft. Ab N173 gilt
`[253, 256, 0, -3, -3]`. Der Übergang bei X4838 liegt außerhalb
der berechneten Fenster. Die beobachteten Eingangsschnitte
müssen über `bind` bestätigt werden. Der [COMPA-Einschub](wait_rxlead.md)
vor der Rundung, die Z-Korrektur zwischen den Fenstern und die
RX-Fristen bleiben separat nachzuweisen. Keine Hardwarefreigabe.

## Reproduktion

Die [Tests](wait_rxnexttailx_test.py) prüfen auch ein fehlendes
Bremsbit, eine veraltete Rate und eine offene Z-Korrektur.
Eingaben sind die Ergebniszeilen mit LF und das Speicherbild
nach X4484 mit 8.704 Bytes und 32 Registern. Alternativ ersetzen
die sechs Simulationseingaben von TAILCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxnexttailx_test
python3 -B joint/wait_rxnexttailx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$TAILX" "$TAILCUT" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXNEXTTAILX` mit LF
`ee72c9564d39a883c1f15cdce0ec5f10a37325b2a0ab62b5399c82560917095a`.
