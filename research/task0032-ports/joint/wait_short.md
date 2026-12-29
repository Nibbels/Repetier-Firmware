# X44 · Kürzere Rückwege vor Kraftmessung und weiteren Vordergrundstellen

Bei TX bis 84 genügt für **alle 67 betrachteten Paare bei Fahrt und
alle 81 im breiten Modell** ein Abstand von 1.080 Takten bis zur
ersten zulässigen COMPA-Auswahl (A). Die nächste Timer1-Auswahl (T)
braucht keine zusätzliche Schranke. Maßgeblich ist in beiden Modellen
`0xe7f6 × 0x93aa`. Bei TX bis 74 sinkt der Abstand auf 1.070 Takte.

Vorausgesetzt sind die [reguläre Prüfung](progress.md) auf Arduino
#2995 und die folgenden kürzeren Rückwege. Die Aussage endet an der
ersten RX-Lücke. Für die [Heizfreigabe und die beiden Widerrufe](wait_grant.md)
sowie die [sechs breiten Fehlerpaare](wait_fault.md) an diesen drei
Timer1-Stellen gelten eigene Grenzen. Auch der Wartezweig bei
`0xec26` bleibt getrennt.

## Welche Rückwege zählen

An `0xe7f6` und `0xe802` entfällt bei `noClock` die Probe der
Z-Korrektur bei `0x31008`. Die spätere Wahl des endgültigen TOP
bleibt erhalten. Bei `settled` stimmen Ziel und ausgeführte Korrektur
beim erreichten Vergleich ab `0x30f66` überein. Das schließt die
Probe ebenfalls aus. Die Bedingung gilt am tatsächlich erreichten
Vergleich. Eine frühere Momentaufnahme allein genügt nicht.

Bei `0x28454` unterscheidet der [Pfadnachweis](later_again.md) den
Aufwärmaufruf mit Rückkehr zu `0x31468` von den übrigen Aufrufern.
Ohne diesen Aufruf reichen dort 281 Takte. Ist er zugelassen,
gilt auch dort die jeweilige Bedingung an die Z-Korrektur.

| Ausgabe | Bedingung | `0xe7f6` | `0xe802` | `0x28454` |
|---|---|---:|---:|---:|
| `prices` | Keine Z-Probe, Aufwärmaufruf ausgeschlossen | 365 | 359 | 281 |
| `warm` | Keine Z-Probe einschließlich Aufwärmaufruf | 365 | 359 | 420 |
| `settled` | Ausgeglichen einschließlich Aufwärmaufruf | 230 | 224 | 285 |
| `settledNoWarm` | Ausgeglichen, Aufwärmaufruf ausgeschlossen | 230 | 224 | 281 |

## Was ohne weitere Timer1-Vorgabe genügt

Alle Wertepaare stehen für TX bis 84 bzw. bis 74. „Direkt“ zählt die
Paare, für die A und T schon ab Takt eins zugelassen sind.

| Bedingung | A ab bei Fahrt | Direkt von 67 | A ab breit | Direkt von 81 |
|---|---:|---:|---:|---:|
| Bisherige Rückwege | 1.335 / 1.325 | 0 / 0 | 1.385 / 1.375 | 0 / 0 |
| `prices` | 1.080 / 1.070 | 51 / 54 | 1.080 / 1.070 | 50 / 54 |
| `warm` | 1.080 / 1.070 | 45 / 50 | 1.080 / 1.070 | 43 / 48 |
| `settled` | 1 / 1 | 67 / 67 | 372 / 362 | 71 / 74 |
| `settledNoWarm` | 1 / 1 | 67 / 67 | 368 / 358 | 72 / 74 |

Für A ab 1.080 bzw. 1.070 darf das letzte geeignete A-RETI bei TX
höchstens 1.241 bzw. 1.251 Takte zurückliegen. Es gelten die
[Bedingungen der autonomen E-Uhr](../advance/spacing.md) bei I = 36
einschließlich erhaltener Programmierung ohne vorzeitigen Neustart.
Alternativ genügen [17 Timer0-Schritte](wait_counter.md) bis zum
Vergleich mit freien Flags und ohne zurückgehaltenen Treffer. Für
die letzten beiden breiten Zeilen genügen sechs. Dort ist
`0x28454 × 0x11684` maßgeblich.

## Kombination beider Fristen

Unter `prices` und mit TX bis 84 genügen für die ganze betrachtete
Paarmenge folgende Eckpunkte. Jeder Punkt bezeichnet die frühesten
Auswahlen (A, T) in CPU-Takten ab TX.

| Modell | Hinreichende Kombinationen |
|---|---|
| Fahrt | (1, 1387), (452, 1348), (777, 1059), (827, 827), (1080, 1) |
| Breit | (452, 1348), (777, 1059), (827, 827), (1080, 1) |

Der [Prüfer](wait_short.py) rechnet für jeden Rückweg mit der
ursprünglichen Phasenmenge des Paares. Gemeinsame Zeitabschläge
von alter und neuer Timer1-Ausführung entfallen in dieser Rechnung.
Die Präfixsuche und alle 210 Reihenfolgen müssen dieselben
Fehlerbereiche liefern. Der Prüfer testet jeden Eckpunkt und seine
unmittelbaren Vorgänger. Er behält pro Paar alle hinreichenden
Alternativen aus bisheriger und neuer Rechnung. Erst danach
bestimmt er, welche Kombination für alle Paare gleichzeitig genügt.

`rows(data,report)` verwendet dieselben geprüften Eingaben und
Rückwege wie [die Heizprüfung](wait_grant.py). Je Modell stehen
die vollständigen Paargrenzen in den vier Tabellen, die gemeinsame
Kurve und die Abstände in `summary`. Die [Tests](wait_short_test.py)
prüfen beidseitige Dominanz, die Grenzen an der Kraftmessung und den
Ausschluss der gesonderten Fälle. In `research/task0032-ports` mit
`python3 -B -m unittest joint.wait_short_test` ausführen.
`conditional=True`, `releaseProof=False`.
