# H2 · Hauptprogramm bei zwei aktiven Heizungen

**Das knappste Fenster von 16.384 Takten lässt dem Hauptprogramm
801 Takte, rund 50 µs bei 16 MHz.** Die vier simulierten Konturen
auf RF2000-X44 #2995 erreichen dieses Minimum erstmals bei Takt
122.082.371, noch vor der ersten Sendepause. Untersucht sind alle
Fenster dieser Breite vom Aufruf N15 bis unmittelbar vor N230 M114
nach M400. Zu den 801 Takten gehören auch Sperrbereiche im Hauptprogramm.

| Eigene Takte im knappsten Fenster | Timer1 | E | PWM und ADC | Überlauf | RX | TX |
|---|---:|---:|---:|---:|---:|---:|
| Alle vier Fahrten | 12.574 | 0 | 1.194 | 80 | 1.230 | 505 |

2.784 Takte der anderen Dienste liegen innerhalb von Timer1 und
zählen nur beim jeweiligen Dienst. Die längste zusammenhängende
Unterbrechung des Hauptprogramms fällt in jeder Fahrt auf einen
einzigen Timer1-Aufruf. Darin können andere Interrupts laufen.
Bei `aligned` fallen 823 Takte für PWM und ADC und 80 für den
Überlauf an. Eine ADC-Gruppe wird 4.528 Takte nach Eintritt
veröffentlicht. Die 5.295 Takte sind damit keine durchgehende Sperre.

| Fahrt | Längste Unterbrechung | Davon Timer1 selbst | Darin verschachtelt | Überlauf quittiert | ADC veröffentlicht | ADC-Gruppen |
|---|---:|---:|---:|---:|---:|---:|
| steady | 5.069 | 4.392 | 677 | 854 | 678 | 1.554 |
| pause | 5.069 | 4.392 | 677 | 893 | 625 | 1.640 |
| aligned | 5.295 | 4.392 | 903 | 884 | 694 | 1.638 |
| fault | 5.022 | 4.345 | 677 | 857 | 628 | 1.554 |

Die letzten drei Spalten erfassen den ganzen Lauf ab Start. Die
Maximalzeiten beginnen beim jeweiligen Timer0-Termin, für den ADC
beim COMPB-Termin der 32. Messung je Gruppe. OCR0B wird jeweils
spätestens nach 620 Takten geschrieben. Der ADC meldet keine
verlorene Wandlung. Diese Messungen gelten für die vier gebundenen
Spuren. Eine Zeitgarantie für andere Lasten folgt daraus nicht.

## Wiederholen

Der [Prüfer](solo_focus_cpu.py) verwendet dieselben vier Dateien wie
die [Konturprüfung](solo_focus_check.py) und die [Zeitzerlegung](../solo_joint_cpu.md).
Für jede Fahrt prüft er zusätzlich alle Fenster, die einen Takt
länger sind als die längste gefundene Unterbrechung. In jedem
verbleibt mindestens ein Takt fürs Hauptprogramm. Die unabhängige
Gegenrechnung mit NumPy erfasst über beide Breiten 790.317.723
Fenster und bestätigt Minima, erste Fundstellen und Eigenzeiten.

Ab `research/task0032-ports` mit aktiven Assertions ausführen.

```sh
python3 -B -m joint.solo_focus_cpu "$out"
python3 -B -m joint.solo_focus_cpu "$out" --dense
```

Beide Ausgaben ergeben SHA-256
`64189b4bfb037d27c714105f356b820d6cc3dddf38bd43b7c431b034a8e7c155`.
