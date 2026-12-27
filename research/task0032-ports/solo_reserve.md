# 0032 H1/F · Welche Startreserve verträgt der Nachschub?

**Entscheidung zu #2995** — Keine der vier Varianten übernehmen. Alle beseitigen die Vorschubumkehr in der untersuchten Rechenfunktion. Alle erzeugen in einzelnen Fahrten zusätzliche Leerläufe. Die vier bisherigen Anker allein würden die letzte Variante durchlassen, wenn man nur E-Rückpulse, Leerläufe und innere Nullraten zählt. Ein Wechsel von F3600 auf F5880 im 80-ms-Fall deckt ihren Rückfall auf.

## Was die Randbedingungen erzwingen

Bei der Betrachtung einer einzelnen Bewegung sind t die nominell angeforderte Dauer in CPU-Takten, T = 250.000 Takte = 15,625 ms, q die Zahl belegter Plätze und P die Dauer vor Schrittquantisierung und Nachschubdeckel. Die Varianten betreffen gewöhnliche Hostbewegungen mit X oder Y als Hauptachse, ohne Z, mit 2 bis 64 Primärschritten bei q = 0 oder 1. Die übrigen Zeitpfade bleiben bestehen.

1. **Ungedehnte langsame Bewegungen.** P soll mit t nicht abnehmen und bei mehr belegten Plätzen nicht wachsen. Bleibt P für t ≥ T gleich t und wird q = 2 beibehalten, folgt für jedes t < T die Kette T = P₂(t) ≤ P₁(t) ≤ P₀(t) ≤ P₀(T) = T. Damit ist `threshold` mit P = max(t,T) die einzige Lösung in dieser Klasse. Beim 98-mm/s-Anker mit unveränderter Nachschubschätzung wächst die größte X-Lücke von 48.338 auf 165.338 Takte. Ein vorzeitiger Leerlauf kommt hinzu.
2. **Volle Reserve für schnelle Bewegungen.** Unterhalb T hat die [bisherige Zeitfunktion](solo_pacing.md) bei q = 0 die Form 3T − 2t und bei q = 1 die Form 1,5T − 0,5t. Auf dem gesamten positiven Rechenbereich ist P = max(t,3T/(q+1)) die kleinste in t nicht fallende Funktion, die die alte Dauer nie unterschreitet. Dafür genügt der Grenzwert bei t gegen null. Mit `full` kosten an der Schwelle T bereits die ersten beiden Segmente jeweils 46,875 bzw. 23,4375 ms statt 15,625 ms. Der Grenzwert ist ein Rechenmodell. Ein mechanischer Antrieb erreicht t = 0 nicht.
3. **Zeitpunkt der Schätzung.** `full_seed` ergänzt bei q = 2 die Auswertung eines ersten einzelnen Intervalls, wenn es in der Millisekundenuhr länger als T ist, also 16 bis 125 ms. Wie bei q = 1 kann ein nicht begrenzender Wert das Messfenster ohne Veröffentlichung einer Rate neu starten. `relaxed_seed` benutzt dieselbe Messregel und prüft als Empfindlichkeitsversuch eine um 1/16 verringerte Zeitreserve. Ganzzahlig ergeben sich 703.125 und 351.562 Takte. Der Abschlag ist keine Toleranzvorgabe.

## Warum der erste Messwert zählt

Jede Fahrt beginnt mit leerer Queue und besteht aus 96 Zeilen. Zeitangaben messen den Abstand ab der vorherigen Veröffentlichung. Die Zusatzpause folgt jeweils nach dem angegebenen Block. Die Rechenzeit der Hostdiagnose fließt nicht in diese Uhr ein.

