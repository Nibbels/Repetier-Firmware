# Solo X44 · Welche Rückwege bleiben bei laufender Queue?

**Bei `0xe7a8` entfällt der Rückweg vor der ersten Auswahl. Bei `0xec26` sinkt seine Obergrenze von 649 auf 639 Takte.** Dafür genügen die bisherigen Bedingungen der [Zeitrechnung](solo_tx_spacing.md). Für eine gewöhnliche, ungesperrte Übernahme ohne Warten auf die Z-Korrektur erreicht auch `0xec26` alle sieben Auswahlen vor RETI.

[solo_tx_slots.py](solo_tx_slots.py) zählt ab der Rückkehr aus TX nur die eigenen CPU-Takte des bereits laufenden Timer1. Jede Spalte nennt die Obergrenze bis einschließlich RETI nach genau j Auswahlen. Ein Strich schließt diesen Rückweg aus.

| TX-Stelle | j = 0 bisher | j = 0 jetzt | j = 1 | j = 2 | j = 3 |
|---|---:|---:|---:|---:|---:|
| 0xe7a8 | 441 | – | 568 | 570 | – |
| 0xe7a6 | – | – | bisher 442, jetzt – | 569 | 571 |
| 0xec26 | 649 | 639 | – | – | – |
| 0xec24 | – | – | bisher 650, jetzt 640 | – | – |
| 0x2d216 | 393 | 393 | – | – | – |

## Warum der zweite Test entscheidet

Bei `0xe7a8` führt der Nullzweig des Zeigertests bei `0xebea` über mindestens sieben Auswahlen bis zum erneuten Test bei `0x313d8`. Jeder früher erreichte zweite Test sieht daher einen aktiven Eintrag. Bei `0xec26` steht dagegen schon fest, dass der Zeiger null war. [Die Prüfung der Schreibzugriffe](solo_tx_z.md) gilt für beide Fälle. Zwischen beiden Belegungstests auf `0x168f` bleiben alle 28 Zustände gesperrt und ohne Schreibzugriff auf den Zähler. Die Queue bleibt auf diesem Weg belegt.

Beim Warten auf die Z-Korrektur führt der Weg über `0xecda` direkt zur Timerprogrammierung. Auf den 170 Zuständen bis zum Zeigertest bei `0x30f26` bleibt der Zeiger null. Damit entfällt der längere Zweig. Die folgenden Stufen schränken den alten Timer1 jeweils zusätzlich ein.

| Stufe | Zusätzliche Bedingung, falls der Test erreicht wird | Frühes RETI |
|---|---|---|
| `dispatch` | Kein Warten über 0xecda | 0xec26 höchstens 522 |
| `ordinary` | QueueTask gleich null | 0xec26 höchstens 364 |
| `unblocked` | Bit 7 bei 0x31422 gelöscht | 0xec26 entfällt |
| `no_z_retry` | Kein erneuter Z-Versuch über 0x2d27c oder 0x2dc8c | 0xe7a8 höchstens 460 und 462, 0x2d216 höchstens 285 |
| `no_retry` | Kein Aufschub wegen fehlender E-Kapazität über 0x2dcd4 | Entfällt an allen fünf Stellen |

An den beiden vorangestellten NOP verschieben sich j und die Taktzahl um jeweils eins. Die [Schrittbedingung](solo_tx_z.md) bei `0xe7a8` und `0xe7a6` beeinflusst nur die Zeit **bis zur Auswahl im noch laufenden Timer1**. Ohne sie liefert `bounds(..., unrestricted=True)` bei `0xe7a8` die Reihe 201, 1.014, 1.025, 1.027, 1.028, 1.030 und 1.032 statt 201, 789, 800, 802, 803, 805 und 807. Alle RETI-Werte bleiben gleich.

## Rückgabe des vorderen Eintrags

Die folgenden Fälle gelten unabhängig von den fünf Stellen oben. `after_warmup` schließt den Aufwärmzweig von `0x31456` nach `0x3145a` aus. Damit entfällt der Aufruf bei `0x31464` vollständig. `populated` fordert zusätzlich eine belegte Queue **nach** der Rückgabe bei `0x2ca28`. Damit entfällt die Leerlaufplanung. `joined` setzt nach der Aufwärmphase den vorbereiteten Nachfolger über `finishMove` bei `0x2d190` voraus. Der Prüfer trennt die [Aufrufkontexte](solo_tx_retire.md) anhand des Stapels.

| TX-Stelle | j | Bisher | Ohne Aufwärmzweig | Dazu weiter belegt | Mit vorbereitetem Nachfolger |
|---|---:|---:|---:|---:|---:|
| 0x31464 | 1 | 567 | Stelle entfällt | Stelle entfällt | Stelle entfällt |
| 0x28454 | 0 | 562 | 281 | 203 | – |
| 0x2ca4e | 1 | 286 | 286 | 208 | – |

Bei erfolgreichem `enableSteppers` entfällt bei `0x31478` der Rückweg mit 143 Takten nach einer Auswahl. Die Stelle `0x3147c` mit bisher 141 Takten ohne Auswahl ist in diesem Fall `enabled` unerreichbar.

## Z-Korrektur und Restzeit

Für `settled` stimmen die beiden 32-Bit-Werte für Ziel und ausgeführte Z-Korrektur beim Vergleich ab `0x30f86` überein. Damit entfällt der längere Weg zur nächsten Korrektur.

| TX-Stelle | j | Bisher | Z ausgeglichen |
|---|---:|---:|---:|
| 0xe7f4 | 1 | 508 | 231 |
| 0xe7f6 | 0 | 507 | 230 |
| 0xe802 | 0 | 501 | 224 |
| 0xe8f4 | 1 | 109 | 109 |
| 0xe8f4 | 2 | 504 | 227 |
| 0xe8f6 | 1 | 503 | 226 |
| 0xe8f8 | 0 | 107 | 107 |

Die beiden folgenden Bedingungen gelten zusätzlich und jeweils beim tatsächlich erreichten Test im alten Timer1, auch vor TX. Bei `short` liegt die Anforderung bei `0xe8f4` unter 3.000 Takten. Damit entfallen die TX-Stellen `0xe802`, `0xe8f6` und der zweite Rückweg bei `0xe8f4`. Bei `no_wait` ist die Restzeit bei `0xe7c4` null. Damit entfallen die TX-Stellen `0xe7f4` und `0xe7f6`. Für `short_no_wait` bleiben in dieser Tabelle nur die beiden unveränderten Zeilen.

Mit aktiven Assertions und den beiden Eingaben von [solo_tx_phase.py](solo_tx_phase.md) ausführen. Eine Nullreihe zusammen mit einem leeren RETI-Ergebnis markiert eine unerreichbare Stelle. Fremde Dienste, Vordergrund und weitere Timer1 kommen gesondert hinzu. Die Rechnung belegt keine tatsächliche Häufigkeit der Fälle und keine allgemeine RX-Garantie. `releaseProof=False`.
