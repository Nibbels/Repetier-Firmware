# 0032 H1 · F5880 mit M220, M221 und DigitFlow auf RF2000-X44

**Auf der [80-mm-Fahrt](solo_group_long.md) trägt die E-Rechnung bei M220 bis 100 % den gesamten M221-Bereich von 33 bis 300 %.** Vorausgesetzt sind reguläre ECMP mit höchstens 419.431 Einheiten in 2⁻²³, die unten erläuterte Energie- und Zeitrechnung und der [E-Dienst](solo_e_density.md). Bei 300 % können 2.688 Grundbuchungen anfallen. Die kleinste angerechnete Zeit pro Buchung beträgt dann abgerundet 7.119 Takte. Benötigt werden einschließlich ECMP knapp 7.000. Die Aussage betrifft die Nachführung des E-Ausgangs an den tatsächlich ausgeführten X-Schritten. Die bestehende Referenz erreicht im Mittelteil bei nominell 98 mm/s nur 58,46 mm/s.

## Nachgewiesene Bereiche

Die Tabellen zeigen jeweils die obere M221-Grenze in Prozent, beginnend bei 33. Auf jeder Zeile darf die Korrektur kleiner ausfallen. Die DigitFlow-Mengenreduktion darf von G1 zu G1 variieren. Alle V2-Fahrten geben F5880 explizit vor. Die Spalten gelten separat für die [kurzen G1](solo_booking.md), die [gemischten G1](solo_block_geometry.md) sowie N15 mit X89,4 E3,2 ab X9,4 E0. Die ersten beiden Folgen haben je 256 G1. Jede Rechnung verwendet die allgemeinen IRQ-Preise B = 6.666 und F = 19.585.

| M220 | Nachweis bei ECMP ≤ 419.431 | Kurz | Gemischt | 80 mm |
|---|---|---:|---:|---:|
| 25–500 % | Nur eigene X-Arbeit | 114 | 114 | 197 |
| 25–100 % | Zeitanker und Energie | 171 | 114 | 300 |
| 25–50 % | Zeitanker und Energie | 285 | 228 | 300 |
| 25 % | Zeitanker und Energie | 300 | 300 | 300 |

| M220 | Nachweis bei ECMP ≤ 8.388.608 | Kurz | Gemischt | 80 mm |
|---|---|---:|---:|---:|
| 25–500 % | Nur eigene X-Arbeit | 57 | offen | 104 |
| 25–100 % | Zeitanker und Energie | 85 | offen | 160 |
| 25–50 % | Zeitanker und Energie | 142 | 114 | 269 |
| 25 % | Zeitanker und Energie | 285 | 228 | 300 |

Bei M220 und M221 bis je 100 % und regulärer ECMP liefert die Ankerrechnung für kurz und gemischt höchstens 34 Schritte Vorhalt und 39 offene Schritte, für die lange Fahrt 21 und 25. Bei M221 bis 300 % auf 80 mm sind es 65 und 71. Jede Familie darf unter den angegebenen Bedingungen fortgesetzt werden. Die Tabellen grenzen ein hinreichendes Verfahren ab. Bei 115 % im gemischten Profil lässt der unbekannte E-Rundungsrest auf einer Siebenerlinie zwei Grundschritte zu. Der konkrete Durchlauf mit neutralem DigitFlow und Anfangsrest null trifft diesen Fall nicht. Bei 198 % auf 80 mm überschreiten dagegen schon die tatsächlich ausgerechneten 1.774 E-Schritte die rein aus X-Eigenarbeit ableitbare Grenze. Beides begründet keine neue Firmwarebeschränkung.

## Wie die Eingänge geprüft werden

Der [Prüfer](solo_e_inputs.py) vergleicht die Quellen mit dem Arduino-Archiv #2995 für 1b16d032, prüft das X44-ELF und berechnet die [Flankenuntergrenzen](solo_booking_scope.md) neu. Die [Hostprobe](solo_e_inputs.inc) verwendet die E-Vorbereitung, Geometriewurzel, Zeitkorrektur und DigitFlow-Klasse des geprüften Programms. Die drei Eingaben ergeben bei neutraler Einstellung dieselben X-Zahlen, E-Buchungen und Vorhaltfaktoren wie die Geometriereferenzen. Geprüft sind 152,38 Schritte/mm in X, 280 in E, Advance 20 ms, absolute V2-Ziele ohne Koordinatenrest oder zusätzliche Achskorrektur, ungestörte Aufnahme und die regulären Bewegungsbedingungen der Dichteprüfung. Die Signale am realen Drucker bleiben ungeprüft.

