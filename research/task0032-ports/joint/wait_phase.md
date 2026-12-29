# X44 · Voriger E-Vergleich ohne fest vorgegebene 185

**Mit 100 weiteren überprüften Vordergrundtakten kann das alte
OCR0A im betrachteten Betrieb beliebig sein.** Der [Prüfer](wait_phase.py)
ersetzt die feste 185 im [V2-Nachweis](wait_series.md) durch folgende
Bedingung. Bei −2.100 ist der Vordergrund erreichbar. Bis zur
Heizfunktion gelten die kurzen Rückwege von höchstens fünf Takten
und die bisherigen UART- und PWM-Bedingungen. COMPA ist bereits
aktiv. Es gibt kein altes Flag, keine Umprogrammierung und keine
erneute Freigabe vor dem betrachteten E-Puls. Dieser dauert 231
Takte und setzt OCR0A aus der Zählerprobe 188 auf 225. Andere
Vorgänger ohne Puls oder mit geändertem Intervall bleiben offen.

## Mögliche Vorgänger bei drei lückenlosen Bytes

Aus dem Zeitraster der [Probe](wait_credit.md) folgt für die
Vektorauswahl einschließlich der beiden Randtakte −1.785 bis −1.720.
Das Flag für OCR0A = q wird bei (q + 1 − 213) × 64 gesetzt,
mit Abstand 16.384 bei einem Umlauf. In das Zeitfenster ab −2.100
passen von allen 256 Werten nur 180 bis 185.

Die beiden älteren RX sind spätestens bei −1.926 beendet. Ohne
einen blockierenden TX würde COMPA bei q ≤ 184 spätestens bei
−1.792 + 5 = −1.787 gewählt. Das ist zu früh. Bei 185 würde
dagegen der RX für das drittletzte Byte vorziehen und COMPA zu
spät kommen. Deshalb muss unmittelbar vor dem Puls ein normaler
TX stehen. Seine Auswahl T liegt mit 74 Takten und einem bis fünf
Takten bis zur nächsten Auswahl zwischen **−1.864 und −1.795**.
Er kann nicht erst nach dem COMPA-Flag beginnen. Die vollständige
Gegenprobe über Flag, T und Folgebefehl lässt höchstens 183,
184 und 185 zu.

Wäre UDR seit −2.100 durchgehend frei, käme der TX trotz beider
RX spätestens bei −1.921 an die Reihe. Also wurde UDR für diesen
TX erst durch einen Wechsel ins Schieberegister ab −2.100 frei.
Das dabei gestartete Zeichen dauert 640 Takte. Das von T geladene
Zeichen beginnt damit frühestens bei −1.460 und spätestens bei
T + 640 ≤ −1.155. Die [Abschätzung für COMPB](wait_series.md)
liefert für die nächste Auswahl weiter höchstens −532. Das folgende
Zeichen beginnt zwischen **−820 und −490**. Es belegt die Leitung
bei allen vier benötigten Starts −489 bis −486.

## Paketbeginn nach der Bestätigung

Alle möglichen Enden des vorigen E-Pulses liegen in der
[Rückkehrspanne](wait_credit.md) für Position null. Für die
[Positionen eins und zwei](wait_origin.md) bleibt die erste
Ausgabe spätestens bei −1.834 auswählbar. Bis dahin reichen trotz
drei älterer RX noch 39 Takte bis zum frühesten zulässigen COMPA.
Der vierte RX würde schon vor −2.100 einen Verlust voraussetzen.
Damit gilt die bisher benutzte späteste Auswahl −1.821 auch hier.
Die Fallunterscheidung über die 22 Positionen bleibt unverändert.

Der [Gesamtlauf](wait_history.md) kontrolliert den längeren Abschnitt
auf allen vier Programmen und allen neun Reglerwegen. Die
[Tests](wait_phase_test.py) prüfen das Timer-Raster unabhängig durch
Abzählen und variieren die Freigabe von UDR zwischen −2.100 und T.
Der Einzelaufruf prüft nur die Zeitrechnung.

```sh
python3 -B joint/wait_phase.py
python3 -B -m unittest joint.wait_phase_test
```

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
