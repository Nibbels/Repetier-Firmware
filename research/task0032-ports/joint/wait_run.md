# X44 · Die erste RX-Folge beim Warten auf die Z-Korrektur

**Die Heizfreigabe bei `0xec26 × 0xe438` ist auch bei tatsächlichem
Warten bedingt abgedeckt.** Bei 250.000 Baud und TX bis 84 kann der
zweite Empfang bis Takt 1.260 beendet sein. Bis zum frühesten dritten
Byte bleiben mindestens 20 Takte. Das gilt bei den
[Zeit- und Pfadbedingungen der Heizfreigabe](wait_window.md),
einschließlich freier Timer3-Proben und A und T ab 1.179.
Alle Zeiten beziehen sich auf die Auswahl von TX. A steht für die
erste Auswahl von COMPA und T für den nächsten Timer1.

## Welche Paare erfasst die Rechnung?

Die Tabelle gilt für Arduino #2995, warmen Betrieb, I = 36,
einen bei TX leeren Empfänger, ersten RX-Abschluss während TX und
mindestens 640 Takte zwischen RX-Abschlüssen. RX-Abschluss meint den
Zeitpunkt im [Empfängermodell](../solo_auto.md), an dem ein Byte
bereitsteht. Die 10.196 gemeinsamen Phasen und die
[Bedingungen des Ausgangslaufs](progress.md) gelten bis zur
ersten Lücke. Ein Paar zählt als offen, solange noch eine seiner
Phasen offen ist. Die Zeilen sind alternative Annahmen.

| Bedingungen bei TX bis 84 | Offen bei Fahrt | Offen breit |
|---|---:|---:|
| Ohne die zusätzlichen Bedingungen | 214 | 273 |
| [A ab 1.409](wait_counter.md) | 12 | 24 |
| [Kurze Rückwege und direkte Übernahme](wait_scope.md) an beiden Z-Stellen | 0 | 0 |
| Gleiche Rückwege, tatsächlich wartender Z-Pfad mit passender Frist | 0 | 5 |

Die [gemeinsamen Fristen](wait_scope.md) berücksichtigen auch die
[übrigen 67 bzw. 81 Paare](wait_short.md). Die erste Variante mit
kurzen Rückwegen benötigt bis zu 21 Timer0-Schritte, bei freien
Proben und zusätzlicher T-Frist am aktiven Schritt reichen 19.
Die Z-Stellen sind getrennt nach [Vorlauf](wait_prefix.md),
[Wartefrist](wait_deadline.md) und [Heizfreigabe](wait_grant.md)
geprüft. Ergänzend gibt es Fristen für [lange Aufträge](wait_resume.md)
und [Aufwärmeinträge](wait_level.md). Für den direkten Weg stehen
Prüfungen der [BedMesh-Höhen](wait_mesh.md), der
[SenseOffset-Freigabe](wait_mesh_gate.md) und eines
[örtlich begrenzten Beispiels](wait_mesh_local.md) zur Verfügung.
Das Beispiel beschreibt kein gemessenes Bett.

## Fünf Fehler beim tatsächlichen Warten

Bei 618 Takten altem Rest, A und T ab 1.179 bleiben nach der
[erneuten Prüfung](wait_window.md) noch 41.146 Paar-Phasen offen.
Davon gehören 362 zum IN vor der Abschaltung, die übrigen vier
Stellen haben je 10.196. Diese Stufe setzt für die
[sieben anderen Fehler](wait_fault.md) deren eigene Rückwege voraus.

* Das [IN vor dem Abschalten](wait_cut.md) ist bei passenden
  Betriebsbedingungen mit vollständig belegten Zeitgrenzen
  abgedeckt. Beim [echten Folgeeintritt](wait_terminal.md) sind
  dafür bis zu 1.532 Takte bis zum nächsten Timer1 erforderlich.
* Für [Bewegung und Druckgrenze](wait_stop.md) gibt es weitere
  Bedingungen für die Heizfristen. Die beiden verbleibenden Adressen
  in `afterStopAndIN` gelten nur beim Zusammentreffen der jeweils
  passenden drei Einzelnachweise, zunächst für regulären Folge-Timer1.
* Für die [Lage der Byteabschlüsse](wait_wire.md) sind Annahmen über
  die realen Ankunftszeiten und den nächsten Timer1 erforderlich.
  Weder eine Pause noch ein bestimmter Sendeabstand wird erzwungen.

Die Zahlen belegen keine vollständige Betriebshistorie, keine
Häufigkeiten und keine Hardwarefreigabe. Die übrigen Phasen,
spätere Empfangsfolgen, erneutes Freigeben und weitere Bauwege
bleiben gesondert zu prüfen.

## Wiederholen

Ab `research/task0032-ports` mit [den Referenzeingaben](../solo_auto.md#wiederholen)
und den dort erzeugten Berichten ausführen. [Der Lauf](wait_run.py)
nutzt den [geprüften Vorgänger](zqueue_run.md), teilt die unabhängigen
Berechnungen auf und baut den Timer1-Graphen für alle neuen
verknüpften Prüfungen gemeinsam auf. [Die Wiederholung](wait_check.py)
prüft auch bei einem gespeicherten Ergebnis die Programme und die
bisherigen Nachweise. Für die statische Übertragung wiederholt sie
die Quellprüfungen und den bisherigen [Datumsabgleich](step_date.md).
`--refresh` wiederholt auch die vorherigen Projektionen.

```sh
python3 -B joint/wait_check.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/wait.json"
python3 -B joint/wait_check.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" --date-pair "$W/integration" "$W/3000.zip" \
    --jobs 4 --report "$W/wait-3000.json"
```

| Ergebnis | SHA-256 |
|---|---|
| Arduino #2995, seriell und parallel | `7b67f4955a56dbad91fb8fde69217ea77246c18f27cb6c7118f26e804d6e34b0` |
| Mit statischem Abgleich für Arduino #3000 | `2c9402a5b38b0bad27070835c29727c83a7b424f47f3b70cbae10f06d7a43254` |

[Prüfung der Zusammenführung](wait_run_test.py) und
[Gegenproben für gespeicherte Ergebnisse](wait_check_test.py).
`conditional=True`, `releaseProof=False`.
