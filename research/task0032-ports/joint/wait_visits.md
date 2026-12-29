# X44 · Timer1 an den offenen Adresspaaren im tatsächlichen Modellablauf

**Acht der allgemeinen Adresspaare treten an interruptfähigen
Stellen der vier Binärfahrten auf. Bei jeder dieser Beobachtungen
ist der Sendeinterrupt abgeschaltet.** Damit verträgt sich die
[bisherige Beobachtung](../solo_tx_phase.md), dass keine der
tatsächlich gestarteten verschachtelten TX-Bedienungen dort beginnt.

[Der Prüfer](wait_visits.py) vergleicht die 273 bzw. 214 regulären
Paare der [Ausgangstabelle](progress.md) bei TX bis 84 und ohne
zusätzliche A-Frist. Beide Tabellen liefern hier dieselben acht
Treffer. Sie umfassen unterschiedliche Timer1-Stellen, 14 im
breiten Modell und zwölf bei fortgesetzter Fahrt. Ein Treffer
ist der gleichzeitige Aufenthalt an einer Timer1-Befehlsgrenze und
die zugehörige Rückkehradresse im Vordergrund. Er setzt keinen
gestarteten Sendedienst voraus.

| Pause | Interruptfähige Besuche | Davon TX aktiviert | TX gewählt | Mit UDR-Schreiben | Offenes Paar besucht | Verschiedene Timer1-Aufrufe dabei |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 42.542 | 1.379 | 93 | 76 | 3 | 3 |
| 200 ms | 42.545 | 1.370 | 93 | 79 | 6 | 4 |
| 275 ms | 42.553 | 1.276 | 85 | 71 | 7 | 5 |
| 500 ms | 45.767 | 1.291 | 89 | 75 | 10 | 6 |

Die Zählung umfasst die 14 Stellen ab Sendestart N15 bis Ende LF273.
Eine erneute Auswahl nach einem eingeschobenen Dienst kann dieselbe
Adresse wieder erreichen. Für einen interruptfähigen Besuch sind
das globale Interruptbit und die Freigabe nach SEI bzw. RETI nötig.
Zwei zusätzliche Beobachtungen im 500-ms-Lauf haben das globale Bit
gelöscht und zählen nicht mit.

## Ort und Zustand

Von den 26 gezählten Besuchen bleiben nach Zusammenlegung identischer
Takte, Adressen, Timer1-Aufrufnummern, Zeiger und Belegungen zwölf
verschiedene Beobachtungen. Die vier Läufe teilen lange Abschnitte.
Eine spätere Hostpause kann den Abstand zum nächsten Paket verändern,
ohne den lokalen Zustand zu verändern.

| Vordergrund in `Commands::serviceStrainGauge()` | Timer1 vor der möglichen Auswahl |
|---|---|
| `0x91de` | `0xe802` |
| `0x91e0` | `0xe7a8`, `0xec24`, `0xec26` |
| `0x93a8` | `0xe802` |
| `0x93aa` | `0xe7a8`, `0xe8f6`, `0xe802` |

An allen 26 Stellen ist UCSR0B gleich `0x98`, UCSR0A gleich
`0x20` und der Sendering leer. Der Abstand zum nächstgelegenen
Paket beträgt mindestens 9.612 Takte. Nur drei Stellen haben
einen leeren Bewegungsring. Bei 500 ms Pause gehören sie zum selben
Timer1-Aufruf bei unterbrochenem Vordergrund `0x91e0`.
Die übrigen 23 haben einen aktiven Bewegungszeiger. Daraus allein
folgt noch kein bestimmter [X-Pfad](wait_activepath.md).

Der Monitor merkt sich die Rückkehradresse beim tatsächlichen
Timer1-Eintritt und behält sie über eingeschobene Dienste hinweg.
Die Auswahl wird gegen die vollständigen IRQ-Intervalle und
unabhängig gegen die vorhandene Liste verschachtelter TX-Dienste
geprüft. Die unveränderten `.json`- und `.obs`-Dateien müssen
[die bisherigen Prüfsummen](wait_actual.md) erfüllen.
Die zusätzliche Datei `.visits` enthält zwei Arrays. Das erste
zeichnet tatsächlich ausgeführte Vergleiche und die Aktualisierung
der Busy-Uhr auf. Das zweite enthält die Timer1-Grenzen mit
Zustand vor der Auswahl und dem gewählten Vektor oder null.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions. Angaben zu
`FW`, Archiven und Werkzeugen stehen beim [Beobachter](wait_observe.md).
`PROGRESS` ist die vollständige geprüfte Fortschrittsdatei. Ein neues
Ausgabeverzeichnis außerhalb des Repositorys verwenden.

```sh
set -eu
mkdir "$out"
python3 -B solo_endpoint_audit.py prepare "$ARDUINO" "$out/app"
python3 -B joint/wait_observe.py binary "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out"
for ms in 0 200 275 500
do
    python3 -B joint/wait_visits.py "$ms" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out"
done
python3 -B joint/wait_visits.py check "$out" "$PROGRESS"
python3 -B -m unittest joint.wait_visits_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`fc5c021efe269aec4aceb822649dfa354e43f0e7cfd81444031baca2905a6b18`.
Die acht Paare bleiben für andere Verläufe in den allgemeinen Tabellen.
Es handelt sich um RF2000-X44 #2995 ohne Hardwarefreigabe.
