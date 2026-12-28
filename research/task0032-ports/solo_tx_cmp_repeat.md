# Solo X44 · Timer1 während der Pausenfortsetzung

**Im breiten Fall mit TX bis 84 bleiben [von 512 Paaren](solo_tx_guard_entry.md) noch 509 offen.** Die drei zusätzlichen Paare verbinden die Rückkehr aus TX bei 0xe7f4 oder 0xe7f6 mit zwei Befehlen des Vordergrunds. Die alten Timer1-Grenzen von 506 und 505 Takten bleiben bestehen. Die positive Z-Korrektur kann bei 0x1fe80 den elektrischen Endschalter zweimal unterschiedlich lesen. Deshalb lässt sich die [Kürzung am Z-Warteweg](solo_tx_cmp_wait.md) hier nicht auf beide Richtungen übertragen.

## Welche Pausenphase erhalten bleibt

Der [Prüfer](solo_tx_cmp_repeat.py) übernimmt die [frühere Prüfung der Pausenphase](solo_tx_fg_state.md). Wer bei 0x1d58a oder 0x1d58c im Vordergrund fortsetzt, hat bei 0x1d556 den Wert 12 oder 13 gelesen. Während der Unterbrechung kann Timer1 bei 0x1a112 nur 1 oder 2 schreiben. Die sechs anderen Vektoren verändern das Byte 0x0a6a nicht. Die bisherigen Voraussetzungen für indirekte Zugriffe und gültige Objekte bleiben bestehen.

Auf beiden Fortsetzungen verfolgt der Prüfer die gesperrten Aufrufe ab 0x1d58e und 0x1d596 einschließlich ihrer Unteraufrufe. Die einzige Schreibstelle für die Pausenphase bei 0x1d5a6 übernimmt entweder 6 von 0x1d80a oder 7 von 0x1d5a4. Nach dem Wiederherstellen von SREG liegen noch mindestens sieben offene Befehle in derselben Funktion. Damit bleibt die Pausenphase bis zur letzten benötigten Auswahl ungleich null.

## Beide Eintrittswege des folgenden Timer1

Die [bisherige Rechnung](solo_tx_chain.md) gilt für neue Timer1-Aufrufe der regulären Klasse. Mit der erhaltenen Pausenphase kann kein solcher Aufruf zwischen der Rückkehr des alten Timer1 und der siebten Auswahl beginnen.

| Restzeit | Zustände bis zum Test | Bedingung für die reguläre Klasse |
|---|---:|---|
| Positiv | 109 | Vor der ersten Öffnung muss der Test bei 0xe72e nach 0xe780 springen. Er verlangt Pausenphase null. |
| Null | 142 | Bei 0xe638 ist das Terminalbyte null. Bis zum Lesen bei 0xe87e verändert es kein möglicher Schreiber. Daher führt 0xe884 nach 0xe8ae, und 0xe8c0 muss mit Pausenphase null nach 0xe8c2 weiterlaufen. |

Auf dem zweiten Weg liegen bis zu vier Öffnungen vor dem Pausentest. Die Rechnung verlangt die bereits vorausgesetzte reguläre Klasse des eintretenden Aufrufs auch dann, wenn die Empfangslücke vor diesem Test liegt. Ein tatsächlich anders abzweigender Timer1 während einer Pause bleibt außerhalb des Nachweises.

## Auswirkung auf die Adresspaare

| Rückkehr aus TX | Fortsetzung im Vordergrund | Weitere Auswahlen im alten Timer1 | Bisher offene Phasen bei TX bis 84 ohne zusätzliche COMPA-Grenze |
|---|---|---:|---:|
| 0xe7f4 | 0x1d58c | 1 | 10.196 |
| 0xe7f6 | 0x1d58a | 0 | 10.196 |
| 0xe7f6 | 0x1d58c | 0 | 10.196 |

Nach RETI genügt für diese drei Paare die bereits geprüfte Vordergrundzeit zusammen mit den anderen Diensten. Die verbleibenden Paare behalten ihre bisherigen Phasenmasken.

| Vordergrund | TX bis | Ohne zusätzliche COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 509 | 44 | 32 |
| Breit | 74 | 471 | 42 | 28 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 384 | 16 | 9 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 352 | 14 | 9 |

In der ersten Zeile ohne zusätzliche COMPA-Grenze sind 3.669.885 Kombinationen aus Paar und Phase offen. 74 der 509 Paare betreffen die Kraftmessung. In den 6.200 Phasen mit spätem COMPB und spätem Überlauf sind 352 Paare offen, davon 58 in der Kraftmessung. `releaseProof=False`.

Den Prüfer mit aktiven Assertions und denselben drei Eingaben wie den Vorgänger ausführen.

```sh
python3 -B solo_tx_cmp_repeat.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
