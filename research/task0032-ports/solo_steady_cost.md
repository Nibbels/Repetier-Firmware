# Solo · Wo bleiben die 531.732 Timer1-Takte?

Im mittleren Abschnitt der [80-mm-Fahrt](solo_rate.md) von `triple` (RF2000-X44, F5880 mit E) kostet schon der häufigste Timer1-Aufruf **1.114 eigene Takte**. Für einen X-Schritt sind 1.072 Takte vorgesehen. Auch ohne den Zusatzaufwand der einzelnen E-Buchungen und Z-Schritte fehlen damit 42 Takte pro Schritt.

| Anteil über Soll | Rechnung | Takte |
|---|---:|---:|
| Grundpfad | 10.190 × (1.114 − 1.072) | 427.980 |
| E-Buchung und Folgeschritt | 749 × (130 + 2) | 98.868 |
| Z-Korrekturen | 7 × 283 + 7 × 288 + 2 × 295 + 297 | 4.884 |
| Summe | 11.455.412 − 10.923.680 | **531.732** |

Bei unveränderten Zuschlägen müsste jeder Aufruf mindestens 53 Takte günstiger werden, um Timer1 allein im Mittel unter das Soll zu bringen. Weitere Interrupts und die Arbeit der Hauptschleife benötigen zusätzliche Zeit. Eine Einsparung von Timer1-Takten lässt sich daraus nicht direkt in Fahrzeit umrechnen.

## Grundpfad im lokalen Binärbild

| Abschnitt | Takte | Summe |
|---|---:|---:|
| Eintritt, Vektorsprung, Register sichern | 67 | 67 |
| Zeitbasis und Reserve-TOP | 93 | 160 |
| Auswahl bis zum Eintritt in `performQueueMove` | 105 | 265 |
| Queue, Funktionsrahmen, erneute Prüfung | 48 + 25 + 21 | 359 |
| E-Freigabe, Fehlerakkumulator und Schutzprüfungen | 35 + 49 + 53 | 496 |
| X bis zur steigenden Flanke | 57 | 553 |
| Position und Achsenauswahl | 66 | 619 |
| `stepSlowedZCompensation` bei ausgeglichenem Z | 84 | 703 |
| X bis zur fallenden Flanke | 24 | 727 |
| Restweg und Vorbereitung von Advance | 38 | 765 |
| `updateAdvanceSteps` | 94 | 859 |
| Wiederverwendung des Intervalls | 104 | 963 |
| Rückkehr und nächster TOP | 46 + 27 | 1.036 |
| Abschluss einschließlich RETI | 78 | 1.114 |

Die 646 Anweisungen ab `__vector_17` kosten 1.106 Takte. Eintritt und Vektorsprung kosten weitere acht. In den 105 Takten der Auswahl stecken zwei Aufrufe von `stopBraking`, in den 104 Takten der Wiederverwendung ein dritter. Jeder kostet einschließlich CALL und RET 22 Takte. Im Z-Aufruf entfallen 36 Takte auf neun PUSH und neun POP. Diese Kosten sind bereits in der Tabelle enthalten. Die Messung belegt keine Entbehrlichkeit der Prüfungen an den jeweiligen Interruptgrenzen.

## Reproduktion und Grenzen

Mit den [lokal erzeugten Bildern und Langfahrten](solo_rate.md) ausführen.

```sh
python3 -B "$R/solo_steady_cost.py" "$OBJDUMP" "$g/triple" "$g/triple-long/wet.json"
```

Der [Prüfer](solo_steady_cost.py) bindet HEX, ELF-Text und Rohspur an ihre SHA-256-Werte. Er folgt im disassemblierten Timer1-Graphen festgelegten bedingten Sprüngen und berücksichtigt die Rücksprungadressen. Die Spur liefert unabhängig davon die X- und Z-Flanken, die E-Buchung, die beiden TOP-Schreibzeitpunkte und das Ende des Aufrufs. Verschachtelte Interruptzeiten werden abgezogen. Die Richtung der Z-Korrektur und ein Wechsel gegenüber der letzten Z-Flanke bestimmen den Z-Pfad.

Nach je 1.000 Schritten Randabzug bleiben 10.191 Aufrufe. Davon folgen 8.678 dem Grundpfad. Die beiden äußeren Aufrufe werden an der steigenden X-Flanke abgeschnitten, sodass sich wie in der Langfahrt 10.190 Abstände ergeben. Alle neun beobachteten Kombinationen stimmen an den Messpunkten mit der Taktrechnung überein. Gleich teure Alternativen zwischen zwei Messpunkten bleiben möglich. Die Rechnung liefert weder eine Laufzeitobergrenze noch eine Freigabe für den Drucker.
