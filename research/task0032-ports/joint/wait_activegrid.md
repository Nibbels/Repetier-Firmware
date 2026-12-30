# X44 · Nach einem COMPB reichen drei RX-Dienste

**Hat seit dem vorherigen TX ein COMPB stattgefunden, können
COMPB und Überlauf bis zur ersten Empfangslücke nicht mehr
eingreifen.** Für beide direkten Sperren lässt sich dann die
Timer1-Frist verkürzen. Bei früherem Timer1 reicht auch ein kleinerer
Zusatzabstand zum dritten Byteende als in der
[Rechnung ohne Vorgeschichte](wait_activewire.md).

## Wann der vorherige COMPB feststeht

Für Arduino #2995 gilt der [lange innere X-Schritt](wait_activefirst.md)
mit TX bei `0xe802`. P ist die unmittelbar vorherige TX-Auswahl im selben
Timer1. Die Eingangsfrist für das Senderegister schließt einen ersten
TX an dieser Stelle aus. Es gelten die [Bedingungen für den Vorgänger](wait_activetail.md),
insbesondere die erneute Sichtbarkeit von UDRE0 spätestens bei P + 682.
Bis zum betrachteten TX vergehen nach P höchstens 2.129 Takte.

Wenn das jetzt empfangene Byte während TX endet und die
[gleiche Phase](wait_activealigned.md) wie die Übernahme des bei P
geschriebenen Bytes hat, muss nach P ein COMPB gewonnen haben.
Gleiches gilt für die Phasen 363 bis 639 bei TX bis 84 bzw. 353 bis 639
bei TX bis 74 unter den dortigen Voraussetzungen. Ohne gemeinsame
Phase kann man den früheren COMPB auch direkt nachweisen.
Der erforderliche Phasenbezug folgt nicht allein aus der Baudrate.

Bei P war kein COMPB anhängig. Auf dem [PWM-Raster](../solo_tx_grid.md)
liegt die nächste Fälligkeit also frühestens bei 4.097 − 2.129 = 1.968
ab der betrachteten TX-Auswahl. Ein Überlauf kann höchstens 64 Takte
vor dem nächsten COMPB liegen. Von den 10.196 gemeinsamen Phasen bleiben
höchstens 8.516 vereinbar, einschließlich einer vorsorglich mitgezählten
Flagankunft genau bei TX. Die früheste Fälligkeit ist **1.904**.

## Ab der direkten Sperre

Die übrigen Voraussetzungen, alle Preise und die Fälle ohne volle
Abschaltung bleiben wie bei den [Bytefristen](wait_activewire.md).
Für jede volle Abschaltung sei M die Summe aus TX, altem Rest und F1.
Die spätere Timer1-Frist T ist jetzt max(1.179, M + 1).
Bei früherer Frist ab 1.179 erhöht sich die erste Auswahl um höchstens
227 + 2 bei Einstellungen bzw. 149 + 1 bei den übrigen Gründen.
D3 bezeichnet das dritte Byteende. Eine der beiden Spalten
mit Frist und Byteende genügt.

| Grund | TX | Rest | T und D3 mindestens | D3 mindestens bei T ab 1.179 |
|---|---:|---:|---|---:|
| Einstellungen | 84 | 501 | 1.298 und 1.331 | 1.560 |
| Transport | 84 | 501 | 1.304 und 1.337 | 1.487 |
| Diagnose | 84 | 501 | 1.305 und 1.338 | 1.488 |
| HeatWait | 84 | 501 | 1.381 und 1.414 | 1.564 |
| M116, Hotend entfällt, Bettfrist belegt | 74 | 483 | 1.314 und 1.347 | 1.497 |
| M116, Bett entfällt | 74 | 483 | 1.312 und 1.345 | 1.495 |
| M116, beide entfallen | 74 | 483 | 1.288 und 1.321 | 1.471 |

Der [Prüfer](wait_activegrid.py) zählt die wirksamen Vordergrundbefehle
bis zur dritten Lesung. Mit einem Folge-Timer1 und drei RX-Rückgaben
enden die 36 Fälle spätestens bei 1.782, vor 1.904 und dem frühesten
vierten Byteende bei 1.920. Der zweite RX liest noch vor 1.920.
Die dritte Lesung und Rückkehr liegen sogar vor demselben Termin.
Ein weiterer Timer1 scheidet im Terminalzustand 3, 5 oder 6 durch
Selbstsperre aus. Bei Wert 7 gilt die [CTC-Grenze](wait_stop_gap.md).
Die Rechnung endet beim ersten abgebauten Rückstand. Die
[engere Transportrechnung](wait_activelease.md) bei Bettanforderung
null braucht den vorigen COMPB nicht.

## Nachprüfung

Nach der [Eingangsprüfung](wait_activefirst.md) und der
[Phasenprüfung](wait_activealigned.md) mit aktiven Assertions.
Die [Gegenrechnung](wait_activegrid_test.py) rekonstruiert das Raster
vorwärts ab dem letzten Flag und permutiert die Einschübe von Timer1.

```sh
python3 -B -m unittest joint.wait_activegrid_test joint.wait_activealigned_test joint.wait_activewire_test
python3 -B joint/wait_activegrid.py | sha256sum
```

SHA-256 der sortierten JSON-Zeile mit LF
`e528bb3bebb78a2858228e8564db9e95ed356084825eda2f611dbc9ed06deb49`.
Keine bedingungslose Kürzung der Paarliste und keine Hardwarefreigabe.
