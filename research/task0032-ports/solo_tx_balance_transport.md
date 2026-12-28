# Solo X44 · Erster Extruderdienst nach der Prüfung der Direktfahrt

**Bei fortgesetzter Fahrt bleiben 299 Adresspaare offen. Wenn der erste COMPA keinen E-Puls ausgeben kann, sind es 213.** Bei E-Saldo und Restwartezeit null sowie regulärem erstem Dienst bleiben 149. Ein Paar zählt, wenn für die Rückkehrstelle in Timer1 und die unterbrochene Vordergrundstelle mindestens eine der 10.196 gemeinsamen Phasen bis zur ersten Empfangslücke offen ist. Die Zahlen geben keine Ausfallhäufigkeit an.

| Hinreichende Bedingung für den ersten COMPA | Takte bis einschließlich RETI | Breit | Breit, TX frei | Fahrt | Fahrt, TX frei |
|---|---:|---:|---:|---:|---:|
| Puls möglich | 233 | 384 | 351 | 299 | 272 |
| Kein Puls, Richtungswahl möglich | 188 | 295 | 273 | 213 | 193 |
| E-Saldo null oder Restwartezeit positiv | 164 | 257 | 235 | 171 | 157 |
| Regulär, Restwartezeit 1 bis 254 | 158 | 243 | 228 | 161 | 149 |
| Regulär, Restwartezeit und E-Saldo null | 147 | 229 | 221 | 149 | 141 |

TX kostet höchstens 84 eigene Takte, bei freiem Marker 74. Bei TX bis 84 sinkt die Zahl offener Kombinationen aus Paar und Phase zwischen der ersten und letzten Zeile im breiten Fall von 2.944.114 auf 1.633.066, während der Fahrt von 2.363.580 auf 1.084.218. Bei der Kraftmessung verbleiben in beiden Klassen 22 statt 54 Paare.

## Gemeinsame Rechnung

Der [Prüfer](solo_tx_balance_transport.py) wiederholt die [bisherige E-Rechnung](solo_tx_balance_rx.md) ab 418 bzw. 313 Paaren mit allen bisherigen Kontrollen. Er übergibt die ursprünglichen zwölf Fälle einmal an die [E-Sperre](solo_tx_fg_inhibit.md), die [Zeitprüfung des nächsten Timer1](solo_tx_reentry_clock.md) und die [Prüfung der Direktfahrt](solo_tx_fg_transport.md). Nur für die vier Klassen mit sofort möglichem COMPA berechnet er die fünf Zeilen.

Für jedes Paar bleiben zunächst die Phasen offen, die beide Rechnungen offenlassen. Bei TX bis 84 ist der E-Zustand bei der Auswahl von TX für 374 der 384 Paare und bei Fahrt für 295 der 299 Paare verwendbar. Bei freiem Marker gilt das für 341 von 351 und 268 von 272. Für die übrigen zehn bzw. vier Paare kann der Vordergrund den Vorhalt abbauen. Ihre offenen Phasen bleiben in jeder Zeile vollständig erhalten.

Für die Paare mit stabilem E-Zustand prüft das Programm die kürzere Rückkehr in einen regulären Timer1 und den bedingten ersten COMPA nochmals gemeinsam. Bei Fahrt, TX bis 84 und COMPA bis 188 entfallen dadurch zusätzlich die Paare von 0xec26 mit 0xe40c und 0xef22. Die reine Schnittmenge enthielt noch 215 Paare. Bei 233 Takten muss jede offene Phase der Direktfahrtprüfung erhalten bleiben. Jede kürzere Grenze muss je Paar eine Teilmenge liefern.

## Geltungsbereich

Die Zeilen sind Alternativen unter den [bisherigen Eintrittsbedingungen](solo_tx_combined.md) für Arduino #2995 ohne erneute Aktivierung im Vordergrund. Die beiden regulären Fälle setzen beim ersten Dienst I = 36, keine Sperre, keinen Maschinenfehler und keine abgelaufene Heizfreigabe voraus. Für einen autonomen Folgedienst gilt weiterhin ein [Mindestabstand von 2.470 Takten](solo_tx_balance.md#abstand-zum-folgedienst). Bei einem alten Rest von 1 bis 35 folgt dieser Abstand nicht aus der kurzen Dienstzeit. Die allgemeine Zeitgarantie und die tatsächliche Verteilung der E-Zustände bleiben offen. `releaseProof=False`.

```sh
python3 -B solo_tx_balance_transport.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