- M221 wird vor der Umrechnung auf 33 bis 300 % begrenzt. Die 6.816 geprüften Kombinationen des DigitFlow-Profils beginnen bei Faktor eins und erreichen bei Sättigung den eingestellten Mengenfaktor. Die Zwischenrechnung interpoliert ausschließlich nach unten. Daher begrenzt Faktor eins jede positive angeforderte E-Menge w. Für alle zulässigen eingehenden Rundungsreste von −0,5 einschließlich bis 0,5 ausschließlich können höchstens ⌈w⌉ Schritte entstehen. Bei bereits aufgerundetem oder ganzzahligem w ist der neue Teilrest nicht positiv. Sonst kann höchstens ein Schritt hinzukommen. Der Prüfer vergleicht die fortgesetzte Rundung und beide extremen binary32-Reste für alle 268 M221-Werte an jeder Linie. Für den Advance-Faktor berücksichtigt er den Wechsel der Berechnungsbasis bei genau einem angeforderten Schritt. Auch bei maximaler Menge bleibt X Primärachse und bestimmt die Länge.
- Für alle 476 M220-Werte von 25 bis 500 % werden beide Geometriewurzeln und alle verschiedenen Queue-Tiefen des Zeitfilters geprüft. Zusätzliche Achsen- und Nachschubgrenzen können vMax nur verkleinern. Die Umkehr der Geschwindigkeitsantwort bei wenig Nachschub bleibt bestehen. Für die drei Ankerzeilen ergeben sich globale Obergrenzen V von 14.939, 7.469 und 3.733 Schritten/s.
- Bei regulär veröffentlichten, während der Ausführung geschützten Profilen gilt ab Stillstand die gemeinsame Energiegrenze V². Die Q10-Skala ist null oder mindestens 1.024. Das Ziel bleibt damit höchstens V². Die Beschleunigung begrenzt auf das Ziel, `boundedReducedEnergy` auf höchstens das Maximum aus bisheriger Energie und Ziel. Die fortgesetzte Bremsrampe zieht nur den Schrittbetrag ab. Bei ihrem Eintritt ist die Energie gleich der endlichen Bremsgrenze aus Ausstieg plus Schrittbetrag mal Restzahl. Solange ein weiterer Slot bleibt, reicht dies für die Subtraktion. Gitterübergänge und Wiederholungen übernehmen die bisherige Energie. Beim normalen Übergang begrenzt `continuationRate` den Eintritt auf die nächste Nominalrate. Erneute Aktivierung aus Ruhe beginnt bei null. Diese Quellargumentation setzt gültige Bremsgrenzen, unveränderte Profile und reguläre Übergaben voraus.
- Damit sind beide ganzzahligen Wurzeln höchstens V. Auch der Ersatztakt bei zwei Nullraten hat höchstens V als Nenner. Eine wiederverwendete Periode erfüllt dieselbe Grenze. Unter den [Bedingungen für den Timer1-Anker](solo_booking_scope.md) beträgt ein vollständiger innerer X-Abstand auf einer Linie mit E mindestens S = ⌈16.000.000 / V⌉ + 471 + 27, somit 1.570, 2.641 oder 4.785 Takte. Für Linienwechsel zählen null Takte.

## Rechnung über Teilstücke

Für jede aktive Linie mit N X und maximal e Grundschritten wird die kleinste Zeit T je Grundschritt über die Familie gewählt. In der Ankerrechnung gilt T = min((N − 1) S / e). Für jedes Fenster mit k ≥ 1 Buchungen und Dauer t gilt t ≥ (k − 1) T − 3 S. Ganze Zwischenlinien liefern alle N − 1 inneren Abstände. Ein Suffix bis zum Linienende kann wegen des fehlenden Übergangsabstands einen Abstand verlieren. Ein Präfix oder ein internes Stück verliert durch die Bresenham-Abrundung höchstens einen weiteren. Die letzte Buchung liegt vor ihrer X-Flanke, daher entfällt zusätzlich ein Abstand. E-freie Zwischenfahrten dürfen beliebig lang sein.

Bei reiner Eigenarbeit gilt wie in der [Dichteprüfung](solo_e_density.md) T = min(1.024 N / e − 54) und t ≥ (k − 1) T − 2 × 1.024. Für diesen Fall rechnet der Prüfer den Vorhalt sogar mit dem vollen 16-Bit-Geschwindigkeitswort. Mit J als jeweiligem Abzug und ρ als ECMP-Verhältnis muss T > B(1 + ρ) gelten. Ein einmaliger Schritt deckt die Differenz der ECMP-Reste. Aus dem Maximum bei t = F folgt U = ⌊2 + (1 + ρ) (1 + (F + J) / T)⌋. Damit bleiben q zwischen −L und U sowie p zwischen −L und L + U. Zahlen aus der diskreten Dichteprüfung können enger sein. Die Aussagen über gehaltene Einzelschritte, Neuaktivierungen und Entleerung gelten unverändert.

```sh
python3 -B "$R/solo_e_density.py" "$CURRENT" "$ZIP"
python3 -B "$R/solo_e_inputs.py" "$CURRENT" "$ZIP"
```

Die ECMP-Voraussetzung folgt separat aus der aktiven Kompensationsgeometrie. Aussagen zu tatsächlicher Lagetoleranz, Materialfluss, beliebigen G-Codes, Druckfehlern oder Transportfristen sind damit nicht verbunden. `releaseProof=False`.
