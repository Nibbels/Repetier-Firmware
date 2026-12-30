# X44 · COMPB mit Ausgleich und Watchdog bei B26937

**B26937 benötigt auf Arduino #2995 höchstens 354 eigene CPU-Takte
von der Auswahl bis einschließlich RETI.** Der [Prüfer](wait_rxcomp.py)
setzt das [reguläre COMPB-Raster](wait_rxpoll.md) seit dem Start,
eine warme ADC-Probe, X24 aus, keinen Timer3-Umlauf und störungsfreien
Betrieb voraus.

Der Rest von 26.937 bei Division durch 125 beträgt 62. Damit erreicht
der wechselnde 62/63-Zähler null. Der alte PWM-Wert 112 schließt den
Heizungsrahmen aus. Beim neuen Wert 114 ist Bit 2 frei, damit entfällt
die Tastenabfrage. Die Probe 25 von 32 veröffentlicht keinen ADC-Wert.

Am Vergleich `0xdef8` trennt der Prüfer die beiden Nachfolger im
Graphen mit 17.013 Zuständen. Über `0xdefa` genügen unter denselben
übrigen Bedingungen 286 Takte. Der Weg über `0xdefc` enthält beide
Varianten des Nachladens, das Setzen von `compensationTick` und den
Aufruf von `pingWatchdog` bei `0xdf1a`. Die Fortschrittsprüfung und
beide Polaritäten des Ausgangs bleiben zugelassen. Beide Maxima zählen
nur vollständige Wege bis RETI. Die spätere Neuberechnung des Z-Ziels
im Vordergrund gehört zur [getrennten Bewegungsprüfung](wait_rxv2.md).

```sh
python3 -B -m unittest joint.wait_rxcomp_test
python3 -B joint/wait_rxcomp.py "$W/source" "$W/2995.zip" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`4ead3dae9c98ce79aa9a32e50b8405db05112daf560a1ceeb11e79a8f464c89d`.