| Schritte und F | Abstand, Block, Zusatzpause | Vergleich | E rückwärts | Leerläufe | Innere Nullraten |
|---|---|---|---:|---:|---:|
| 16, F3600 | 4 ms, 2, 64 ms | Referenz → threshold | 0 → 16 | 0 → 5 | 6 → 12 |
| 30, F5880 | 12 ms, 16, 64 ms | Referenz → threshold | 28 → 43 | 0 → 1 | 7 → 9 |
| 38, F600 | 20 ms, 8, 150 ms | Referenz → full → full_seed | 23 → 75 → 17 | 1 → 5 → 1 | 9 → 34 → 7 |
| 16, F600 | 20 ms, 4, 150 ms | Referenz → full_seed | 2 → 2 | 3 → 14 | 21 → 72 |
| 16, F5880 | 4 ms, 2, 80 ms | Referenz → relaxed_seed | 0 → 12 | 1 → 5 | 5 → 13 |

Bei 38 Schritten startet `full` mit 810 statt 1.523 Schritten/s. Die erste positive Schätzung liegt schon beim achten Aufruf von `recordSupply` vor der langen Pause. Aus 228 Schritten in 120 ms folgen 1.900 Schritte/s. `full_seed` beginnt das Messfenster später neu. Die erste positive Schätzung fällt auf Aufruf zehn mit 228 Schritten in 270 ms, also 844 Schritten/s. Bei 16 Schritten und 20 ms Grundabstand setzt dieselbe Zusatzregel bereits bei Aufruf drei eine Rate von 800 Schritten/s. Der starke Rückfall bei diesem Muster schließt die Regel aus.

Beim letzten Tabellenfall sieht `recordSupply` im dritten Aufruf in der Referenz null und bei `relaxed_seed` vier belegte Plätze. In der Referenz ergeben 16 Schritte in 84 ms sofort 190 Schritte/s. Die Variante erreicht ihren ersten positiven Wert bei Aufruf zehn mit 128 Schritten in 352 ms, also 363 Schritten/s. Die größte X-Lücke wächst von 273.636 auf 1.080.629 Takte. Umgekehrt dauert bei F3600 mit gleicher Zulieferung die Bewegung mit `full_seed` trotz weniger Leerläufen 100.256.299 statt 77.587.914 Takte (+29,22 %).

## Umfang und Kosten im Hostmodell

Im [Raster](pace_study.py) werden gleiche Stimuli ohne Zusatzpause nur einmal gezählt. Daneben wird für sechs Anker nur der Abstand zwischen der ersten und zweiten Veröffentlichung variiert. Je Anker liegen 17 Werte um den normalen Abstand und 17 weitere um 16 ms, jeweils ±1 ms in 125-µs-Schritten. Spätere Abstände bleiben unverändert. Die 204 Startfälle enthalten die sechs unveränderten Kontrollen und werden separat ausgewiesen.

| Regel | Mehr / weniger Leerläufe in 936 Fällen | Mehr innere Nullraten | Mehr E-Rückpulse | Längere Bewegung | Größtes Zeitplus | Mehr / weniger Leerläufe in 204 Startfällen |
|---|---:|---:|---:|---:|---:|---:|
| threshold | 170 / 28 | 323 | 538 | 263 | 19,88 % | 108 / 25 |
| full | 41 / 171 | 116 | 126 | 631 | 30,86 % | 34 / 36 |
| full_seed | 52 / 162 | 129 | 107 | 572 | 30,86 % | 25 / 28 |
| relaxed_seed | 18 / 102 | 72 | 45 | 561 | 31,39 % | 27 / 6 |

Die X- und Netto-E-Bilanzen stimmen jeweils mit der Referenz überein. Im gemischten Zweitool-Kontrollprofil `blocks` überschreitet `threshold` mit 32 E-Rückpulsen und 673.338 Takten X-Lücke die Grenzen 28 und 404.000. Die drei anderen Varianten überschreiten mit 30 Rückpulsen und fünf inneren Nullraten die Grenzen 28 und vier. Beide Varianten mit voller Reserve überschreiten zudem die Bewegungszeit bei `blocks` und die Grenzen für X-Lücke und Bewegungszeit bei `alternating`. Die Kontrollgrenzen werden nur auf ihr ursprüngliches Profil angewandt. Die separat ausgeführte Solo-Projektion hat andere Kalibrierung und Ruckgrenzen.

