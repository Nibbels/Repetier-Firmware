# X44 · Welche Fehlerübergänge beim Z-Warten bleiben

Sieben der zwölf [breiten Fehlerpaare](faults.md) bei TX bis 84
brauchen **keine zusätzliche T-Frist**, wenn die folgenden Bedingungen
für den jeweiligen Rückweg vorliegen und der erste COMPA ab TX
frühestens nach 1.100 Takten ausgewählt wird. Der
[Prüfer](wait_fault.py) behält alle bisherigen Abschaltgründe und
beide angeforderten Heizleistungen bei. Die fünf Fälle am tatsächlichen
Z-Warten werden getrennt gezählt.

| Rückkehr | Paare | Bis RETI höchstens | Zulässig beim teuersten Abschalten | Bedingung nur für die frühe Rückkehr |
|---|---:|---:|---:|---|
| `0xe7f6` | 2 | 365 | 367 | Im alten Timer1 nach TX keine Probe an `0x31008` |
| `0xe802` | 2 | 359 | 367 | Dieselbe Bedingung |
| `0x28454` | 2 | 281 | 367 | Außerhalb des Aufwärmzweigs |
| `0x2d216` | 1 | 364 | 367 | Z-Alter beim erreichten Test mindestens −2.487 |

Die ersten beiden Zeilen verwenden die
[Rückwege ohne Z-Uhr](later_again.md). Ein Gleichstand von Ziel und
ausgeführter Z-Korrektur ist dafür hinreichend. Für die
[Queue-Rückgabe](wait_level.md) bleiben die Wege mit weiteren Öffnungen
im bisherigen Modell. Am aktiven Schritt gelten die [Bedingungen für den
Slot](../solo_adc_z.md) einschließlich gültigem, nichtleerem Eintrag
mit stabilem Zeiger und unverändertem Z-Bit 6 bis zur Korrekturentscheidung.
Maßgeblich ist die [vorzeichenbehaftete Zeitbasis](../solo_tx_retry_age.md)
beim Lesen an `0x2dc5e`, auch nach früheren Flanken. Dann gilt
`512 − Alter ≤ 2.999`. Ein bereits bei `0x2d278` gesetztes OCF1A
bleibt bis zu beiden letzten Flagtests erhalten. Die
[markierte Rückkehr](booking.md) kostet dann höchstens 364 Takte.
Ein E-Aufschub bleibt erlaubt. Für den geschlossenen Rückweg
zählen weder die Zeit vor TX noch die Nummer des TX-Angebots.
Die Abstände der konkurrierenden Dienste gelten wie im
[Hauptlauf](progress.md) bis zur ersten Empfangslücke.

## Warum die fünf Fälle getrennt bleiben

Die Kosten ab `0xec26` bis RETI dürfen bei TX bis 84 folgende
Grenzen erreichen. Die Tabelle gibt die Grenze der Zeitrechnung
bei unveränderten Vordergrundkosten an.

| Vordergrund | Grenze | Offene Phasen bei einem Takt mehr selbst ohne frühen COMPA oder Timer1 |
|---|---:|---:|
| Einstellungen `0x1168a` | 450 | 10.196 |
| Bewegung `0x246d0` | 573 | 10.196 |
| IN vor Abschalten `0x27810` | 569 | 4 |
| Abschalten `0x27812` | 367 | 10.196 |
| Druckgrenze `0x33072` | 565 | 10.196 |

Nach CLI muss die erste RX-Auswahl spätestens in Takt 1.246 erfolgen.
Beim IN davor darf die zweite Auswahl mit einem vorherigen RX noch
bei 1.531 liegen. Danach kommt ein COMPB hinzu. Die Prüfung berechnet
jeweils die Grenze und ihren Nachfolger mit den beiden unabhängigen
Suchverfahren. Auch mit der [Verkürzung auf 618](wait_deadline.md)
bleibt in allen fünf Fällen mindestens eine Phase offen. Daraus folgt
keine Aussage über die Erreichbarkeit oder einen tatsächlichen Byteverlust.
Bei TX bis 74 liegen die Grenzen zehn Takte höher und der STEP-Fall
ist schon im Hauptbericht abgedeckt.

Für die [Gegenproben](wait_fault_test.py) mit allen gemeinsamen
Phasen `python3 -B -m unittest joint.wait_fault_test` ausführen.
Die Bildprüfung gehört zum gemeinsamen Lauf für Arduino #2995.
`conditional=True`, `releaseProof=False`.
