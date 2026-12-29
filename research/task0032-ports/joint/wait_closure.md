# X44 · Gemeinsame Prüfung der drei kurzen Z-Einstiege

**Die drei verbliebenen Zeitfälle am Adresspaar `0xec26 × 0xe438`
scheiden für die geprüfte Folge nach einem stehenden X-Ende aus.**
Das gilt für zwei aufeinanderfolgende physische E-Pulse mit der
betrachteten Uhrphase bei I = 36. Der ursprüngliche Verlust im
vorbereiteten UART-Modell bleibt als Positivkontrolle erhalten.

## Ergebnisse und Grenzen

| Frage | Ergebnis | Begründung |
|---|---|---|
| Ist der Zielpuls noch vor der Freigabe des X-Vorhalts möglich? | Frühestens bei −1.785 benötigt, spätestens bei −1.833 möglich | [Buchungs- und Dienstzeiten](wait_limit.md) |
| Kann das X-Ende der unmittelbar letzte Timer1 vor +40 sein? | 74 Takte fehlen selbst bei bereits passender Richtung | [Letzter Vergleich](wait_anchor.md) |
| Ist ein regulärer Vergleich vor +40 nötig? | Falls es Warteaufrufe gibt, liegt der letzte bei −2.961. Der Puls darin entfällt. Alte Timer0-Flags dürfen vorhanden sein. | [Rückkehr bis zum Heizaufruf](wait_anchor.md) |
| Was wird aus den drei Einstiegen? | 15 mit drei Rückschritten und 16 mit zwei oder drei sind ausgeschlossen. Die engste Richtungsreserve beträgt 37 Takte. | [Direkter Übergang](wait_close.md) und [Zwischenaufrufe](wait_junction.md) |
| Kann ein aufgeteilter Warteaufruf die Uhr passend verstellen? | Bei der nötigen Z-Probe fehlen mindestens 387 Takte | [Restzeit und Flanke](wait_debt.md) |
| Verschiebt eine negative Folgestufe die Sendephase? | Bei sonst gleicher Belegung wäre −483 nötig. Die Ausgabe beginnt frühestens bei −480. | [Alle 6.720 Stufen- und Zeitkombinationen](wait_phaselevel.md) |
| Treffen sich TX und die CLI in der geänderten Vorbereitung? | Timer1 unterbricht bei `0xe408`, sechs eigene Takte vor `0xe438` | [Zwei lokale Annahmen zum PWM-Gleichstand](wait_handoff.md) |
| Bleibt Byte vier beim Start von Byte fünf erhalten? | In allen 2.520 geänderten Fällen je Bild ja. In 22 von 80 Originalfällen geht es verloren. | [Beobachtung des Empfangspuffers](wait_suffix.md) |

Die drei Einstiege sind **Vorgeschichten eines einzelnen Paars**.
Die Zahl der allgemein offenen Paare bleibt unverändert. Die Zeitwerte
gelten mit dem [festen Bewegungsanker](wait_settle.md), den
[Dienstpreisen und Steuerpfaden](wait_junction.md), intakten
Zeitbasen und den angegebenen Queue- und Motorzuständen. Die
Kosten aus Arduino #2995 sind eine Bedingung für die Übertragung.
Die Aussage über die E-Folge verlangt eine unveränderte Grundmenge
im letzten X-Abschnitt und keine neue E-Buchung, Entleerung oder
Rücksetzung bis zum zweiten Puls.

Die Zeitrechnung und die separat vorbereiteten Ausführungen
beantworten verschiedene Fragen. Die Varianten mit anderer Z-Stufe
ändern den Eingangszustand im Modell. Es wurde keine Firmware
geändert. Bei der durchlaufenden Gegenprobe wird derselbe
Vorlauf ab −3.090 bis nach der Lesung von Byte vier ausgeführt.
Die Simulation endet vor dem Abschluss von Byte fünf.
Die Reihenfolge am gleichzeitigen PWM-Flag auf dem Gerät bleibt
offen. Der ursprüngliche strenge Prüfer lehnt den Gleichstand weiter ab.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions, NumPy,
NetworkX 3.4.2 und den [gebundenen Eingaben](../solo_auto.md#wiederholen).
Die Reihenfolge ist Arduino #2995, Native #1431, Arduino #3000,
Native #1436, jeweils RF2000-X44. Der Prüfer unterstützt ein bis vier Prozesse
je Lauf. Für die Vollprüfung in einer Shell mit gesetztem W ausführen.

```sh
set -eu
set -- "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B joint/wait_history.py "$W/source" "$W/observer" "$@" --jobs 4 > "$W/history.json"
python3 -B joint/wait_closure.py "$W/source" "$@" --jobs 4 --levels > "$W/levels.json"
python3 -B joint/wait_closure.py "$W/source" "$@" --jobs 4 --finish "$W/history.json" "$W/levels.json"
python3 -B -m unittest discover -s joint -p 'wait*_test.py'
```

Der [gemeinsame Prüfer](wait_closure.py) kann die Teilrechnungen
getrennt wiederholen. Die ersten beiden Aufrufe sind unabhängig.
Der letzte Vierbildlauf akzeptiert nur die bytegenauen Ergebnisse
der beiden vollständigen Aufrufe. Er rechnet den Vergleich der
beiden E-Richtungen und die Beobachtung des fünften Zeichenstarts
erneut. Die abschließende Empfangsprüfung vergleicht auch die
Spur bis zur früheren Stoppstelle mit ihrem gespeicherten
Prüfwert. Geänderte Programme oder Eingaben benötigen eine neue
Prüfung der betroffenen Zeitgrenzen.

Für die kürzere Wiederholung ohne den vollständigen Stufenlauf
genügt der zweite Aufruf ohne `--levels` und mit einer eigenen
Ausgabedatei. Er prüft 13 Ergebnisse einschließlich der früheren
Verlustkontrolle. Mit `--levels` sind es 14. Beide vergleichen
4.206 verschiedene abgerufene Befehlsadressen je gemeinsam geladenem
Programm. Die separate Graphprüfung umfasst 8.679 Adressen.
Diese Anzahlen überlappen. Die [Tests](wait_closure_test.py)
verwerfen unter anderem fehlende Bilder, unvollständige Berichte,
geänderte Prüfwerte und unzulässige Freigabeaussagen.

| Sortierte JSON-Zeile mit LF | SHA-256 |
|---|---|
| Frühere Gesamtprüfung | `2874dbd6dcd4a3bcb2642df0abd917084063506bc5911126d903575945fb67b3` |
| Kurze Wiederholung | `7aa232f41b290303d0c4eedf0b909d547262b345fbe31af55fccda181e8ad2c6` |
| Mit Stufenlauf | `fb4e5f6e7d46df705c7df526de9cc1f36b94cba6b73e5001aacdda1168ce1ff9` |
| Abschlussprüfung | `d7fcce3d37c3df2f1e51a6316a04d6094c861058c07911bdc92ca78faf563d8a` |

`conditional=True`, `modelLossReproduced=True`,
`unconditionalPairReduction=0`, `fifthStartObserved=True`,
`fifthComplete=False`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
