# X44 · Timer1 an den Bremsgrenzen in N107 bis N122

[TURNX](wait_rxturnx.py) berechnet die 87 Schritte in den 16
Empfangsfenstern für #2995. Die Eingangstabelle enthält die 24
vollständigen Einträge N73 bis N96 aus [MORECUT](wait_rxmorecut.md)
bei C + 9.919.054 nach X3154. N73 bis N75 stimmen mit
[MOREX](wait_rxmorex.md) überein. Nach X3200 sind noch ein X-Schritt
auf N73, 17 Schritte Vorhalt und 227 ausgegebene E-Schritte vorhanden.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N107 | X3201–3207 | X3201 | X3202 |
| N108 | X3246–3251 | – | X3247 |
| N109 | X3277–3282 | – | X3278 |
| N110 | X3305–3309 | – | – |
| N111 | X3342–3346 | – | – |
| N112 | X3370–3374 | – | X3374 |
| N113 | X3397–3401 | – | – |
| N114 | X3423–3428 | – | – |
| N115 | X3451–3455 | – | X3452 |
| N116 | X3475–3479 | X3475 | X3476 |
| N117 | X3502–3506 | X3505 | X3506 |
| N118 | X3526–3531 | – | X3526 |
| N119 | X3559–3564 | – | X3559 |
| N120 | X3586–3590 | – | X3590 |
| N121 | X3609–3613 | – | – |
| N122 | X3634–3638 | – | X3635 |

## Eintritt in die Bremsung

Für Xk verwendet der Prüfer das Minimum der beiden
Energiewerte `vmax²` und `exitEnergy + (last-k) × 457140`.
Aus den ganzzahligen Wurzeln für k und k+1 folgt das aufgerundete
Intervall `32000000 / (v[k] + v[k+1])` vor der TOP-Sicherung.
Sämtliche Summen liegen zwischen 8.192 und 16.383.

X3201 wechselt vom Ringplatz 38 auf 39. N74 beginnt mit 7.673
Schritten je Sekunde und endet bei 6.821. Die ungleichen Energien
58.874.929 und 46.526.041 ändern die Zweige bei `0x3167a` und
`0x316d4`. Der Horizont wird `0xffffffff`. Bereits X3202 rechnet
die Wurzel erneut, obwohl beide Raten noch 7.673 betragen. X3203
reduziert die Energie zuerst um 6.108. Der volle Abzug von 457.140
beginnt bei X3204. Bis X3207 lauten die Intervalle 2.086, 2.086,
2.086, 2.090, 2.098, 2.107 und 2.115 Takte. Das Bremsbit bleibt
hier null. Bei den späteren Bremsungen in N111 und N119 hat es
den Wert eins und der Horizont beträgt 102 bzw. 82.

| Schritte | Untergrenze | Obergrenze in eigenen Takten |
|---|---:|---:|
| X3201 | 3.476 | 4.465 |
| X3202 und X3559 bei OCR0A-Abstand 0 oder 1 | 1.484 | 2.327 |
| X3202 und X3559 bei größerem Abstand | 1.502 | 2.345 |
| X3203–3207 | 1.372 | 2.207 |
| X3342–3345 und X3560–3564 | 1.380 | 2.215 |
| X3346 | 1.447 | 2.290 |

Die Wurzelpfade lassen die datenabhängigen Korrekturen innerhalb
der Schleifengrenzen offen. Für die Division gelten die bisherigen
Schranken aus [DEBT](wait_rxdebt.md). Bei den beiden übrigen
Linienwechseln und der konstanten Fahrt gelten die Klassen aus
[HIGHX](wait_rxhighx.md) und [NEXTX](wait_rxnextx.md).

## Vorhalt und Kopplung

Die E-Phase gehört zur Linie vor Xk. Der Vorhalt verwendet die
abgeschlossene Rate und den Faktor der danach aktiven Linie.
X3338 gibt zuerst einen positiven Puls aus. Die Verringerung des
Vorhalts von 16 auf 15 hinterlässt anschließend −1. Bei Eintritt
in N111 stehen 243 Netto-E-Schritte und der Saldo `0xffff` im
Zustand. X3346 verrechnet den nächsten Grundschritt damit. Der
Nettozähler bleibt bei 243, ohne neue COMPA-Buchung. N114 und
N121 beginnen dagegen mit noch aktivem Ausschalttermin. Bei N118
liegt der verwendete Schnitt schon nach X3525.

Drei Belegungen (3, 27, 40), drei AVR-Ausgangszustände und vier
OCR0A-Differenzen ergeben 3.132 gekoppelte Timer1-Aufrufe.
Der Prüfer kontrolliert jeden durchlaufenen Befehlspfad und seine
Kantenkosten sowie TOP, die aktiven Deskriptoren und die Zustände
nach jedem Schritt. Die Übertragung zwischen Empfangsfenstern
ist eine Modellrechnung. Vor der gemeinsamen Zeitrechnung muss
`bind` jeden beobachteten Ausgangszustand einschließlich beider
Nachfolger bestätigen. Bei den positiven Buchungen wird [COMPA
vor der Rundung](wait_rxlead.md) eingesetzt. Der rechtzeitige
Einschub, die Ausschalttermine und die RX-Fristen bleiben separat
zu belegen. Keine Hardwarefreigabe.

## Reproduktion

Die [Tests](wait_rxturnx_test.py) prüfen auch verlorene E-Schulden,
veraltete Austrittsenergien und falsche Bremsbits. Eingaben sind
die beiden Ergebniszeilen mit LF und das Speicherbild nach X3154
mit 8.704 Bytes und 32 Registern. Alternativ ersetzen die sechs
Simulationseingaben von MORECUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxturnx_test
python3 -B joint/wait_rxturnx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$MOREX" "$MORECUT" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXTURNX` mit LF
`15b64062205f2f9cc947f795280fb0a30a7994f87eb722a2a992e77f2476bb31`.
