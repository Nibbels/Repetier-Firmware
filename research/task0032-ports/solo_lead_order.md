# Solo · Wann der E-Grundschritt schon ausgegeben ist

**Der E-Timer kann einen Grundschritt bereits vor der nächsten X-Flanke ausgeben.** Er kann ihn auch danach und noch vor Beginn der Vorhaltberechnung ausgeben. Beide Reihenfolgen und die Verrechnung ohne Motorschritt kommen in jeder der [32 vollständigen AVR-Simulationen](solo_clock_feed.md) vor.

## Auswahl vor der Entscheidung

Der [Prüfer](solo_lead_order.py) untersucht alle 28.672 Grundbuchungen. Entscheidend ist der Zeitpunkt, an dem Timer1 die beiden Bytes des offenen Saldos geschrieben hat. Für den Vergleich muss der Saldo dann +1 betragen. Der abgeschnittene ganzzahlige Anteil des nächsten Vorhaltziels muss genau einen Schritt unter dem bisherigen Vorhalt liegen und der Bruchteil muss positiv sein. Der Test verwendet die tatsächlich folgende Geschwindigkeit und den Faktor des Aufrufs. Die Auswahl hängt somit vom Verlauf ab.

Bleibt der Grundschritt bis zur Verrechnung offen, vermindert die Firmware den Vorhalt um eins und der Saldo fällt auf null. Hat Timer0 den Schritt schon ausgegeben, ist der Saldo vorher null. Die Firmware behält dann den Vorhalt. In diesen Fällen bleibt der gespeicherte Vorhalt bis zum nächsten Aufruf bzw. bis zum Ende dieses Timer1-Dienstes unverändert.

| Reihenfolge bei den ausgewählten Buchungen | Referenz | Halber Zuschlag |
|---|---:|---:|
| E-Flanke vor der X-Flanke | 2.180 | 1.370 |
| X-Flanke vor der E-Flanke, beide vor dem Vorhaltaufruf | 3.503 | 2.037 |
| Vorhalt um eins abgebaut, keine E-Flanke im Intervall | 75 | 31 |
| Summe | 5.758 | 3.438 |

Die Programme erzeugen unterschiedlich viele passende Situationen. Die Zahlen enthalten gemeinsame Fahrtabschnitte mehrfach. Sie sind keine unabhängigen Stichproben und erlauben keine Aussage zur Fehlerhäufigkeit. Die Ausgabe vor X bedeutet für sich genommen keinen Fehler.

## Drei Beispiele aus der Referenz mit 275 ms Pause

Alle Abstände sind CPU-Takte seit der jeweiligen Grundbuchung. Der Programmzähler beim Eintritt in `updateAdvanceSteps` markiert den Aufruf. Er liegt vor dem geschützten Lesen des Saldos.

| Takt der Grundbuchung | E steigt | X steigt | Eintritt Vorhalt | Saldo wieder null | Vorhalt vorher und nachher |
|---:|---:|---:|---:|---:|---:|
| 126.700.623 | +369 | +938 | +1.155 | +373 | 22 → 22 |
| 126.777.310 | +494 | +199 | +647 | +498 | 22 → 22 |
| 148.144.408 | keine | +183 | +400 | +512 | 11 → 10 |

Für die ersten beiden Reihenfolgen prüft der Test die steigende E-Flanke am Ausgang, den Timer0-COMPA-Dienst innerhalb von Timer1 und die vier Takte später abgeschlossene Saldoänderung. Im dritten Fall prüft er beide Speicherstellen des Vorhalts und des Saldos mit zehn Takten Abstand. Die vollständige Bewegungsprüfung einschließlich der Referenzdaten und Vergleichssummen läuft mit. 17 gezielte Änderungen je Fahrt müssen scheitern.

## Folgerung für die Blockprofile

Keiner der 9.196 ausgewählten Fälle kombiniert Vorhalt zehn mit Faktor 152. Für [G1 160 im Blockprofil](solo_block_lead.md) bleibt die Reihenfolge im verknüpften AVR-Programm offen. Bei einer solchen Prüfung den Stand nach der Grundbuchung und die E-Flanke bis zum tatsächlichen Vorhaltzugriff mitführen. Ein Modell, das alle Buchungen eines Timer1-Aufrufs zuerst zusammenfasst, kann die beiden beobachteten Flankenfolgen nicht unterscheiden. Die Auswertung begründet weder eine Änderung des E-Timers noch eine Freigabe.

## Wiederholung

Die [Eingaben der 32 Fahrten](solo_clock_feed.md#wiederholung) einschließlich der sieben Paare von Teilfahrten verwenden. Die Prüfung erwartet die Messungen beider unverändert zugeordneten Programme.

```sh
python3 -B "$R/solo_lead_order.py" "$OBJDUMP" "$g/reference" "$g/half" "$g/reference-clock" "$g/half-clock" "$rx/clock" "$out/booking.json"
```
