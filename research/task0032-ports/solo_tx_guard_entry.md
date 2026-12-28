# Solo X44 · Welche Timer1-Eintritte vor einer geschützten Einzelfahrt möglich sind

**Alle 25 Paare mit den drei Vordergrundadressen 0x242ec, 0x242ee und 0x242f0 sind in der untersuchten Klasse abgedeckt.** Die [bisherige Rechnung](solo_tx_cmp_wait.md) enthält mögliche Kombinationen aus einer bereits belegten Queue und der zweiten Zulassungsprüfung in `runGuardedMoveTo`. Die erste Zulassung schließt diese Kombination aus.

## Zwischen den beiden Prüfungen

Der [Prüfer](solo_tx_guard_entry.py) verfolgt den Aufruf bei 0x2402a im X44-Bild aus #2995. Jede der drei Fortsetzungen erfordert den Sprung bei 0x24030 und damit ein Ergebnis ungleich null. Der Rückweg bei 0x23724 liefert null. Der andere Rückweg verlangt eine leere Queue bei 0x236f6 und keinen aktiven Direktauftrag bei 0x236fe. Anschließend prüft der gesperrte Abschnitt ab 0x387ca alle acht Bytes des Z-Korrekturziels und der ausgeführten Korrektur auf null.

Die bisherigen Bedingungen für intakte Objekte und die ausschließlichen Schreiber sind wesentlich. Bei leerer, gültiger `MoveQueue` gibt es zum Zeitpunkt der Vordergrundabfrage keinen aktiven Eintrag. Der Vordergrund allein veröffentlicht neue Einträge. Nur er kann einen Direktauftrag beginnen. Zwischen den Tests schreibt er keines der geprüften Felder. Die Suche erfasst 1.053 Befehlsadressen einschließlich 29 aufgerufener Kontexte. Die einzige direkte Schreibstelle der sechs weiteren Vektoren in diesen Feldern ist 0x2223a in `stopDirectMove`. Für den bereits inaktiven Zustand 0 gehen die drei Vergleiche mit 255, 250 und 252 an diesem Schreibzugriff vorbei.

Auch ein beliebiger weiterer Timer1 vor dem betrachteten TX erhält die Bedingungen. Bei leerer Queue, gelöschtem Zeiger und inaktivem Direktauftrag kann kein Schritt aus der Queue oder einer Direktfahrt starten. Die Tests bei 0x310f0, 0xec84 und 0x30f8e sehen weiterhin keinen Z-Rückstand. Der Teilgraph mit 1.205 Zuständen enthält keinen direkten Schreibzugriff auf die geprüften Felder und endet auf jedem Rückweg mit RETI. Dabei sind auch Terminal- und Pausenprüfungen enthalten.

## Im unterbrochenen Timer1

Die [bisherige Eintrittsklasse](solo_tx_print.md) setzt **bei Erreichen von 0xebf0** eine belegte Queue voraus. Auf diesem Weg kann daher keine der drei Fortsetzungen mit dem regulären Fall kombiniert werden. Der reale Leerlaufzweig über 0xebf4 bleibt eine andere Aufgabe. Der Prüfer schneidet nur diesen Test aus dem Graphen der Klasse heraus. Im Rest mit 1.024 Zuständen liegen ab 0xe7a8 vor einem vollständigen RETI mindestens sieben Auswahlen.

Von den 25 Paaren bleiben damit fünf mit den Stellen 0xe7f4 und 0xe7f6 zur Zeitprüfung. Für sie gelten die [bereits geprüften Zeiten bei ausgeglichener Z-Korrektur](solo_tx_slots.md) von 231 und 230 Takten bis RETI. Der vollständige bisherige Ansatz für die Vordergrunddauer und weitere reguläre Timer1-Eintritte genügt damit bis zur ersten Empfangslücke.

| Vordergrund | TX bis | Ohne weitere COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 512 | 44 | 32 |
| Breit | 74 | 474 | 42 | 28 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 387 | 16 | 9 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 355 | 14 | 9 |

Die breiteste Zeile enthält noch 3.700.473 offene Kombinationen aus Paar und Phase. 74 der 512 Paare betreffen die Kraftmessung. In der Teilmenge mit 6.200 späten Timerphasen bleiben 355 Paare, davon 58 in der Kraftmessung. Das sind offene Zeitabschätzungen. Der Prüfer verwendet dieselben drei Eingaben und aktiven Assertions wie der Vorgänger. `releaseProof=False`.
