# Solo X44 · Zweites Byte bei gemeinsamer Timer3-Zeitbasis

**Eine einmalige Pause von 1.800 zusätzlichen Takten im breiten Fall oder 1.329 bei fortgesetzter Fahrt reicht unter den hier geprüften Bedingungen bis zur ersten Empfangslücke.** Bei 16 MHz sind das 112,5 bzw. 83,0625 µs zusätzlich. Der Sender garantiert eine solche Pause innerhalb eines Pakets bisher nicht.

## Ausgangslage und Zeitfenster

Der [Prüfer](solo_tx_shared_gap.py) übernimmt die [gemeinsamen Ergebnisse](solo_tx_combined.md) für die ersten 2.560 Takte. Für alle noch offenen Phasen verwendet er die Bedingungen der [Prüfung mit zweitem autonomem COMPA](solo_tx_return_gap.md). Zeit null ist die Auswahl von TX. Während TX endet das erste Byte ohne älteren Rückstand, das zweite frühestens bei 640 + s. Ab dann dürfen weitere Bytes wieder nach je 640 Takten folgen.

Die erste Empfangslücke muss vor Takt 4.096 und innerhalb von sieben Auswahlen liegen. Für E bei I = 36 gilt auch zwischen erstem und zweitem autonomen COMPA der volle Abstand von mindestens 2.470 Takten. Die Prüfung schließt eine erneute Freigabe und einen verkürzten alten Rest aus. Die alten Erfolge gelten weiter, weil die letzte benötigte Auswahl dort spätestens bei 2.477 lag und der zweite COMPA frühestens bei 2.531 eintreten kann. Mehr Zusatzzeit s lässt nur RX-Fortsetzungen entfallen.

## Welche Verläufe zusammenpassen

Die Zeit bis zur ersten möglichen Auswahl nach TX wird wie bisher nur für den zweiten COMPA abgezogen, wenn der gemeinsame Abschnitt in allen späteren Zeitwerten enthalten ist. Die [Aufteilung bei 0xe7a8](solo_tx_return_gap.md) und die direkten Rückkehrstellen werden erneut am Programm geprüft.

Bei einer Heizprobe gelten die [beiden Alternativen für Timer3](solo_tx_heat_shared.md). Ohne Synchronisierung im COMPB bleibt der volle Vordergrundaufwand. Mit Synchronisierung gilt der volle COMPB-Aufwand und die eingeschränkte Kontinuität im Vordergrund. Für den zeitlichen Vergleich darf ein bereits begonnener COMPB auslaufen. Auch mit der gesamten gesperrten Probe bleibt `4.096 + 1.567 + 691 = 6.354 < 8.192`. Damit gilt die bisherige Grenze aus Freigabealter und höchstens einem weiteren Timer3-Überlauf.

Für die [Fehlerpfade](solo_tx_fg_terminal.md) und die [Z-Direktfahrt](solo_tx_scan_arm.md) werden jeweils der Weg ohne Übernahme und die möglichen Timer1-Eintritte vor CLI erneut geprüft. Bei den übrigen Pfaden bleiben die vollständigen Kosten je Klasse zulässig. Die Rechnung verlangt weiter reguläre vollständige Timer1-Aufrufe, einschließlich der bei der letzten Auswahl noch laufenden.

## Offene Paare je Zusatzzeit

| s in Takten | Breit | Breit, TX frei | Fahrt | Fahrt, TX frei |
|---:|---:|---:|---:|---:|
| 0 | 409 | 376 | 306 | 279 |
| 320 | 117 | 103 | 57 | 53 |
| 640 | 68 | 63 | 27 | 27 |
| 1.280 | 20 | 10 | 5 | 5 |
| 1.600 | 2 | 0 | 0 | 0 |
| 1.920 | 0 | 0 | 0 | 0 |
| Kleinste vollständig bestandene Zusatzzeit im Prüfer | 1.800 | 1.584 | 1.329 | 1.319 |

Der Prüfer wiederholt jeweils beide Seiten der Grenze auf der vollständigen Ausgangsmenge. Bei einem Takt weniger verbleibt in jeder Spalte genau ein Paar.

| Klasse | TX bis | Timer1 | Vordergrund | Noch offene Phasen |
|---|---:|---|---|---:|
| Breit | 84 | 0xe7f6 | 0xe438 | 10 |
| Breit | 74 | 0xec24 | 0x27812 | 214 |
| Fortgesetzte Fahrt | 84 | 0xe7a8 | 0xe438 | 39 |
| Fortgesetzte Fahrt | 74 | 0xe7a8 | 0xe438 | 29 |

Die Grenzen gelten für die geprüfte Abschätzung. Aus einem offenen Paar folgt kein beobachteter Byteverlust. Die Sender- und Firmwareprogramme bleiben unverändert. `releaseProof=False`.

```sh
python3 -B solo_tx_shared_gap.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
