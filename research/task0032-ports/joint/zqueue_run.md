# X44 · Welche Z-Prüfungen zur Queue führen

**Bei direkter Übernahme des Queue-Eintrags sind alle 72 offenen
Paare der beiden Z-Stellen in fortgesetzter Fahrt abgedeckt.**
Im breiten Modell sind es 84. Die Klassen überschneiden sich.
Die Aussage betrifft auch `0xec26 × 0xe438`, bei dem Timer1 die
Heizfreigabe direkt vor CLI unterbrochen hat. Den anderen Eintritt
`0x2d216 × 0xe438` behandelt die [Schrittprüfung](step_check.md).

## Bedingungen und Ergebnis

Für die [beiden Z-Stellen](zqueue_entry.md) ist an der tatsächlich
erreichten Übernahme die Queue belegt, QueueTaskId null und das
[Sperrbit](faultflags.md) frei. Aufwärmeinträge sind zulässig.
Die Firmware darf an dieser Stelle direkt zur Queue gehen.
Eine ausreichende Bedingung ist eine ausgeglichene Korrektur.
Bei eingeschaltetem Ausgleich genügt auch Ziel null oder ein
Restbetrag bis einschließlich der [aktiven Schwelle](../solo_auto_zlimit.md).
Für den [flachen Slot 0 mit SenseOffset](zqueue_sense.md)
ist die letzte Bedingung unter den dortigen Voraussetzungen
für jede Reihenfolge von Zielen und Korrekturschritten geprüft.

Die [Zeitprüfung](zqueue_rx.md) zeigt, warum auch ein später TX
und eine lange Heizfreigabe zulässig sind. Der Empfang erreicht eine
Lücke schon im alten Timer1. Die Tabelle gilt für TX bis 84, die
[gemeinsamen 10.196 Phasen](progress.md) und die erste RX-Folge.
Jede Zelle nennt offene Paare und Paar-Phasen.

| Voraussetzungen | Fortgesetzte Fahrt | Breit |
|---|---:|---:|
| Gemeinsame Rechnung | 214 · 1.800.849 | 273 · 2.213.699 |
| Direkte Übernahme bei beiden Z-Tests | 142 · 1.142.755 | 189 · 1.466.745 |
| Dazu warmer Vorlauf an den Schrittstellen | 128 · 1.039.268 | 177 · 1.363.160 |
| Dazu E-Aufnahme und Z-Alter ab 114 | 124 · 1.008.351 | 169 · 1.329.919 |
| Dazu freies Flag bei den drei geprüften Kombinationen | 121 · 977.763 | 166 · 1.299.331 |

Bei TX bis 74 sind es in der letzten Zeile 120 bzw. 163.
Die [Projektion](zqueue_run.py) prüft in beiden TX-Klassen jeweils
die reguläre und die Z15-Variante. Sie zählt die nachgewiesenen
Kombinationen aus Timer1, Vordergrund und Phase des Hauptberichts
an `0xec24` und `0xec26`. Nur diese werden abgezogen. Die zusätzlichen
Bedingungen am Schritt und am dritten NOP betreffen andere Stellen.
Für die beiden Z-Stellen allein gibt es auch eine [Prüfung über
alle 16.384 Timerphasen](zqueue_rx.md), getrennt von dieser Tabelle.

**Offen bleiben insbesondere tatsächliches Z-Warten über `0xecda`,
Pausen- und Sonderaufträge sowie eine erneute Freigabe der E-Uhr.**
Ob eine aufgezeichnete oder künftige Fahrt die Bedingungen erfüllt,
ist separat festzustellen. Die Rechnung gibt keine Häufigkeit für
die offenen Kombinationen an.

## Wiederholen

Mit [Referenzeingaben](../solo_auto.md#wiederholen) und den dort
erzeugten Berichten ab `research/task0032-ports` ausführen.
Die [geprüfte Wiederholung](zqueue_check.py) verwendet auch den
gesamten [vorherigen Nachweis](step_check.md). Die zweite Variante
wiederholt die [Datumsprüfung](step_date.md) für Arduino #3000.
Sie prüft die Quellbedingungen im zweiten Stand erneut.

```sh
python3 -B joint/zqueue_check.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/z-queue.json"
python3 -B joint/zqueue_check.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" --date-pair "$W/integration" "$W/3000.zip" \
    --jobs 4 --report "$W/z-queue-3000.json"
python3 -B -m unittest discover -s joint -p '*_test.py'
python3 -B -m unittest discover -s . -p 'solo_auto_*_test.py'
```

Der erste Aufruf erzeugt fehlende Stufen. Die Wiederholung prüft
auch bei vorhandenem Ergebnis die beteiligten Programme, die
[Modellgrenzen](zqueue_run_test.py), den [Bericht und seinen
Geltungsbereich](zqueue_check_test.py). `--refresh` rechnet ab der
Projektion über den beiden bestätigten RX-Basisberichten neu.
Serieller und paralleler Lauf liefern dieselben Bytes.

| Ergebnis | SHA-256 |
|---|---|
| Arduino #2995 | `f7d7684f2b1915ea24666e85b99da92ed85cb190dbca2bcfaf98a8cb19536b89` |
| Mit statischem Abgleich für Arduino #3000 | `6f9abbcfd9860a0ba262b82739f5bef2ad08a1d4c7f4ed53bf66681a6fb5195c` |

Keine Übertragung einer Laufhistorie, eines Native-Zeitnachweises
oder einer physischen Abnahme. `releaseProof=False`.
