# Task0044 · Hauptachswechsel, Advance und Nachschub

## Zwei Effekte am Übergang

Wie oft ändert sich der ganzzahlige Vorhalt bei einem Wechsel der Taktachse? Wie viel der Geschwindigkeitsänderung bleibt bei feinerer Messung des Nachschubs? Die getrennten Gegenproben verwenden den [integrierten Planer](https://github.com/Nibbels/Repetier-Firmware/commit/64c42da17c0ee4893487846a4f9d5a4b33d03969) als Kontrolle. Der [Q7-Versuch](task0044-diagonal.md#weshalb-eine-streckenkorrektur-hilft) bleibt auf die untersuchten Diagonalen begrenzt. Die [gemeinsame XY-Kalibrierung in PR 267](https://github.com/Nibbels/Repetier-Firmware/pull/267) ist davon unabhängig.

### Eine Taktachse und zwei Weganteile

Für reine XY-Wege mit gemeinsamer Auflösung S und n = max(|x|, |y|) > 0 dauert ein Primärschritt bei Bahngeschwindigkeit v idealerweise √(x²+y²)/(S n v). x und y zählen hier Schritte. X und Y bleiben getrennte Motoren. Der Bresenham-Schrittgeber verteilt weiterhin beide über n Takte.

| Betrag der Schritte | Takte | Strecke pro Takt in Motorteilungen |
|---|---:|---:|
| 5 × 6 oder 6 × 5 | 6 | √61/6 ≈ 1,30171 |
| 5 × 5 oder 6 × 6 | 5 oder 6 | √2 ≈ 1,41421 |

Ein reiner Tausch erhält die Norm und den größten Betrag. Die wechselnden Geschwindigkeitsanteile der Achsen unterliegen weiterhin dem Jerk-Limit. Beim Wechsel zur Gleichverteilung wächst dagegen die Strecke pro Takt um 8,64 %. 139/128 nähert dieses Verhältnis an. S kürzt sich heraus. Eine andere Auflösung kann andere ganzzahlige Schrittpaare erzeugen. Das Verhältnis ist an diese Paare gebunden.

### Wie viel Vorhalt bleibt stehen?

[StepExecutor](../Repetier/StepExecutor.cpp) übernimmt bei kontinuierlichem Anschluss die erreichte Eintrittsrate. Beim Eintritt und im Lauf bildet er Rate × Advance-Koeffizient des Zuges. [ExtrusionOutput](../Repetier/ExtrusionOutput.h) berücksichtigt beim Abbau auch Bruchteil und offene E-Anforderung. Nur die Differenz zum bereits gehaltenen ganzzahligen Vorhalt geht in den Auftrag an den E-Timer. Ein späterer Basisschritt kann ihn noch ausgleichen. Beim endgültigen Auslauf wird der Vorhalt freigegeben.

[39 Hostläufe](../research/task0044-lookahead/advance_joins.py) mit je 1.000 G1, 0,05 mm, 0,002 mm E, 60 mm/s Vorgabe, Start ohne E-Rest, idealem Timerdienst und Nachschub ohne Leitungslimit. Die [Messstelle](../research/task0044-lookahead/trace_replay.inc) vergleicht den Vorhalt vor und nach dem Timer1-Aufruf, der einen Slot mit bewegtem Anschluss beendet. Sie zählt Nettoänderungen je Aufruf. Innerhalb eines Slots wiederholte G1 zählen nicht als eigener Anschluss. Die E-Pulsbilanz umfasst den abschließenden Ausgleich.

| Pfad | L | Gehalten positiv / bewegte Anschlüsse | Wechsel der Taktachse | Davon mit Vorhaltänderung | E vor / zurück |
|---|---:|---:|---:|---:|---:|
| X | 20 | 990 / 993 | 0 | 0 | 515 / 3 |
| 45°, gleicher Start X und Y | 20 | 976 / 994 | 0 | 0 | 514 / 2 |
| 45°, Y +1 µm | 20 | 990 / 997 | 306 | 0 | 514 / 2 |
| 45°, Y +1 µm | 24 | 992 / 997 | 306 | 0 | 515 / 3 |
| 45°, Y +1 µm | 28 | 606 / 997 | 306 | 153 | 517 / 5 |
| 45°, Y +1 µm | 32 | 986 / 997 | 306 | 0 | 516 / 4 |
| 45°, Y +1 µm | 40 | 604 / 997 | 306 | 153 | 525 / 13 |
| 45°, gleicher Start X und Y | 40 | 590 / 994 | 0 | 0 | 540 / 28 |

Von den 306 Wechseln sind 153 reine Spiegelungen. Bei keiner dieser Spiegelungen änderte sich der ganzzahlige Vorhalt über den Aufruf, für L0, L20, L24 bis L32, L35 und L40. Die übrigen 153 Wechsel grenzen an Gleichverteilung. Bei L28, L35 und L40 änderte er sich bei allen 153. Schon ohne Achswechsel können Vorhalt und Pulszahl schwanken. Die Steuerung zählt bei L28 mit Versatz 860 Nettoänderungen über alle Timer1-Aufrufe und nur fünf ausgegebene Rückpulse. Jeder Lauf endet bei netto 512 E-Schritten. Diese Messung sagt nichts über den optimalen Materialwert aus.

Die vollständigen Tabellen sind gleich für die Kontrolle, Main 313c8001 und den XY-Zweig 5cf066d9. Für den letzten Vergleich verwendet die Messumgebung dessen gemeinsamen Werkswertnamen. Bei Übernahme des Beobachters die dortige Ersetzung der beiden früheren Makros behalten.

## Nachschub auf dem Zeitraster des Druckers

Der [Worker-Bericht](../coordination/tasks/Task0044-refill-research.md) isoliert 24 Fälle mit idealen Millisekunden. Der [Folgeversuch](../research/task0044-lookahead/diagonal_clock.py) bildet zusätzlich die realen 1.024-µs-Überläufe und den Bruchteil von [AvrClock](../Repetier/AvrClock.cpp) bei sofortiger Bedienung ab. Das Modell hat bei Start 27 ms plus die gewählte Phase. Nur die beiden Zeitabfragen der Nachschubregelung werden ersetzt.

- **stock** übernimmt den integrierten Planer mit demselben Uhrenmodell.
- **ms** nutzt Q7 und die mildere Regel des ersten Versuchs mit gefilterter Rate und Korrektur um ein Viertel.
- **window** misst nur den Nenner über acht Intervalle in 4-µs-Einheiten. Die 4- und 8-ms-Entscheidungen bleiben auf der groben Uhr. Für höchstens 32.768 Q7-Einheiten gilt Rate = Einheiten × 15.625 / (8 × Zähldifferenz). Das Produkt passt in 32 Bit. Die Messung prüft die Rechnung und die modulo 16 Bit gemessene Differenz gegen eine breite Referenz. Die Sättigung auf 31.250 erfolgt vor der Verengung.
- **filtered** verringert zusätzlich den Korrekturanteil von 1/4 auf 1/8.

### Fälle mit größerer Acht-G1-Spanne als stock

Jede Zeile enthält die Zahl der schlechteren Fälle aus 162 ursprünglichen und 270 zusätzlichen Folgen. Gemessen wird (Maximum − Minimum) / (Maximum + Minimum) über gleitende Fenster in den mittleren 60 % der Bahn. Jede Zeile verwendet dieselben geplanten Ankunftszeiten und dieselbe Phase für alle vier Varianten.

| Ankunft, Phase 0 | ms | window | filtered |
|---|---:|---:|---:|
| fest | 32 / 81 | 12 / 42 | 0 / 18 |
| alternierend | 32 / 81 | 12 / 42 | 0 / 18 |
| unregelmäßig | 51 / 135 | 39 / 117 | 28 / 71 |
| gruppiert | 42 / 101 | 24 / 72 | 18 / 40 |

Bei fester Ankunft und Startphasen 0, 256, 512 und 768 µs liegt ms in 32, 27, 33 und 27 der ursprünglichen Fälle über stock. Für filtered bleiben es jeweils 0 von 162 und 18 von 270. Die Filterung kann gegenüber ms auch schaden, beispielsweise in 9 von 162 Fällen mit fester Ankunft und Phase 0.

Je Variante 3.024 vollständige Folgen. Die drei Q7-Varianten zeigen keine vorzeitige Leerfahrt und keine E-Rückpulse in der Bahnmitte. Der Netto-E-Weg bleibt gleich. Zwischen den drei Q7-Varianten sind die Rückpulszahlen je Fall gleich. Gegen stock bleiben z. B. bei fester Ankunft und Phase 0 in 3 + 11 Fällen mehr Rückpulse. Allein eine bessere Uhr löst diese Aufgabe nicht.

### Kurze Folge abgrenzen

Fall 12, 45°, Y +1 µm, L20, 0,375 E-Schritt Startrest, 20 G1 im Startpaket, danach 1,85 ms Abstand. Die ersten acht Intervalle dauern 14,8 ms. In den 472 Präfixen von 29 bis 500 G1 liegt ms erstmals bei 95 über stock und window gleichzeitig.

| G1 | stock | ms | window | filtered |
|---:|---:|---:|---:|---:|
| 95 | 0,094 % | 6,665 % | 6,464 % | 6,483 % |
| 273 | 0,480 % | 1,170 % | 0,274 % | 0,213 % |
| 500 | 0,519 % | 1,593 % | 0,240 % | 0,113 % |

Bei 95 G1 enthält der Auswertebereich die Befehle 20–76. Das schnellste Fenster von filtered liegt bei G1 20–27 mit 30,720 mm/s vor der ersten Stichprobe nach G1 28. Das langsamste liegt bei G1 55–62 mit 26,979 mm/s. Beschränkt man die Diagnose auf die Fenster ab G1 29 bis 76, bleiben 0,379 %. Der volle Gegenfall bleibt Bestandteil der Bewertung. Stock liegt über G1 20–76 bei nur 15,657 bis 15,686 mm/s. Die Geschwindigkeit und den Übergang in die Regelung getrennt prüfen.

### Kosten der Zeitabfrage

[AVR-Replay](../research/task0044-lookahead/clock_cost.py) der gelinkten Funktionen im lokalen RF1000-, RF2000-, RF2000v2- und X44-Build mit Produktionsbaum e615e7f6 aus PR 267. Gleiche Takte auf allen vier Boards, jeweils drei Registerzustände einschließlich Überlauf des Rückgabewertes. Statische Registervorgaben ohne IRQ-Laufzeit. Vom Funktionseintritt bis einschließlich RET samt internen Aufrufen. Die Sperrzeit zählt ab Ende CLI bis einschließlich SREG-Wiederherstellung.

| Funktion | Takte | Gesperrt |
|---|---:|---:|
| millis | 16 | 9 |
| micros ohne anstehenden Überlauf | 96 | 17 |
| micros mit anstehendem Überlauf | 101 | 21 |

Die Wiederholung mit dem heruntergeladenen [kanonischen Archiv aus Lauf 2846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49041157856) für den Test-Merge 03aae74112da0960b5905ca6fd04215e5ad62a34 ergibt auf allen vier Boards exakt die gleichen Werte. [PR 267](https://github.com/Nibbels/Repetier-Firmware/pull/267) enthält beide Archivprüfsummen und den unabhängigen Binärvergleich.

Bei fortlaufenden Fenstern wäre eine zusätzliche Abfrage je acht G1 nötig, dazu eine beim Fensterstart. Die bisherige Millisekundenabfrage bleibt erhalten. Der Modellversuch nimmt gleichzeitige Abfragen an. Vor einer Umsetzung sind die Kosten des Aufrufers, der Division und der Fensterwechsel sowie unterbrochene Zeitabfragen und das tatsächliche Verhalten unter Last am gemeinsamen Bild zu prüfen. Der [Registertest](../tests/task0043-clock-enclosure.py) deckt Rechen- und Überlauffälle ab. Er garantiert keine rechtzeitige IRQ-Bedienung.

### Reproduktion

Die Skripte verwenden Python mit Assertions und die bestehende Host-Umgebung. Für jede der vier Varianten liefert diagonal_clock.py eine CSV pro Ankunftsprofil über die Option `--arrival` (absolute, jitter, irregular, burst). Die Dateinamen bestehen aus Profil, Bindestrich, Variante und Endung .csv. Dazu kommen die drei Profile phase256, phase512 und phase768 mit `--phase-us` und fester Ankunft sowie prefix mit `--prefixes`. Die Option `--compare` erwartet den Ordner mit diesen 32 Dateien. `--trace-prefix` mit Länge 95 protokolliert die Einzelereignisse von Fall 12. Der AVR-Replay liest das kanonische Buildarchiv. Keine Änderung der Produktionsquellen oder der Standardtests, keine Gerätefreigabe.
