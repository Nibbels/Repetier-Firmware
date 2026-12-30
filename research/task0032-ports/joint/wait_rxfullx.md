# X44 · Timer1 mit möglicher Z-Korrektur in N185

[FULLX](wait_rxfullx.py) untersucht die 54 Schritte der zwölf
Empfangsfenster von N176 bis N187 für #2995. Die Eingänge sind
die vollständige Warteschlange nach X4896 bei C + 16.370.157
und der Zustand nach X5200 bei C + 17.615.258. Der Prüfer bindet
die Linien N129 bis N143 und den Rest von elf Schritten in N129.

| Paket | Erfasste Schritte | Positiver E-Puls |
|---|---|---|
| N176 | X4928–4931 | X4928 |
| N177 | X4959–4962 | X4961 |
| N178 | X4988–4992 | X4989 |
| N179 | X5019–5023 | X5022 |
| N180 | X5054–5058 | – |
| N181 | X5079–5082 | X5081 |
| N182 | X5110–5114 | X5114 |
| N183 | X5139–5143 | X5142 |
| N184 | X5171–5174 | – |
| N185 | X5201–5204 | X5203 |
| N186 | X5238–5241 | – |
| N187 | X5266–5270 | X5266 |

X5058 reduziert die Energie zunächst um 151.860. Zwischen N185
und N186 steigt die Rate von 5.045 auf 5.675 Schritte je Sekunde.
Die Rechnung begrenzt die Energie pro Schritt durch die
Eingangsenergie plus 457.140 je gefahrenem Schritt, die Höchstrate
im Quadrat und die Ausgangsenergie plus 457.140 je Restschritt.
Die zusätzliche positive Vorhaltbuchung bei X5226 wird bis zum
nächsten Schnitt als bedient vorausgesetzt. Vorhalt und Nettozähler
müssen nach X5237 bei 13 und 457 stehen.

## Z-Korrektur an jeder der vier Positionen

Die Position am Eintritt ist Z253 mit Ziel und Istkorrektur −3.
Für eine einzelne neue Sollkorrektur −4 erfasst der Prüfer den
negativen Z-Schritt an jeder der Positionen X5201 bis X5204
sowie die Fahrt ohne neue Veröffentlichung. X5203 kann gleichzeitig
einen positiven E-Puls buchen. Die Prüfung umfasst beide
OCR0A-Zweige und die 84 eigenen Takte des hohen Z-Pulses.

| Eigene Takte | Ohne Z-Puls | Mit Z-Puls | T1 bereits fällig |
|---|---:|---:|---:|
| X5201, X5202 oder X5204 | 1.189–1.390 | 1.465–1.699 | 1.192–1.534 |
| X5203 bei OCR0A-Abstand 0 oder 1 | 1.301–1.510 | 1.577–1.819 | 1.304–1.654 |
| X5203 ab Abstand 2 | 1.319–1.528 | 1.595–1.837 | 1.322–1.672 |

Bei `0x31130` kann ein bereits gesetztes OCF1A die Korrektur
verschieben. Die getrennten `wait`-Pfade lassen den Sollwert offen
und prüfen das gespeicherte Folgeintervall TOP + 1. Dort endet
die Probe, weil dieser Übertrag den nächsten Eintritt verändert.
Für die reguläre Fortsetzung muss die gemeinsame Zeitrechnung
ein erneutes Compare vor dem Abschluss ausschließen. Der lange
TOP-Pfad folgt bereits aus der Ankeruntergrenze plus 3.172 Takten.
Damit lässt sich der Mindestabstand nach dem Lesen von TCNT0
auch für den verschobenen Pfad bestimmen.

Das geprüfte Zeitkonto bei `0x208` enthält am Eingang 1.477.940.
Für den Abstandswert bis 15 verlangt der verknüpfte Code höchstens
15 × 3.001 + 6.002 = 51.017 Takte. Das Speicherbild bestätigt
außerdem die aktive Z-Korrektur und die negative Richtungsprüfung
bei 253 Schritten über der unteren Grenze −1.664. Vorausgesetzt
sind ein unveränderter gesunder Betriebszustand, kein Überlauf
des Zeitkontos und höchstens eine Veröffentlichung. Der Zeitpunkt
der Veröffentlichung und die RX-Fristen bleiben separat zu belegen.

## Reproduktion

Drei Belegungen, drei AVR-Ausgangszustände, vier OCR0A-Differenzen
und die Varianten für N185 ergeben 2.880 Aufrufe. Die [Tests](wait_rxfullx_test.py)
umfassen auch einen zu kleinen Zeitabstand und veraltete Z-Werte.
Eingaben sind die Ergebniszeilen mit LF und die beiden Speicherbilder
mit jeweils 8.704 Bytes und 32 Registern. Alternativ ersetzen die
sechs Simulationseingaben von TAILCUT beide Speicherbilder.

```sh
python3 -B -m unittest joint.wait_rxfullx_test
python3 -B joint/wait_rxfullx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$NEXTTAILX" "$NEXTTAILCUT" "$X4896" "$X5200" | sha256sum
```

SHA-256 von `WAIT_RXFULLX` mit LF
`ce2d091216bb28fbf6403fa3f996fb84acf01711bc54cfa19eba8a4304f20151`.
Keine Hardwarefreigabe.
