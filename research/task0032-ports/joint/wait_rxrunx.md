# X44 · Timer1 mit Beschleunigung in N208 und Z-Korrektur in N211

[RUNX](wait_rxrunx.py) untersucht 88 Schritte in N203 bis N218
für #2995. Das Speicherbild von [RISECUT](wait_rxrisecut.md)
nach X5727 bei C + 19.486.723 bindet die Linien N156 bis N175.
N156 bis N159 stimmen mit [RISEX](wait_rxrisex.md) überein.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N203 | X5757–5761 | X5761 | – |
| N204 | X5798–5803 | – | X5802 |
| N205 | X5822–5827 | – | X5822 |
| N206 | X5847–5851 | – | – |
| N207 | X5881–5885 | X5882 | X5883 |
| N208 | X5908–5913 | X5913 | – |
| N209 | X5941–5946 | X5943 | X5944 |
| N210 | X5972–5976 | X5974 | X5975 |
| N211 | X6001–6006 | X6004 | X6005 |
| N212 | X6032–6037 | X6035 | X6036 |
| N213 | X6061–6065 | X6065 | – |
| N214 | X6095–6100 | X6096 | X6097 |
| N215 | X6122–6126 | X6126 | – |
| N216 | X6153–6158 | X6157 | X6158 |
| N217 | X6182–6186 | – | – |
| N218 | X6214–6218 | X6218 | – |

## Übergang bei X5913

Die Linie N162 endet mit 5.999². N163 erlaubt 6.080². Der erste
Zuwachs von 457.140 ergibt 36.445.141 und eine Rate von 6.036.
Das Bremsflag bleibt gelöscht. Der Wechsel benötigt 3.275 bis
4.072 eigene Takte. Das Sollintervall ab Anker fällt von 2.668
auf 2.659 Takte. Die Sicherung für eine späte TOP-Schreibung
kann das gespeicherte Intervall verlängern.

Nach N208 bucht X5914 einen Basisschritt und X5915 erhöht den
Vorhalt von 13 auf 14. Es wird vorausgesetzt, dass beide Pulse
bis zum nächsten Eintritt bedient sind. N209 bis N218 verwenden
durchgehend 2.632 Takte ab Anker. Der Nettozähler erreicht 570
nach X6218.

## Alle sechs möglichen Z-Positionen in N211

Der Schnitt nach X6000 bei C + 20.429.838 hat Z251 und die
Korrektur −5. Am Eingang sind 1.486.526 Takte seit dem letzten
Z-Schritt vermerkt. Die Grenze aus [FULLX](wait_rxfullx.md)
liegt bei 51.017. Bei einer einzigen Veröffentlichung von −6
kann der Puls mit dem Linienwechsel oder der E-Buchung
zusammentreffen. Die unten angegebenen Takte enthalten den
eigenen Aufwand einschließlich RETI. Unterbrechungen bleiben
in der gemeinsamen Zeitrechnung zu berücksichtigen.

| Schritt | Ohne Korrektur | Mit Z-Puls | Timer1 bereits fällig |
|---|---:|---:|---:|
| X6001 bis X6003 | 1.181–1.382 | 1.457–1.691 | 1.184–1.526 |
| X6004 | 3.283–4.073 | 3.559–4.388 | 3.286–4.223 |
| X6005 bei OCR0A-Abstand 0 oder 1 | 1.301–1.510 | 1.577–1.819 | 1.304–1.654 |
| X6005 ab Abstand 2 | 1.319–1.528 | 1.595–1.837 | 1.322–1.672 |
| X6006 | 1.189–1.390 | 1.465–1.699 | 1.192–1.534 |

Der Z-Puls ist 84 eigene Takte hoch. Ein gesetztes OCF1A bei
`0x31130` verschiebt die Korrektur. Dabei speichert `0x4ff`
den ursprünglichen Zielwert plus eins. Bei X6004 kann der
anschließende Schreibschutz für TOP einen größeren Zählerwert
erzwingen. Die Probe endet bei der Verschiebung. Eine reguläre
Fortsetzung setzt voraus, dass die Fristrechnung den erneuten
Vergleich rechtzeitig ausschließt.

## Reproduktion

Drei Belegungen, drei AVR-Ausgangszustände, vier OCR0A-Differenzen
und die Varianten für N211 ergeben 5.220 Aufrufe in 19 Pfadklassen.
Die [Tests](wait_rxrunx_test.py) prüfen auch ein falsches
Bremsmodell, einen veralteten Vorhalt und unzulässige Z-Zustände.
Eingaben sind die Ergebniszeilen mit LF und die beiden Speicherbilder
mit jeweils 8.704 Bytes und 32 Registern. Alternativ ersetzen die
sechs Simulationseingaben von TAILCUT beide Speicherbilder.

```sh
python3 -B -m unittest joint.wait_rxrunx_test
python3 -B joint/wait_rxrunx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$RISEX" "$RISECUT" "$X5727" "$X6000" | sha256sum
```

SHA-256 von `WAIT_RXRUNX` mit LF
`22ccdc985e202c189c9dd00a39ab27341370154ff593a8c2a9b878fdfe6cd532`.
Die Veröffentlichung des Z-Sollwerts, COMPA und die RX-Fristen
sind separat nachzuweisen. Keine Hardwarefreigabe.
