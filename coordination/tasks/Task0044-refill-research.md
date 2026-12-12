# Task0044 · Nachschubmessung bei kurzen Diagonalen

## Aktueller Einstieg · 2026-12-13

1. **Ziel und Stand.** Die 24 Acht-G1-Verschlechterungen aus der Q7-Diagonalstudie sind reproduziert und für gleichmäßige Ankunft überwiegend auf die Millisekundenrasterung der Nachschubmessung zurückgeführt. Unregelmäßige Ankunft hinterlässt weitere Schwankungen. Der isolierte Forschungsauftrag ist abgeschlossen.
2. **Referenz.** [PR #265](https://github.com/Nibbels/Repetier-Firmware/pull/265) und sein integrierter Quellenstand [64c42da1](https://github.com/Nibbels/Repetier-Firmware/commit/64c42da17c0ee4893487846a4f9d5a4b33d03969) liefern die Host-Kontrolle. Der [Q7-Versuch d0848ea8](https://github.com/Nibbels/Repetier-Firmware/commit/d0848ea8ab100b5a573c7e4af0529c5784e03c77) und der [Forschungsauftrag 69ffe6bf](https://github.com/Nibbels/Repetier-Firmware/blob/69ffe6bf/docs/task0044-diagonal.md#optionaler-forschungsauftrag-f%C3%BCr-einen-unabh%C3%A4ngigen-worker) pinnen den Vergleich.
3. **Gesichert.** Der [Host-Reproducer](../../research/task0044-lookahead/diagonal_refill.py) reproduziert die 162 ursprünglichen Q7-Replays bytegleich. Die Gegenproben, 270 neuen Fälle pro Ankunftsprofil und der kleinste gefundene Präfix stehen unten. Die 220 Fälle des ursprünglichen Phasenreplays erfüllen weiterhin beide XY-Spreizungsprüfungen.
4. **Übergabe.** Task0044 kann die Zeitmessung und die Reaktion auf unregelmäßige Ankunft im allgemeinen Streckenmodell neu bewerten. Für eine Firmware-Entscheidung braucht 0032/0039 die gemessenen Kosten einer tatsächlichen Zeitquelle, die gekoppelte E-/DMS-Qualifikation und die bereits offenen Brems- und Schnittnachweise auf dem Zielstand.

## Isolierter Vergleich

Die 162 Paarungen im alten, an die vorige Aufnahme gekoppelten Nachschubmodell ergeben wieder 24 Verschlechterungen der Acht-G1-Spanne, je zwölf bei 1,85 und 2,60 ms. Die Spanne steigt dabei um 0,232 bis 0,894 Prozentpunkte, während die Bewegungszeit in diesen 24 Fällen um 16,3 bis 40,8 % sinkt. XY-Endlagen und signierte E-Schrittbilanzen stimmen in allen Läufen.

In den Gegenproben hat jeder dekodierte G1 einen festen Sollzeitpunkt. Der tatsächliche Aufnahmezeitpunkt darf sich bei voller Queue nach hinten verschieben. Die 20 Startbefehle liegen bei t = 0. Die Zahl der vorzeitig leeren Queues, die E-Rückpulse in den mittleren 60 % der Bahn und der signierte E-Nettoweg werden getrennt aufgezeichnet.

Alle Änderungen beziehen sich auf das Q7-Hostmodell mit milder Füllstandskorrektur (`gentle`). `precise` ändert ausschließlich den Nenner der Rate auf simulierte 16-MHz-Takte. Die Startpaketbehandlung, die 4-ms-Grenze der Stichprobe, die 8-ms-Kontinuitätsgrenze, der 1/4-Filter und die Verlangsamung bis fünf belegte Slots bleiben dabei die gleichen.

| Einzeländerung bei festen Sollankünften | Acht-G1-Spanne in den ursprünglichen 24 Fällen, kleiner / gleich / größer | Größte Verschlechterung gegenüber `gentle` in der gesamten 162er-Matrix |
|---|---:|---:|
| Nur den Nenner aus exakten Ticks bilden | 24 / 0 / 0 | 0,000 pp |
| Nur die Füllstandskorrektur entfernen | 0 / 16 / 8 | +6,797 pp |
| Nur das Startpaket wieder in die Schätzung einbeziehen | 1 / 0 / 23 | +16,364 pp |
| Exakte Ticks und Füllstandskorrektur entfernen | 19 / 0 / 5 | +6,111 pp |

Beim exakten Nenner sinkt die Spanne in den 24 Fällen um 0,485 bis 0,831 pp. Die Bewegungszeit steigt gegenüber `gentle` um 0,274 bis 0,401 %. Zwölf Fälle liegen danach auch unter der PR-265-Spanne. Bei unveränderten Sollankünften ändern Verschiebungen des Millisekundenrasters um 250, 500 oder 750 µs jeweils 81 der 162 `gentle`-Ergebniszeilen. Die CSV für `precise` bleibt für alle drei Phasen bytegleich. Das trennt die Empfindlichkeit gegenüber dem Zeitraster von echter zeitlicher Variation der Ankünfte in dieser Matrix.

## Neue Abstände und gestörte Ankünfte

Pro Ankunftsprofil wurden die 162 ursprünglichen und 270 weitere Fälle gemessen. Die neuen Fälle kombinieren 1,450, 1,675, 2,000, 2,225, 2,400, 2,800, 3,200, 3,550, 4,200 und 5,000 ms mit 0,5, 2 und 4 µm Startversatz, drei Geometrien und L20/L32/L40. `jitter` variiert die Abstände abwechselnd um ±250 µs und mittelt sich über je acht aufeinanderfolgende Abstände aus. `irregular` nutzt eine feste pseudozufällige Folge innerhalb ±250 µs. `burst` setzt alle 23 Befehle einmal +900 µs und dreimal −300 µs.

Als zusätzlicher Versuch verwendet `precise-filter` denselben exakten Nenner mit 1/8 statt 1/4 Korrektur pro Stichprobe.

| Matrix / Ankunft | Fälle | `precise` kleiner / gleich / größer gegen `gentle` | `precise-filter` kleiner / gleich / größer gegen `gentle` | Größer als PR #265, `precise` / `precise-filter` |
|---|---:|---:|---:|---:|
| Original / fest | 162 | 81 / 81 / 0 | 96 / 54 / 12 | 12 / 0 |
| Original / alternierend | 162 | 81 / 81 / 0 | 100 / 54 / 8 | 12 / 0 |
| Original / unregelmäßig | 162 | 83 / 54 / 25 | 107 / 54 / 1 | 39 / 28 |
| Original / Bursts | 162 | 74 / 56 / 32 | 100 / 54 / 8 | 24 / 18 |
| Neue Fälle / fest | 270 | 189 / 81 / 0 | 228 / 27 / 15 | 42 / 18 |
| Neue Fälle / alternierend | 270 | 189 / 81 / 0 | 228 / 27 / 15 | 42 / 18 |
| Neue Fälle / unregelmäßig | 270 | 233 / 27 / 10 | 243 / 27 / 0 | 116 / 71 |
| Neue Fälle / Bursts | 270 | 181 / 27 / 62 | 202 / 27 / 41 | 72 / 40 |

Die beiden exakten Varianten ergeben in allen acht Gruppen null vorzeitige Queue-Leerläufe und null Rückpulse in der Bahnmitte. Der E-Nettoweg gleicht je Fall der PR-265-Kontrolle. Die E-Rückpulszahlen der beiden Varianten gleichen jeweils denen von `gentle`, einschließlich der drei bekannten zusätzlichen Rückpulse gegenüber PR #265 nach Bewegungsende bei 3,80 ms, +3 µm und L20 im festen Originalprofil. Die übrigen E-Rückpulse sind gesondert vom Nettoweg und von der Bahnmitte zu beurteilen.

Die langsamere Filterung verbessert alle 24 Ausgangsfälle gegenüber `gentle` auch bei unregelmäßiger Ankunft und Bursts. Gegen PR #265 bleiben in den gestörten und den neuen Fällen Unterschiede. Der 1/8-Wert bleibt ein Forschungsparameter. Bei der Übertragung sind Regeltransienten bei echten Lieferlücken sowie der vorhandene Füllstandsschutz und der Stopp unter endlichem Nachschub mitzubeurteilen.

## Reproduzierbarer Gegenfall

Der erste betroffene Null-basierte Fall 12 fährt eine exakte 45°-Diagonale aus 50-µm-G1 mit +1 µm Y-Startversatz, Advance L20 und 0,375 E-Schritt Übertrag. Nach dem Startpaket kommt alle 1,85 ms ein G1. Beide Q7-Arme nehmen hier jeden G1 am festen Sollzeitpunkt auf. Im vollen 500-G1-Fall beträgt die relative Spanne **0,519 % / 1,007 % / 0,240 %** für PR #265 / `gentle` / `precise`.

Die erste Stichprobe liegt bei Tick 236.800 (14,800 ms) nach G1 28 und umfasst 5.984 Q7-Einheiten bei 26 belegten Slots. Die Millisekundendifferenz ist 14 ms, daraus folgen 3.339 virtuelle Schritte/s. Derselbe Zähler geteilt durch 14,800 ms ergibt 3.158 Schritte/s. Die nächste Stichprobe liegt bei Tick 473.600, mit 15 ms Rasterdifferenz statt 14,800 ms und 3.120 statt 3.162 Schritte/s. Damit wechselt das Vorzeichen des Messfehlers bereits bei identischen Ankünften.

Unter den getesteten Präfixlängen 29–500 desselben Falls ist **95 G1** der kürzeste Präfix, in dessen jeweils mittleren 60 % `gentle` eine größere Spanne als beide Vergleichsarme liefert. Die Stichprobe wirkt frühestens ab G1 29. Der kürzeste Präfix, in dem `precise` zugleich unter PR #265 fällt, hat **273 G1**. Die Lage des Auswerteintervalls hängt von der Präfixlänge ab.

| Präfix | PR #265 | `gentle` | `precise` |
|---|---:|---:|---:|
| 95 G1 | 0,094 % | 6,486 % | 6,464 % |
| 273 G1 | 0,480 % | 1,230 % | 0,274 % |

Im 95-G1-Präfix liegt das schnellste `gentle`-Fenster über G1 20–27 zwischen Tick 831.589 und 1.037.681. Seine XY-Schrittpaare sind (6,6), (5,5), (5,5), (6,6), (5,5), (5,6), (6,5), (5,5). Die Queue enthält bei den zugehörigen Timer1-Diensten 29–30 Slots. Das langsamste Fenster liegt über G1 61–68, zwischen Tick 1.980.567 und 2.215.494, bei 27 Slots. Seine Schrittpaare sind (5,6), (6,5), (5,5), (6,6), (5,5), (5,6), (6,5), (5,5). Im exakten Arm dauert das schnelle Fenster bis Tick 1.039.663, seine Queue enthält 28–30 Slots. Das langsamste Fenster verschiebt sich auf G1 55–62 bei 29 Slots und Tick 1.839.633–2.076.714. Alle Zeiten sind seit Replaystart und die Füllstände gelten vor dem jeweiligen Timer1-Dienst.

| 95 G1 | Letzte XY-Flanke (Tick) | E-Rückpulse nach XY-Ende (Timer0-Tick) |
|---|---:|---|
| PR #265 | 4.974.889 | 4.977.600, 4.980.224, 4.982.848 |
| `gentle` | 3.309.130 | 3.311.872, 3.314.496 |
| `precise` | 3.354.630 | 3.357.376, 3.360.000 |

## Reproduktion und Nachweisgrenze

- [diagonal_refill.py](../../research/task0044-lookahead/diagonal_refill.py) nimmt `stock`, `gentle`, `precise`, `unbiased`, `include-batch`, `precise-unbiased` und `precise-filter`. Die ursprüngliche Zeitbasis ist `--arrival legacy`, neue Abstände verwenden `--holdout`, der Phasenvergleich `--clock-phase-us`.
- `--trace 12` gibt Aufnahme, Soll- und Istzeit, Timer1-XY-Flanken und Timer0-Rückpulse auf stderr aus. `--case-id 12 --prefix-range 29 500` erzeugt die Präfixmatrix. `--trace 12 --prefix-range 95 95` erzeugt den kurzen Ereignisnachweis. Die genaue Spur der Nachschubstichprobe gehört zur Q7-Überlagerung.
- Die CSV enthält die Fensterextrema in nm/s. Die relative Spanne ist (Maximum − Minimum) / (Maximum + Minimum). Verifiziert mit Python 3.12.16 und g++ 14.2.0, mit Assertions und physischen XY-/E-Flankenbilanzen des bestehenden Host-Fixtures.
- Gemessen sind simulierte Timerintervalle auf den festgelegten 5/6-Schritt-Diagonalen bei idealem Timerdienst und bereits dekodierten G1. UART, reale ISR-Last, Mechanik, Filament, DMS und die AVR-Kosten einer feineren Uhr liegen außerhalb dieses Nachweises.
