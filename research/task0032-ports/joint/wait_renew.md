# X44 · Neue E-Buchungen und ausstehende Z-Korrektur

**Die Einzelschritte können den benötigten E-Saldo erzeugen. Die
gemeinsame Zeitachse mit dem geprüften Heizregler und der angenommenen
Hostantwort scheidet unter den unten verlinkten Bedingungen aus.**
Die 17 Prüfungen betreffen vor allem `0xec26 × 0xe438`. Aus den
getrennten Ausführungen ergibt sich keine vollständige Druckfahrt.

| Frage | Ergebnis und geprüfte Voraussetzung |
|---|---|
| Wer bucht? | [Quellen](wait_writers.md), [IRQ-Graphen](wait_owners.md) und [Aktivierung](wait_activation.md) trennen Nachfüllen, Aktivieren und produktiven Schritt. |
| Bleibt der X-Abschluss ausgeschlossen? | Bei der bisherigen Pulsphase mit den [letzten X-Abständen](wait_lastbook.md) und [ausreichend begrenzter E-Dichte](wait_density.md) bleiben 48 bzw. 37 Takte. |
| Was passiert bei X = E = 1? | [Zwei geplante Linien](wait_singleline.md) erzeugen aus einem gehaltenen Vorwärtsschritt zwei oder drei offene Schritte. Die Richtungswahl kann innerhalb des zweiten produktiven Timer1 liegen. |
| Was kann der Leerlauf freigeben? | Die [Vorhaltprüfung](wait_relax.md) unterscheidet reguläre Ausgänge und abgelaufene Heizfreigaben. Der E-Timer darf bereits laufen. |
| Wann reicht die Zeit trotz E-Puls? | Bei den [geprüften Z-Proben](wait_vacant.md) und [Hotend ohne Bettanforderung](wait_hotonly.md) genügen im Leerlauf bis zu 1.311 Takte. Das Startmodell erlaubt alle ersten Bytephasen. |
| Ist nur eine E-Phase kritisch? | Der [durchlaufende Vergleich](wait_compare.md) zeigt den vorbereiteten Verlust bei 17 OCR0A-Werten. |
| Passt die Z-Uhr? | Die [Z-Flanken im aktiven Platz](wait_age.md) liefern drei [negative Folgestufen](wait_align.md) mit früherer Unterbrechung der Heizfunktion. Die [späte Rücksetzung](wait_publish.md) verlangt einen erneuten Zielwechsel außerhalb des verfügbaren Reglerwegs. |
| Passt die Hostantwort? | Mit [begrenzter Timer1-Arbeit, Richtungswahl und einem Puls](wait_outlay.md) liegt CR von ACK16 spätestens bei −3.433 statt −3.090. |

## Kontrollen am Start des fünften N21-Bytes

Die fünf Raster enthalten pro X44-Programm zusammen 18.965
Ausführungen. Sie überlappen sich teilweise und enden vor Abschluss
des fünften Bytes. Die Zeilen haben unterschiedliche Bezugsgrößen.

| Prüfraster | Je Bild | Befund |
|---|---:|---|
| [321 oder 322 offene Schritte](wait_crossing.md) | 480 | Bei 322 je 22 Verluste unter 80, bei 321 je null |
| [1 bis 320 in beiden Richtungen](wait_below.md) | 6.899 | Alle 640 vorzeichenbehafteten Abstände vertreten, kein Verlust |
| [OCR0A 173 bis 201](wait_compare.md) | 3.520 | Bei 184 bis 200 je 22 unter 40 bei bereits negativer Z-Richtung |
| [Z-Stufe 10, 11 oder 14](wait_align.md) | 4.200 | Alle vier Bytes erhalten. Stufe 11 ist eine Projektion gleicher Gutschrift. |
| [Aktive Bettanforderung](wait_bed.md) | 3.866 | Bei 322 im Grundraster je 40 unter 80, bei 321 keine. Die fallende Bettflanke verschiebt die Unterbrechung. |

Die drei früheren Fälle einer Pulsphase und die 17 Vergleichswerte
sind keine weiteren Adresspaare. Für andere Last, Phase, Zielwechsel
oder frühere Ausgabe gelten die Ausschlüsse nur bei gesondertem
Nachweis der Voraussetzungen. Eine Reihenfolge physisch gleichzeitiger
Ereignisse auf dem Gerät ist weiterhin offen.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions, NumPy, NetworkX
3.4.2, Host-Compiler und den [gebundenen Eingaben](../solo_auto.md#wiederholen).
Der [vorige Abschluss](wait_closure.md#wiederholen) liefert die
ersten beiden Berichte und mit `--finish` die Eingabe für den
[gemeinsamen Prüfer](wait_renew.py). W liegt außerhalb des
Repositorys. Die vier Programme sind Arduino #2995, Native #1431,
Arduino #3000 und Native #1436, jeweils X44.

```sh
set -eu
set -- "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B joint/wait_closure.py "$W/source" "$@" --finish "$W/history.json" "$W/levels.json" > "$W/finish.json"
python3 -B joint/wait_renew.py "$W/source" "$@" --finish "$W/finish.json" --cache "$W/renew"
python3 -B -m unittest discover -s joint -p 'wait*_test.py'
```

Ohne `--cache` entstehen die 17 Berichte jedes Mal neu in einem
temporären Verzeichnis. Die Bildprüfungen laufen intern parallel.
Mit `--cache` bleiben fertige Einzelberichte für die Fortsetzung
erhalten. `--rerun age --rerun hotonly` wiederholt zum Beispiel genau
diese beiden zusätzlichen Prüfungen. Die Quellprüfung `writers`
und der Archivabgleich laufen immer. Die Standardfehlerausgabe
unterscheidet `running` von `verified`.

Nur der vollständige SHA-256 der fest gebundenen JSON-Zeile mit LF
erlaubt die Wiederverwendung. Der Prüfer überschreibt keinen
abweichenden Bericht. Die [Tests](wait_renew_test.py) prüfen auch
veränderte Eingaben, Bildreihenfolge, Status und unvollständige
Ausgaben. Bei einem neuen Build sind die Bindungen neu zu prüfen.
Ein wiederverwendeter Bericht belegt keinen neuen Lauf eines
geänderten Prüfprogramms.

SHA-256 der gemeinsamen sortierten JSON-Zeile mit LF
`6cf71670080f610541a2844c37d5ec2a6a294ef278e67a1c016eea68a6a2b46b`.

`conditional=True`, `unconditionalPairReduction=0`, `combinedJob=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
