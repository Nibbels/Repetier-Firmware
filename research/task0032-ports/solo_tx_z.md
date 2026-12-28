# Solo X44 · TX an den beiden Queue-Tests

Der [Prüfer](solo_tx_z.py) verwendet die Kosten und Eintrittsannahmen aus [solo_tx_phase.py](solo_tx_phase.md). Er lässt den nominalen Z-Zweig in der regulären Queue offen. Die Schranken zählen ab der Rückkehr aus TX die eigene CPU-Zeit bis zur ersten bis siebten Auswahl. Vordergrund und neuer Timer1 behalten die bisherigen Kosten. Fremde Dienste und die Zeit bis zur UDR-Lesung kommen gesondert hinzu.

| Rückkehr und Fall | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0xec26, reguläre Queue | 827 | 833 | 839 | 1.004 | 1.087 | 1.514 | 1.520 |
| 0xe7a8, verschobener Z-Schritt | 175 | 746 | 752 | 758 | 923 | 1.006 | 1.433 |
| 0xe7a8, übrige Wege bei X-Schritt, Y-Schritt, Z aktiv, E aktiv oder reinem E | 619 | 638 | 685 | 796 | 879 | 1.306 | 1.325 |
| 0xe7a8, übrige Wege bei Z bereit | 619 | 789 | 800 | 802 | 879 | 1.306 | 1.325 |
| 0xe7a8, Maximum dieser Fälle | 619 | 789 | 800 | 802 | 923 | 1.306 | 1.433 |

**Bei 0xec26 genügt die reguläre Queue ohne weitere Schrittbedingung.** Jeder Zugang führt über den Nulltest bei 0xebea in Richtung 0xec0e. Bis zum erneuten Test bei 0x313d8 schreibt Timer1 auf den 674 dazwischenliegenden Zuständen weder direkt noch indirekt auf 0x168b oder 0x168c. Für verschachtelte Dienste gilt die [Prüfung der sechs Vektoren](solo_adc_z.md). Der erneute Test führt bei Erreichen daher immer nach 0x313dc. Die Aktivierung eines neuen Eintrags bleibt möglich.

**Bei 0xe7a8** werden die beiden Wege zum [erneuten Z-Versuch](solo_adc_z.md) gesondert geprüft. Für jeden übrigen Ablauf genügt eine der folgenden Bedingungen. Jede Bedingung bezieht sich nur auf die im alten Timer1 tatsächlich erreichten Tests.

- X-Schritt über 0x2d356, 0x2d5a0 und 0x2d5bc.
- Y-Schritt über 0x2d362, 0x2d396 und 0x2d3b2.
- Z aktiv beim Test 0x2d802 mit Ziel 0x2d806.
- E aktiv beim Test 0x2dc8e mit Ziel 0x2dc92.
- Reines E über 0x2d358, 0x2d360, 0x2d804 und 0x2dbfc.
- Z bereit beim Test 0x310c4 mit Ziel 0x310c8.

Ein X- oder Y-Schritt bezeichnet die Entscheidung der Schrittrechnung vor der physischen Ausgabe. Für 0xe7a8 wird hier keine vollständige Abdeckung aller Bewegungen ohne diese Pfadbedingungen behauptet.

Nach [solo_adc_z.py](solo_adc_z.py) und [solo_tx_queue.py](solo_tx_queue.py) mit den beiden Argumenten von solo_tx_queue.py ausführen. Die Funktion `prefixes(g,ins,irq,prior,gate)` liefert die zwei Zeilen für die gemeinsame Phasenrechnung. Eine allgemeine RX-Garantie bleibt offen. `releaseProof=False`.
