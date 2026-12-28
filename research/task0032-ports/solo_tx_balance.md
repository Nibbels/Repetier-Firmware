# Solo X44 · Welche E-Daten zwischen TX und dem ersten COMPA erhalten bleiben

**Für alle 14 Timer1-Stellen der [gemeinsamen Rechnung](solo_tx_combined.md) bleiben E-Saldo, Restwartezeit und Richtung in Timer1 bis zur siebten Auswahl erhalten.** Für eine Übertragung auf die Empfangsrechnung ist zusätzlich der Vordergrund zu prüfen. Der [Timerprüfer](solo_tx_balance.py) verwendet das Programm aus Arduino #2995 und kontrolliert auch die beiden Anwendungsprüfsummen von #2997.

## Mögliche Änderungen

Die Felder liegen bei 0x0a35 und 0x0a36 sowie 0x0a3e bis 0x0a42. Der Prüfer liest die [indirekten Schreibziele](solo_irq_objects.md) erneut ein und ermittelt alle direkten STS aus den acht Vektorgraphen. Nur Timer1 mit 18 und COMPA mit 23 Befehlsadressen können die Felder verändern. Den ersten COMPA selbst untersucht die Pfadprüfung unten.

Vom laufenden Timer1 bleiben unter den bisherigen Eintrittsbedingungen 30.531 Zustände. Die 14 Adressen entsprechen 26 zulässigen Fortsetzungen. Ab dem wieder aufgenommenen Befehl sind mindestens 30 sichere Auswahlpunkte nötig, bevor ein erreichbarer Schreiber zum Zuge kommt. Bei einem frischen regulären Timer1 sind es mindestens 34. Das Minimum 30 stammt von 0x2d216. Der Prüfer zählt die offenen Nachfolger rückwärts ab den Schreibern. Ein unabhängiger Vorwärtslauf erfasst bis einschließlich der siebten Auswahl 4.093 Zustände ohne einen dieser Schreibbefehle. Der wiederaufgenommene Befehl und gesperrte Abschnitte kosten hier keine Auswahl.

## Extruderdienst ohne Puls

Der [Pfadprüfer](solo_tx_balance_cut.py) zählt die eigenen Takte des ersten COMPA einschließlich Eintritt und RETI. Der längste der 72 formalen Wege ohne Puls dauert 202 Takte. Beim Ablauf der Heizfreigabe schreibt jedoch 0xd900 eine Eins nach 0x0809. Entweder führt bereits 0xd92e zur Abschaltung oder der erneute Test bei 0xd934 kann den Sprung bei 0xd936 nicht überspringen. Im unterbrechungsfreien COMPA bleibt r1 null. Nach Ausschluss der unverträglichen Kombinationen bleiben 46 Wege.

| Bedingung im ersten COMPA | Höchstens Takte |
|---|---:|
| Heizfreigabe abgelaufen, Abschaltung über 0xd92e | 160 |
| Heizfreigabe abgelaufen, Abschaltung über 0xd936 | 164 |
| Frühe Abschaltung ohne diesen Ablauf | 154 |
| Kein Puls einschließlich möglicher Richtungswahl | 188 |
| E-Saldo null oder Restwartezeit positiv | 164 |
| Regulär, Restwartezeit 1 bis 254 | 158 |
| Regulär, Restwartezeit null und E-Saldo null | 147 |

Die beiden letzten Zeilen verwenden die [regulären Pfade](solo_tx_final_e.md) mit gültigem Intervall I = 36, ohne abgelaufene Heizfreigabe, Ausgabesperre oder Maschinenfehler beim ersten Dienst. Der Erhalt der sieben E-Bytes garantiert diese weiteren Bedingungen nicht. Bei positivem Saldo erwartet die Ausgabe die Richtung 1, bei negativem 0xff. Eine abweichende Richtung verhindert den Puls in diesem Dienst.

## Abstand zum Folgedienst

Der [Zusatzprüfer](solo_tx_balance_controls.py) bindet auch die Programmierung bei 0xd990 an die [Timerprüfung](solo_tx_phase.md). Bei positivem Rest wird der kleinere Wert aus Rest und 254 als n angesetzt. TCNT0 wird frühestens nach 101 eigenen Takten gelesen. OCR0A erhält den Zähler plus n plus eins, auch beim Überlauf. Bei normalem Timer0, 64 Takten je Tick, Flagbildung im Tick nach Gleichheit und unveränderter Programmierung liegen zwischen erster und nächster autonomer Auswahl mindestens 101 + (n + 1) × 64 + 1 Takte. Das Löschen des alten Flags ist vor dem ersten möglichen neuen Treffer abgeschlossen.

Für n = 36 sind das 2.470 Takte. Bei n = 35 ergeben sich nur 2.406 und bei n = 1 nur 230. Ein alter kurzer Rest erfüllt die bisherige Abstandsbedingung nicht allein aus I = 36. Die Zeile mit 158 Takten gibt die Laufzeit des Dienstes an. Für die gemeinsame Rechnung ist der volle Abstand weiterhin gesondert einzuhalten.

Drei Gegenproben verändern die Fehlerbehandlung. Eine weitere setzt einen zusätzlichen Schreiber direkt hinter 0xec26 ein. Alle vier müssen scheitern. Die bisherigen Bedingungen für Objekte, Interrupts und die regulären Timer1-Eintritte bleiben bestehen. `releaseProof=False`.

```sh
python3 -B solo_tx_balance_controls.py /pfad/zu/1b16d032 /pfad/zu/2995.zip
```
