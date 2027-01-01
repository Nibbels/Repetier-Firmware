# Abschluss der letzten zwei RX ab 15 Timer0-Ticks

**Ab dem letzten sichtbaren Byte reichen 47.155 CPU-Takte für ein
einzelnes Byte oder 63.539 mit höchstens einem älteren davor.**
Das sind bei 16 MHz weniger als 2,95 bzw. 3,98 ms. Die Phase von
Timer0 und der Stand des ADC-Probenzählers dürfen unbekannt sein.
Die engeren [Einzelfristen](rx_early.md) gelten weiter, wenn ihre
zusätzlichen Voraussetzungen belegt sind.

RF2000-X44 im laufenden Betrieb auf den [gebundenen Bildern](revisions.md#25b4c05f).
Für alle beteiligten Dienste einschließlich des Vorgängers gelten die
[15er-Bedingungen](floor15.md), insbesondere 15 bis 254 Timer0-Ticks
auch für jeden positiven Rest und die Einmalbedingung für TOV3.
Es gelten die [Empfangsbedingungen](rx_early.md), insbesondere
intakte und weiter lesbare Bytes, Platz im Ring und kein weiterer
Abschluss bis zur jeweiligen Frist. Die Rechnung beginnt bei t, wenn
das letzte Byte sichtbar wird. Eine Pause darf beliebig lang gewesen
sein. Einen bereits eingetretenen Verlust erkennt die Rechnung nicht.

## Ein gemeinsames Fenster

O sei ein physischer Timer0-Umschlag. Der feste Schnitt U liegt bei
O + 129. Ab U müssen nur die noch unbedienten Bytes betrachtet werden.
Der [Überlaufnachweis](floor15.md) erledigt den vorherigen Dienst
einschließlich RETI vor O, denn 15.063 + 87 < 16.384. Im betrachteten
Fenster kostet der Überlauf von O höchstens 87. Die vier neuen
B-Flags erscheinen nach dem [normalen Raster](../../solo_timer_chunks.md)
relativ zu U bei −65, 4.031, 8.127 und 12.223. Das nächste liegt
bei 16.319. Der erste der vier Dienste darf bereits laufen.

Betrachte eine Gruppe, in der diese vier B keine ADC-Probe
veröffentlichen. Je B reichen 632 Takte. Das vorangegangene B-Flag
ist bei U schon 4.161 Takte alt. Der Dienst wurde spätestens 3.834
Takte nach seinem Flag ausgewählt. Bis U sind also mindestens 327
Takte verbraucht. Selbst bei einer Veröffentlichung mit TOV3-Quittung
bleiben vom Preis 992 höchstens 665. Dieser Anschnitt kann keine
neue Timer1-Öffnung unterbrechen. Ein alternativer niedrigerer
Anschnitt kostet höchstens 111.

Die [Rechnung für das vorderste wartende Byte](rx_early.md)
verwendet im 15er-Fall ohne A-Anschnitt für alle B zusammen

`863 + 4 × 632 − 198 = 665 + 4 × 632 = 3.193`.

Mit laufendem A entfällt der alte B. Dann reichen 4 × 632 ≤
863 + 3 × 632. Für die drei ersten offenen Timer1-Befehle zählen
nur noch neu ausgewählte Dienste. Es gilt 632 + 2 < 977. Auch
die Grenze für die mechanischen Rückwege bleibt damit gewahrt.
Alle übrigen Kosten sowie die Zahl der Öffnungen sind unverändert.
Folglich endet ein bei U wartender vorderster RX bis U + 14.387.
Ein bereits laufender RX für dieses Byte endet schon binnen 86.
Ein späteres Byte kann den vordersten RX nicht überholen.

## Unbekannte Phase

Der erste Schnitt U ab t liegt höchstens 16.384 Takte später.
Die folgenden Schnitte liegen jeweils 16.384 auseinander.
Somit endet die zugesicherte Bedienung vor dem nächsten Schnitt.
In zwei bzw. drei aufeinanderfolgenden Gruppen liegen acht bzw.
zwölf aufeinanderfolgende B. Selbst bei beliebig ausgelassenen
Übernahmen kann wegen der 32er-Schwelle höchstens eine Gruppe
eine Veröffentlichung enthalten. Mindestens eine bzw. zwei Gruppen
garantieren daher je eine Bedienung, solange noch etwas wartet.
Der ältere Rahmen darf bereits vor t eingetroffen sein.

| Wartende Bytes einschließlich Ziel | Höchstens benötigte Gruppen | Bis RETI ab t |
|---:|---:|---:|
| 1 | 2 | 2 × 16.384 + 14.387 = 47.155 |
| 2 | 3 | 3 × 16.384 + 14.387 = 63.539 |

## Wiederholung

[Der Prüfer](rx_blocks.py) verlangt die unveränderte JSON-Zeile
des [Graphlaufs](rx_early.py). Die [Tests](rx_blocks_test.py)
zählen alle 16.384 ganzzahligen Phasen, Startzähler und
Übernahmemuster unabhängig nach. Ein um einen Takt früherer Schnitt
überschreitet die eingerechneten Restkosten. Eine angenommene
Schwelle von elf würde zwei Veröffentlichungen erlauben.

```sh
python3 -B -m parallel.d.rx_early "$SOURCE" 3002.zip 1438.zip > "$OUT/rx_early.json"
python3 -B -m parallel.d.rx_blocks "$OUT/rx_early.json"
python3 -B -m unittest parallel.d.rx_blocks_test
```