## Vorschub und Quantisierung

Der [Rechentest](solo_reserve.inc) prüft 2 bis 64 Primärschritte und ganzzahlige F von 1 bis 9.000 bei M220 = 100 %, jeweils reine X- und 45°-XY-Bewegung ohne aktiven Nachschubdeckel. Bei gleichem Weg sinkt die angeforderte Zeit mit steigendem Vorschub. Das Maximum mit einer konstanten Untergrenze erhält diese Ordnung auch zwischen den ganzzahligen F. Die vorbereitete Rate ist wegen der Quantisierung stufig. Getestet werden die unmittelbaren binary32-Nachbarn der Dauergrenzen und der zugehörigen ungerundeten Geschwindigkeiten.

Bei allen untersuchten Schrittlängen steigt oder hält die Rate mit wachsendem F. Dasselbe gilt bei festem F für benachbarte q von 0 bis 9. Der unveränderte Wechsel zur oberen Wurzelnäherung bei q = 10 senkt gegenüber q = 9 die Rate in 11.250 X- und 16.461 Diagonalfällen um höchstens zwei Schritte/s. Das ist vom Unterschied zur alten Startregel zu trennen.

| Reine X-Bewegung | Größte Zunahme gegenüber Referenz q0 / q1 | Größte Abnahme q0 / q1 | Größtes positives Quantisierungsplus q0 / q1 |
|---|---:|---:|---:|
| threshold | 204,762 % / 50,588 % | 0 / 0 | 0,023615 % / 0,023615 % |
| full und full_seed | 0 / 0 | 66,875 % / 33,438 % | 0,006850 % / 0,014593 % |
| relaxed_seed | 7,143 % / 7,059 % | 64,688 % / 29,063 % | 0,006852 % / 0,014599 % |

Das Quantisierungsplus ist hier nach oben gerundet und bezieht sich auf 16.000.000·N/P vor der Ganzzahlumrechnung. Die anderen Spalten vergleichen ganzzahlige Raten. Es wird keine Ausnahmeregel für Achslimits, Bremsung oder Dienstzeiten abgeleitet.

## Wiederholen

[solo_reserve.py](solo_reserve.py) benutzt [solo_pacing.py](solo_pacing.py) für den Abgleich von Quellbaum und Arduino-Archiv #2995, die unveränderten Stimuli und die E-Restprüfung. Erforderlich sind Python ab 3.11 und GNU C++ mit UBSan. Beide Quellbäume bleiben unverändert.

```sh
python3 -B solo_reserve.py /pfad/zum/checkout-1b16d032 /pfad/zu/2995.zip --full
```

Ohne Option läuft die Rechenprobe. `--host` prüft die sechs Anker und drei Mischprofile in beiden Konfigurationen. `--full` erweitert den Solo-Anteil auf 936 Rasterfälle, 204 Startfälle und die drei Mischprofile. Das ergibt mit der Zweitool-Kontrolle 5.760 Hostfahrten für die fünf Regeln einschließlich Referenz. `window` zeigt nach den fünf Eingabewerten die Belegung beim dritten Aufruf und für die erste positive Schätzung Aufrufnummer, Belegung, Intervallzahl, Millisekunden, Schritte und Rate. Die Summenzeilen zeigen die Anzahl gestiegener und gesunkener Werte, die Summe der Differenzen sowie ein Beispiel mit größtem absolutem Anstieg. Die Assertions sichern die Gegenbeispiele. Der Test belegt weder AVR-Laufzeit noch UART- oder Interruptreserve. Keine der Varianten wurde in die Firmware eingebaut.
