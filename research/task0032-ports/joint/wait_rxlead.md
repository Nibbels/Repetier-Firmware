# X44 · Positiver E-Puls vor der Vorhaltrundung

Der [Einschub](wait_rxlead.py) führt in einer verknüpften
Timer1-Probe auf Arduino #2995 den echten COMPA-Vektor 21
unmittelbar vor `cli` bei `0x312c8` aus. Die Reihenfolge ist
künstlich vorgegeben. Ob der Puls im Zeitfenster schon vorher
ausgeführt sein muss, ist am jeweiligen Graphen zu belegen.

```python
with lead.pulse(cpu) as events:
    cpu.vector(17)
assert events == [231]
```

Der zweite Interpreter übernimmt den Befehlszustand samt
Stackzeiger und teilt den AVR-Speicher. Er führt eine eigene
Zeitsumme, Registerkopie, Aufrufliste und Kantenspur. So bleibt
die Timer1-Spur ohne eingerechnete Interruptkosten auswertbar.
Die E-Buchung und die Änderungen an Timer0 sind dagegen in
beiden Instanzen sichtbar. Das ursprüngliche Timer1-Registerbild
bleibt beim Wiedereintritt erhalten.

Der Einschub verlangt gesetztes I-Bit, genau einen ausstehenden
positiven Schritt und freigegebenes OCIE0A. Beim Vektoreintritt
setzt die vorhandene Prüfumgebung TCNT0 auf den Vergleichswert.
Der [Dienstprüfer](wait_rxrasterx.py) kontrolliert den Saldo null
nach dem Puls und die 231 eigenen Takte bis RETI. Der nachfolgende
Sperrdienst bleibt offen. Daraus folgt keine reale Phasenlage.

Die [Tests](wait_rxlead_test.py) prüfen die Trennung von Register-
und Speicheränderungen sowie fehlenden, gesperrten und doppelten
Puls. Die verknüpften Maschinenproben erfolgen bei den jeweiligen
Bewegungsprüfern. Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxlead_test
```
