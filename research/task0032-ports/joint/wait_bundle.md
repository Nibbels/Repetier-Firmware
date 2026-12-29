# X44 · Sechzehn Prüfungen bis zur ersten Aktivierung von N17

**Das geprüfte N17 kann nach seiner Planung eine neue Statusmeldung
ausgeben.** Im gemeinsamen Lauf mit dem ersten Timer1 trifft der
Sender keine der 14 bisherigen Timer1-Adressen. Bei längeren
Heizwegen und zusätzlichem E-Dienst bleiben in der Zeitrechnung
Fälle offen.

Der [gemeinsame Aufruf](wait_bundle.py) prüft den vollständigen
[ersten Satz von elf Berichten](wait_batch.md) und verbindet ihn
mit fünf weiteren Ergebnissen. Alle Prüfungen verwenden dieselben
vier X44-Programme. Jeder Abschnitt behält seine eigenen Bedingungen.

| Abschnitt | Abgleich |
|---|---|
| [Host und letzte X-Flanke](wait_creditflow.md) | Die Rechnung wiederholt die Prüfung der X-Schritte. Die zusätzliche Planerzeit entspricht den 17.378 Takten des direkten G1. Bei stehendem Ende und höchstens 28 Softwarebytes durch LF17 endet N22 vor dem letzten X von N17. |
| [Vordergrund nach der Planung](wait_dispatch.md) | Der Prüfer schneidet die Kandidaten aus dem vollständigen Fortschrittsbericht mit den tatsächlich ausgeführten Befehlen. Er unterscheidet den Sender vor und nach der neuen Ausgabe. |
| [Erste Aktivierung](wait_fresh.md) | Für alle 24 Gruppen stimmen die Zahl der noch betrachteten Paare und ihre Phasensummen mit dem vorherigen Abschnitt überein. Die Aufteilung trennt frühe und späte Auswahlstellen sowie im geprüften Timer1 nicht besuchte Stellen. |
| [G1 und Timer1 im selben Speicher](wait_joined.md) | Die Eigenzeiten 2.889 und 3.289 sind in der Aktivierungsrechnung enthalten. In 72 vorbereiteten Läufen je Programm ergeben sich 135 verschachtelte TX ohne Treffer an den bisherigen 14 Timer1-Adressen. |
| [Längere Heizwege](wait_slowgrant.md) | Mit 512 zusätzlichen Vordergrundtakten bleiben 333 Takte zur ersten nominellen Periode von 47.338. Das ist eine eigene Grenze für Timer1. Für den Empfang gelten zusätzlich die folgenden Rechnungen. |

## Wo die Zeitrechnung für RX offen bleibt

Die Zahlen beziehen sich auf die regulären Gruppen mit Untergrenze
eins. Jede Spalte setzt ein eigenes Budget für COMPA voraus. Die
Einträge zählen Paare, für die die jeweilige Abschätzung nicht
ausreicht. Dieselben Paare können in mehreren Spalten vorkommen.

| Modell und TX-Takte | 145 | 156 | 162 | 231 |
|---|---:|---:|---:|---:|
| broad 74 | 0 | 4 | 4 | 4 |
| broad 84 | 4 | 4 | 4 | 4 |
| recent 74 | 0 | 0 | 0 | 4 |
| recent 84 | 0 | 0 | 3 | 4 |

Diese Grenzen belegen keinen Verlust in einem Druck. Die Ausführung
mit gemeinsamem Speicher gibt den Zeitpunkt des ersten Vergleichs vor und lässt
die konkurrierenden Timerdienste und RX weg. Die allgemeine Paarzahl
bleibt unverändert.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions, NumPy, NetworkX
3.4.2, den [gebundenen Eingaben](../solo_auto.md#wiederholen) und dem
vollständigen [Fortschrittsbericht](accept.py). W liegt außerhalb
des Repositorys.

```sh
set -eu
set -- "$W/source" "$W/observer" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B joint/wait_bundle.py "$@" --cache "$W/bundle"
python3 -B -m unittest joint.wait_bundle_test joint.wait_batch_test
```

Der Aufruf akzeptiert auch den bisherigen Cache von `wait_batch`.
Fehlende Einzelberichte entstehen in Abhängigkeitsreihenfolge.
Ohne Cache werden alle sechzehn Prüfungen in einem temporären
Verzeichnis ausgeführt. Mit `--fresh` werden auch bereits geprüfte
Berichte neu berechnet. Der Fortschrittsbericht ist in beiden Fällen
eine Eingabe und wird vor und nach dem Durchlauf mit `accept.checked`
geprüft. Ein abweichender Cacheeintrag stoppt den Lauf. Vorhandene
Berichte bleiben unverändert.

SHA-256 der gemeinsamen sortierten JSON-Zeile mit LF
`93c545099f466473e631091b43013c3b877066921225177acca07470b4208efb`.

`conditional=True`, `unconditionalPairReduction=0`, `combinedJob=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
