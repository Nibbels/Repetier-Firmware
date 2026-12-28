# Solo X44 · E-Zustand bei der Auswahl des Sendeinterrupts

**Bei ausgeglichenem E-Saldo, abgelaufener Wartezeit und regulärem erstem COMPA bleiben für die fortgesetzte Fahrt 150 der 313 Paare offen.** Für einen möglichen E-Puls bleibt der bisherige Stand von 313 bestehen. Im breiten Modell sind die entsprechenden Zahlen 250 und 418. Jedes Paar enthält die Fortsetzung im alten Timer1 und eine Adresse des unterbrochenen Vordergrunds. Es zählt als offen, sobald in einer der 10.196 gemeinsamen Phasen der Nachweis bis zur ersten Empfangslücke fehlt.

## Welcher Zustand gilt beim ersten COMPA?

Der [Timerprüfer](solo_tx_balance.md) schließt Änderungen an E-Saldo, Restwartezeit und Richtung durch die übrigen Vektoren und die betrachteten Timer1-Abschnitte aus. Der [Vordergrundprüfer](solo_tx_fg_balance.py) verfolgt aus den 112 Startstellen 4.913 Befehlsadressen einschließlich der vollständig gesperrten Aufrufe. Er prüft die direkten Schreiber der sieben Bytes und erfasst alle 138 indirekten Schreibstellen. Zwei davon löschen den Saldo. Für die übrigen 136 gilt weiterhin die Zuordnung zu den vorgesehenen Objekten.

- Beim Löschen des Saldos bleiben die Interrupts bis zum Abschalten von OCIE0A gesperrt. Die Sperre gilt auch bei der Übergabe durch den letzten Sprung. Ohne erneutes Aktivieren kann kein erster COMPA mit den geänderten Daten mehr folgen.
- Die Änderungen der Restwartezeit führen entweder über die gesperrte Abschaltung oder zur erneuten Freigabe. Letztere ist in der betrachteten Klasse ausgeschlossen.
- Acht Adressen erlauben vor der nächsten Auswahl eine Änderung durch den Abbau des Vorhalts. Das sind 0x13acc, 0x13ace, 0x27452, 0x27458, 0x2745a, 0x2745c, 0x28260 und 0x28262. Für sie verbleibt in jeder Zeile die bisherige offene Phasenmenge.

Damit ist der Zustand bei TX an 104 der 112 Vordergrundstellen bis zu einem tatsächlich gewählten ersten COMPA verwendbar. Das umfasst 407 der 418 Paare und bei fortgesetzter Fahrt 308 der 313. Bei freiem TX-Marker sind es 369 von 379 und 278 von 282. Der Prüfer schließt keinen Weg allein aus der im Druck beobachteten Häufigkeit aus.

## Paare mit mindestens einer offenen Phase

Der [gemeinsame Prüfer](solo_tx_balance_rx.py) übernimmt alle verbliebenen Phasen der [bisherigen zwölf Fälle](solo_tx_combined.md). Für die vier Klassen mit sofort möglichem COMPA berechnet er die Phasen für jeden Zeitansatz erneut. Die Rechnung mit 233 Takten muss sämtliche offenen Phasen exakt reproduzieren. Jede kleinere Obergrenze muss pro Paar eine Teilmenge liefern. Die 210 Reihenfolgen und die unabhängige Zustandsrechnung bleiben aktiv.

| Hinreichender Zustand | COMPA bis | Breit | Breit, TX frei | Fahrt | Fahrt, TX frei |
|---|---:|---:|---:|---:|---:|
| Puls möglich | 233 | 418 | 379 | 313 | 282 |
| Kein Puls, Richtungswahl möglich | 188 | 321 | 296 | 222 | 198 |
| Saldo null oder positive Restwartezeit | 164 | 276 | 253 | 172 | 157 |
| Regulär, Restwartezeit 1 bis 254 | 158 | 262 | 247 | 162 | 149 |
| Regulär, Restwartezeit und Saldo null | 147 | 250 | 240 | 150 | 142 |

Die Zeilen sind Alternativen. Eine positive Wartezeit, ein Saldo null oder eine vom Vorzeichen abweichende gespeicherte Richtung schließen den Puls beim ersten COMPA aus. Die regulären Fälle setzen beim ersten Dienst zusätzlich gültiges Intervall I = 36, keine Sperre, keinen Maschinenfehler und keine abgelaufene Heizfreigabe voraus. Der Vergleich der beiden letzten Zeilen beschreibt verschiedene Ausgangszustände.

Bei TX bis 84 sinkt im regulären Fall mit Saldo und Wartezeit null die Zahl der noch offenen Kombinationen aus Paar und Phase auf 1.750.776 im breiten Fall und 1.094.496 während der Fahrt. Für die Kraftmessung verbleiben dann 22 Paare statt 55. Die Laufzeitgrenze für einen ausgewählten COMPA sagt nichts über die Häufigkeit dieses Zustands aus.

## Reichweite und Wiederholung

Gültig für Arduino #2995 unter den bisherigen Eintrittsbedingungen einschließlich regulärer Timer1-Aufrufe, der geschützten Queue-Tests, der Bedingungen für ADC und PWM, gültiger Speicherobjekte, des vollen autonomen Abstands von 2.470 Takten bei einem Folgedienst und ohne erneute Aktivierung im Vordergrund. Für alte Reste von 1 bis 35 folgt dieser Abstand nicht aus der Zeit des einzelnen Dienstes. Bei 36 bis 254 genügt die unveränderte [autonome Timerprogrammierung](solo_tx_balance.md#abstand-zum-folgedienst). Ein abgeschalteter Vergleich benötigt ohne erneute Aktivierung keinen zweiten Dienst. Nach dem ersten Ende des Rückstands beginnt eine eigene Prüfung. Die tatsächliche Erreichbarkeit aller Kombinationen und die allgemeine Zeitgarantie bleiben offen. `releaseProof=False`.

Aus dem Verzeichnis der Prüfer mit aktiven Assertions und denselben Eingaben wie die [gemeinsame Rechnung](solo_tx_combined.md) ausführen.

```sh
python3 -B solo_tx_balance_controls.py /pfad/zu/1b16d032 /pfad/zu/2995.zip
python3 -B solo_tx_balance_rx.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
