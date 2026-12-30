# X44 · Einzelne negative Z-Korrekturen bei voller Queue

Der [Prüfer](wait_rxfullz.py) wertet die unveränderte
[Interpolation](wait_rxslowz.md) auf Arduino #2995 für jede
ganzzahlige X-Koordinate von 2.666 bis 5.550 aus. Für den
Schrittzähler sind jeweils 1.372 zu addieren. Die Stufen sind
381 Schritte breit. Die letzte ist bis X6922 geprüft.

| Erster Schritt der Stufe | Z-Ziel | Auslöser | Betroffenes Fenster |
|---|---:|---|---|
| X5181 | −4 | B31187 | N185, X5203 |
| X5562 | −5 | B31500 | Zwischen N196 und N197 |
| X5943 | −6 | B31875 | N211, X6004 |
| X6324 | −7 | B32187 | Zwischen N223 und N224 |
| X6705 | −8 | B32500 | Zwischen N236 und N237 |

Erst der jeweilige Paketprüfer verbindet diese Eingaben mit den
vier Spuren. Vor und nach der Korrektur werden zwei äußere
Schleifenköpfe mit gelöschtem Korrekturbit und ausgeglichenen
Z-Werten geprüft. Erreicht ein älteres Empfangsfenster die neue
Stufe, muss schon davor seit dem vorigen Termin ein solcher
Kopf vorliegen. Die 62/63-Folge schließt einen zweiten Termin
zwischen den Köpfen aus. Bei den drei Lücken liegt schon der
auslösende Vergleich nach der letzten Lesefrist.

**Korrektur im Paket.** Am Eintritt ist der Auftrag offen. Auf
dem Plateau kann die eine Berechnung nur die nächste Höhe liefern.
Unmittelbar nach dem vorigen Timer1 müssen Ziel und Ist noch auf
der alten Höhe liegen. Ein aufgeschobener Schritt nach Veröffentlichung
hätte ein neues Ziel hinterlassen. Der folgende Aufruf muss die
beiden in allen vier Fahrten belegten Flanken einschließen. Am
Ausgang müssen Ziel und Ist auf der neuen Stufe liegen und die
Z-Uhr muss zurückgesetzt sein. Nur dann darf der Paketprüfer
den Pfad mit Schritt für diesen einen Aufruf ansetzen.

Es gelten die gebundenen Speicherbilder, positive X-Bewegung,
unveränderte Versätze und dieselben Aktivierungsbedingungen.
Die Abbilder tragen den relativen Zeitpunkt als Dateinamen.
Alternativ prüft der Aufrufer die sechs Eingaben von
[TURNCUT](wait_rxturncut.md). Die lokalen Grenztests laufen mit
`python3 -B -m unittest joint.wait_rxfullz_test`.
