# X44 · Timer1 nach einem ausgeführten inneren Schritt

**Nach einem regulären inneren Queue-Schritt mit einer der sieben
unten geprüften Achsenstellen beträgt der geschriebene TOP mindestens
932.** Damit scheidet bei der [dritten Öffnung](step_third_clock.md)
an `0xe438`, `0xf08c` und `0x2b4f8` auch nach einem COMPB (B) direkt
vor IN ein zweiter Vergleich bis `0xe796` aus. Die Rechnung braucht
keine vorgegebene Fahrgeschwindigkeit. Für den Z-Aufschub bleibt
das [gespeicherte Alter](../solo_tx_retry_age.md) separat zu prüfen.

## Welche Vorgänger erfasst sind

Der [Prüfer](step_prior_top.py) verwendet Arduino #2995 und den
[regulären Bewegungspfad](step_grant_entry.md). Er betrachtet den
Timer1 unmittelbar **vor** dem Timer1 mit TX. Dazwischen ändert kein
anderer Besitzer TOP, TCNT1, Vergleichsflag oder Restzeit. Alle
Voraussetzungen der [Uhr vor der dritten Öffnung](step_third_clock.md)
und der [Restzeitprüfung](step_retry.md) gelten weiter.

Der Vorgänger hat einen Slot ausgeführt. Beim Test bei `0x2d98a`
bleibt der Eintrag in Bewegung, bei `0x2d99e` stehen weitere Schritte
aus. Er fährt weiter, ohne den Bremszweig bei `0x2d9b6` zu nehmen,
und erreicht den positiven Periodenwert bei `0x2d9d2`. Ein Aufschub,
ein Linienende oder ein reiner Warteaufruf fällt damit aus dieser
Klasse. Das Terminalbyte ist null. Auch der nachfolgende Timer1 mit
TX geht zum aktiven Schritt. Seine bei Eintritt gespeicherte Restzeit
ist null.

Ein anstehender Vergleich im Vorgänger würde nach dessen Auswahl
bis zum letzten Flagtest erhalten bleiben. Die [geprüfte Addition
von eins](zpath_retry.md) ergäbe dann eine positive Restzeit. Daher
rechnet der Prüfer ab Auswahl des Vorgängers mit der durchlaufenden
Uhr. Die [regulären Vergleichsbedingungen](../solo_tx_spacing.md)
schließen einen unbemerkten Treffer aus. Insbesondere endet die
Rechnung zur letzten Probe vor Erreichen des vorläufigen TOP von
61.000. Eine höhere anfängliche Zählerphase und die Zeiten
verschachtelter Dienste erhöhen die Untergrenze.

## Wie sich der Mindestwert ergibt

Die Auswahl enthält im [wachen Taktmodell](timer.md) fünf Takte
Hardwareeintritt und drei für JMP. Ab dem ersten PUSH bei `0xe5ba`
addiert der Prüfer das Minimum der eigenen Takte bis zu jeder
Achsenstelle und das Minimum von **demselben Aufrufzustand** bis zur
letzten TCNT1-Probe. Dabei bleiben auch die schnelleren Eintrittswege
mit gesetztem Skip-Byte erhalten. Erst am Schluss nimmt er pro
Befehlsadresse das Minimum über die Aufrufzustände.

Bei der kurzen Programmierung verlangt `0xe8fa` mindestens Probe plus
160, bei der längeren verlangt `0xe83c` mindestens Probe plus 128.
Der tatsächlich größere Wert aus Anforderung und dieser Grenze wird
als TOP geschrieben. Bei der langen Variante bleibt damit auch eine
kürzere Korrekturfrist zulässig. Die Tabelle enthält in beiden Spalten
schon vier Takte Abzug für die Zählerbeobachtung.

| Stelle im Vorgänger | TOP über `0xe8fa` mindestens | TOP über `0xe83c` mindestens |
|---|---:|---:|
| X-Flanke `0x2d65e` | 936 | 1.004 |
| Y-Flanke `0x2d79e` | 932 | 1.000 |
| Z-Flanke `0x2db20` | 994 | 1.062 |
| X-Probe `0x2d694` | 939 | 1.007 |
| Y-Probe `0x2d7d0` | 935 | 1.003 |
| Z-Probe `0x2d938` | 939 | 1.007 |
| E-Grundbuchung `0x2d450` | 932 | 1.000 |
| Nur Dekrement `0x2d94a` | 798 | 866 |
| E-Interpolation `0x2d2cc` mit regulärer Advance-Aktualisierung | 963 | 1.031 |

Beim Berechnen der nächsten Periode kann `0x2ccb4` ohne weiteren
Rechenaufwand null zurückgeben. Die [Rückwegprüfung](late.py)
verfolgt die fünf zugehörigen Zustände mit Rückkehr nach `0x2d9c0`.
Die vier Ergebnisbytes bleiben null bis zum Test bei `0x2d9d0`. Der
Aufruf würde den Fehlerzweig bei `0x2d9d4` nehmen. Erst diese Trennung
hebt die kleinste Grenze der ersten sieben Zeilen von 882 auf 932.

Für die letzte Zeile kommt der aktive, ungesperrte Advance-Pfad der
[E-Rechnung](step_capacity_flow.md) hinzu. Die Ausführung erreicht
`0x312e2` bei freiem Sperrbyte, Terminalbyte null und ohne Heizfehler.
Eine tatsächliche E-Buchung an dieser Stelle wird nicht verlangt.

## Schnitt mit der dritten Öffnung

Ohne B vor IN genügen schon die 798 der Dekrementzeile, weil die
Zählergrenze 312 beträgt. Mit B vor IN genügt ein voriger TOP über
929. Für die lange Heizfreigabe bei `0xe438` gilt zusätzlich die
[geteilte Timer3-Synchronisierung](../solo_tx_heat_shared.md).
Verbraucht B den Überlauf, bleibt die spätere Freigabe bei höchstens
392. Muss sie länger dauern, so kostet B in der [PWM-Zeile
null](pwmprice.md) höchstens 582. Dann reichen auch mit B die 798,
weil `582 + 1 + 196 + 4 = 783`. Diese kleinere Grenze setzt den
gemeinsamen Überlaufhorizont bis zum Ende der Heizfreigabe voraus.

Die [Gegenproben](step_prior_top_test.py) prüfen getrennte
Aufrufzustände, die Programmierung der beiden Mindestwerte und die
strikte Grenze bei 929 und 930. Ab `research/task0032-ports` mit
aktiven Assertions und den [geprüften Eingaben](verification.md)
ausführen.

```sh
python3 -B joint/step_prior_top.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_prior_top_test
```

Der Befund setzt diese Vorgeschichte voraus und belegt keine
Bewegungsfolge am Gerät. `releaseProof=False`.
