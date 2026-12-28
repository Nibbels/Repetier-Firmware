# RF2000 Solo · Alle acht Wechsel vor N176 bis zum Druckende

**In zwei der 16 vollständigen Fahrten hält X an, obwohl noch Bewegungen anstehen.** An beiden Grenzen des [Fensters bei 285 ms](solo_block_phase.md) ändert ein Takt das Ergebnis. Der Halt bei X 4.937 kostet zwei E-Rückpulse und zwei zusätzliche Vorwärtspulse. Die X-Fahrt insgesamt endet in beiden Fällen mit Halt früher als beim benachbarten Start ohne Halt. Die Gesamtdauer allein unterschätzt deshalb die Störung.

Die Tabelle zeigt jeweils den früheren und den um einen CPU-Takt späteren Sendestart. Der Versatz kommt zur Grundpause und zum regulären Abstand von 40.000 Takten hinzu. Die X-Dauer zählt von der ersten bis zur letzten steigenden Flanke ab N15. Die E-Spalte misst die längste nach dem ersten Puls erfüllte Anforderung. Die Höchstwerte eines Paares können an unterschiedlichen Orten liegen. Alle Zeiten außer der Grundpause sind CPU-Takte.

| Fall | Grundpause | Erster Versatz | X-Abstand nach 4.937 | X-Dauer | Längste spätere E-Anforderung |
|---|---:|---:|---:|---:|---:|
| rate | 260 ms | 69.600 | 14.819 / 16.969 | 30.645.356 / 30.645.401 | 118.204 / 118.343 |
| rateA | 260 ms | 69.613 | 16.969 / 14.818 | 30.645.401 / 30.649.453 | 118.343 / 118.205 |
| rateB | 260 ms | 69.655 | 14.818 / 16.958 | 30.651.597 / 30.650.185 | 118.203 / 119.307 |
| balance | 270 ms | 43.368 | 16.977 / 19.918 | 30.456.896 / 30.475.886 | 64.606 / 136.216 |
| balanceA | 270 ms | 43.452 | 20.251 / 16.988 | 30.475.352 / 30.459.502 | 136.281 / 64.606 |
| balanceB | 270 ms | 43.637 | 16.978 / 19.918 | 30.460.981 / 30.476.090 | 64.606 / 136.221 |
| joinA | 285 ms | 40.621 | 49.269 / 24.473 | 30.590.485 / 30.626.574 | 64.606 / 195.920 |
| join | 285 ms | 40.861 | 24.473 / 49.602 | 30.631.553 / 30.598.030 | 196.003 / 72.365 |

Bei join0 vergehen ab der Grundbuchung in N177 zunächst 192.692 Takte bis zur zweiten in N178, dann 510 bis zum Richtungswechsel und weitere 2.801 bis zum Puls. Bei join1 liegt das Maximum erst bei N269/270. Die offene Summe erreicht in join1 kurz −3, obwohl sie bei joinA0 mit demselben Halt nicht unter −2 fällt. In drei Fahrten bei 270 ms erreicht sie +3.

## Abgleich mit den kurzen Aufzeichnungen

Der [Prüfer](solo_block_finish.py) wiederholt die drei [Fenster](solo_block_phase.md) und vergleicht die ausgewählten Ausschnitte mit den vollständigen Fahrten. Er prüft die letzten 100 Belegungsänderungen, beide geschützten Zugriffe, die Veröffentlichung, fünf Pakete samt Empfangsdiensten sowie die X- und E-Ereignisse im gemeinsamen Bereich. Die 400-ms-Kontrolle aller drei Serien muss mit der früheren Fahrt übereinstimmen.

Für die vollständigen Aufträge prüft er die Nachschubschätzung ab N15, die [begrenzte Vorschau](solo_block_visibility.md) und 102.290 Vorhaltaufrufe. Alle 16 Aufträge erreichen nach 5.737 Eingangsbytes, 6.392 X-Schritten und netto 734 E-Schritten das Ende über M400, M114 und die Abschaltung des Extruderziels. Die letzte steigende E-Flanke liegt mindestens 17.385 Takte vor der Ausführung von M114. Je Fahrt werden sieben Änderungen an der Übertragung und Ausgabe, zwölf an Planung und Profil sowie sechs an der E-Wartezeit verworfen.

In jeder Fahrt vergehen höchstens 948 Takte bis zum Lesen, 950 vom Timer0-Überlauf bis zur Bestätigung und 668 vom B-Vergleich bis zur PWM-Aktualisierung. In den untersuchten Fenstern von 16.384 und 160.000 Takten verbleiben mindestens 490 und 6.285 Takte außerhalb der Interrupts. Der längste zusammenhängende Abschnitt in Interrupts dauert 5.770 Takte. Diese Ergebnisse gelten für die konkreten Eingaben auf #2995. Sie begrenzen weder die Störung bei anderen Pausen noch die mechanische Wirkung.

## Wiederholung

Alle drei Serien aus der [Erzeugung der Paare](solo_block_phase.md#wiederholung) mit der dort beschriebenen Umgebung bereitstellen. Die ersten sechs Fahrten sind in den 16 enthalten.

```sh
python3 -B "$R/solo_block_finish.py" "$OBJDUMP" "$g/reference" "$g/reference-gap" "$p" "$out/booking.json"
```
