# Task0044 · Rechenbudget für 48 kurze Züge

Stand 12. Dezember 2026 · [Versuch e4210d18](https://github.com/Nibbels/Repetier-Firmware/tree/e4210d189b8b87f02c3b82e92f036893def4182e/research/task0044-lookahead) · [Speicherentwurf und frühere Versuche](QUEUE48.md) · [Taskakte](../../coordination/tasks/Task0044.md)

**Entscheidung für den nächsten Versuch.** 48 Zellen behalten. Vierergruppen mit drei geteilten Profilen zuerst unter Nachschublast prüfen. Die Variante mit fünf Profilen ist interessant, falls sich der vorbereitete Eingang ohne eigenen Speicher unterbringen lässt. Geschwindigkeitsquadrate, Bremsgrenzen, Rasterübergaben und Timer bleiben exakt. Die größte offene Frage ist die verfügbare Zeit vom empfangenen G1 bis zur gesicherten Übergabe an den Stepper.

## Was ein Nachfüllen kostet

Ein Zug wird entnommen, der zweite Austritt festgelegt, ein bereits vorbereiteter Zug angehängt und die Spitzengeschwindigkeit des neu festgelegten Zugs gewählt. Die Abfrage nutzt zusammengefasste Abschnitte des Rings. Sie liest am Übergang nur die beiden Maximalraten und die Eckgrenze. Der unveränderte Rest der Queue bleibt stehen.

[AVR-Messprogramm](avr_probe.cpp) und [Auswertung](avr_probe.py) arbeiten auf gelinkten ATmega2560-Testprogrammen. Jede Zeile enthält die letzten 48 von 96 Nachfüllungen, also einen vollen Umlauf nach dem Anlauf. Die Zeiten sind Median / größter beobachteter Wert in CPU-Takten. Jeder Gesamtwert ist die Summe der vier Aufrufe desselben Durchlaufs. Die Angabe 24 bedeutet halb gefüllter Versuchsring. Die heutige 24er-Firmware hat einen anderen Planer.

| Gruppengröße / Profile | X16 mit 24 | X16 mit 48 | 5 Raten mit 48 | 127 Raten, 4 Schritte mit 48 | Über 8.644 Takte |
|---|---:|---:|---:|---:|---:|
| 8 / 6, C++-Quadrat | 3.422 / 4.063 | 3.722 / 4.362 | 3.730 / 4.454 | 7.122 / 9.380 | 10/48 |
| 8 / 6, HAL | 3.351,5 / 3.968 | 3.654,5 / 4.270 | 3.662,5 / 4.362 | 7.067 / 9.292 | 10/48 |
| 8 / 5, HAL | 3.231,5 / 3.859 | 3.450,5 / 4.077 | 3.458,5 / 4.169 | 6.833 / 9.076 | 5/48 |
| 4 / 5, HAL | 2.912 / 3.228 | 3.343,5 / 3.659 | 3.352 / 3.751 | 6.035,5 / 7.195 | 0/48 |
| **4 / 3, HAL** | **2.874 / 3.190** | **3.305,5 / 3.621** | **4.015 / 6.344** | **5.956,5 / 7.111** | **0/48** |

Der [erste Messstand](https://github.com/Nibbels/Repetier-Firmware/tree/06ff8f94e98e80ebe47e7ac3577ce294c4943aaf/research/task0044-lookahead) lag bei X16 mit 48 Zügen bei 5.444 / 7.043 Takten. Seitdem haben sich auch die Linkgrenzen geändert. Für den direkten Variantenvergleich gelten die Zeilen der Tabelle.

- Synthetisches X-Raster mit 160 Schritten/mm, 152.380 Schritten/s² und maximal 15.238 Schritten/s. Die Raten wechseln in Einerschritten. 127 Raten erzwingen viele Fehltreffer im Profilspeicher. Die Hochgeschwindigkeit wird durch die sichtbare Bremsstrecke begrenzt.
- Bei gleicher Eintritts- und Austrittsenergie gilt hier `E = (Belegung − 3) · 2a · Länge`. Die nominelle Zeit beträgt `Länge · ceil(16.000.000 / floor(sqrt(E)))`. Für X16 sind das 25.312 Takte bei 24 und 17.296 bei 48. Die längere Vorschau erlaubt schnelleres Fahren und verkürzt damit zugleich die Zeit zum Nachfüllen. X4 mit 48 hat 8.644 Takte.
- Im ungünstigsten gemessenen X4-Fall mit 4 / 3 bleiben rechnerisch 1.533 Takte für alles Weitere. Ein einzelner Überzug kann durch die Queue aufgefangen werden. Dauerhaft zu wenig Nachschub senkt den nutzbaren Horizont. Die Zahlen enthalten weder Empfang und Parser noch Geometrie, mechanische Eckgrenzen, Rasterwechsel, Veröffentlichung, ISR oder sonstige Vordergrundarbeit. Sie sind keine WCET und keine Freigabe für diese Geschwindigkeit.
- Die [gesonderte Firmwaremessung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) an `7b8ddb51` ergab für einen warmen Binary-V2-G1 mit acht X-Schritten bei Tiefe eins 20.827–20.930 eigene Takte, mit vier E-Schritten 25.255–25.521. Darin stecken bereits Planung, Frameabschluss und ACK. Frühere Empfangsbesuche und Interrupts fehlen. Diese andere Last lässt sich weder addieren noch als Budget für 48 Züge übernehmen. Schon die [frühere Aufteilung](../../coordination/tasks/Task0032-planner-refill.md#L212-L214) zeigt neun bzw. elf Gleitkommadivisionen mit 4.296 bzw. 5.201–5.261 Takten. Zwei gleiche Divisionen `16.000.000 / 8` kosteten dort je 469 Takte. Das Wiederverwenden identischer Ergebnisse ist ein sinnvoller nächster Ansatz.

## Platzbedarf und Kosten von Profilwechseln

| Gruppe / Profile | Objekt laut AVR-Compiler | Mit 115 B Zusatzansatz | Mit zusätzlich 51 B Eingang | Flash des isolierten Programms |
|---|---:|---:|---:|---:|
| 8 / 6 | 1.407 | 1.522 | 1.573 | 6.072 |
| 8 / 5 | 1.386 | 1.501 | 1.552 | 6.034 |
| 4 / 5 | 1.434 | 1.549 | 1.600 | 6.030 |
| 4 / 3 | 1.392 | **1.507** | **1.558** | 6.028 |

Die 115 Byte sind wie [bisher](QUEUE48.md) 65 für den aktiven Zug, 40 für zwei Vektoren samt Kehrwert, fünf für Steuerdaten und fünf für die Übergabe. Das AVR-Objekt hat weniger Ausrichtungslücken als das Hostobjekt. Der heutige Vergleichswert des Queue-Symbols ist **1.565 Byte**. Die sieben Byte bei 4 / 3 mit eigenem Eingang reichen für keine pauschale Reserve. Insbesondere fehlen mögliche zusätzliche Lebensdauern der Rasterdaten. Ein 32-Bit-Koeffizient je Zelle würde weitere 192 Byte brauchen.

Die Flashwerte sind `.text + .data` der fünf Testfunktionen mit Startcode und Bibliotheksanteilen. Das leere Programm belegt 308 Byte. Für 4 / 3 meldet das Testprogramm 5.996 / 32 / 1.451 Byte für `.text / .data / .bss`. Die BSS enthält Objekt, Eingang und zwei Energiewerte. Die statischen Testdaten und die Projektionsrechnung sind getrennte Größen. Die größte beobachtete Stacktiefe der vier Nachfüllfunktionen war bei 4 / 3 im X16-Fall 74 Byte und im X4-Stressfall 78 Byte. Caller und Interruptverschachtelung fehlen. Der Nettoflash einer Integration hängt von ersetzten Pfaden und gemeinsam gelinkten Funktionen ab. [CU070 und Task0043](QUEUE48.md) werden getrennt bilanziert. Keine erwartete Bereinigung ist gutgeschrieben.

[Sechs Eingabefolgen](prepared.inc) mit jeweils 2.048 von der bestehenden Firmware vorbereiteten Zügen passten mit 6, 5 und 3 Profilen im Messfenster jeweils vollständig in 48 Zellen. Große Datensätze können weiterhin zwei Zellen benötigen. Bei nur drei Profilen stieg die Zahl der platzsparenden Einzelkodierungen für fünf Vorschübe von 42 auf 845, beim Kreis von 1.140 auf 1.513 und beim Kreis mit E von 1.544 auf 1.795. Dabei muss die rekonstruierbare Geometrie bitgenau geprüft werden. Der Test überspringt Achsen ohne Schritte wie der [Vorbereiter](../../Repetier/MotionPlanner.cpp). Das senkt den Median einer isolierten X-Prüfung von 3.122,5 auf 2.245,5 Takte. Die unveränderten Hosttests vergleichen auch die dekodierten Werte. Die Zeitwerte der X-Probe lassen sich nicht auf den Kreis übertragen.

## Funktion, Beschleunigung und Rundung

Die [Quake-III-Idee](https://github.com/id-Software/Quake-III-Arena/blob/master/code/game/q_math.c#L546-L581) liefert einen Startwert für `1/sqrt(x)` mit anschließender Newton-Verfeinerung. Unser Vergleich benutzt kopierte Binärdarstellungen. Bei 19 positiven normalen Eingaben im [Messprogramm](avr_probe.py) ergeben sich folgende Takte einschließlich des jeweiligen Funktionsrahmens.

| Ergebnis | Minimum | Median | Maximum |
|---|---:|---:|---:|
| `sqrtf(x)` | 448 | 492 | 505 |
| [FastRoot98](../../Repetier/FastRoot98.h), obere Geometriewurzel | 151 | 152 | 156 |
| `1 / sqrtf(x)` | 905 | 976 | 1.014 |
| Kehrwert der oberen Geometriewurzel | 613 | 639 | 647 |
| Quake, ein Newton-Schritt | 706 | 724 | 741 |
| Quake, zwei Schritte | 1.266 | 1.293 | 1.307 |
| [Eigenes Interpolationsmodell](arithmetic.h), inverse Wurzel | 146 | 147 | 151 |

Die letzte Zeile nutzt 49 Stützstellen zu zwei Byte. Für alle 12.288 Teilintervalle auf [1,4) prüft [slope.cpp](slope.cpp) beide Grenzen über ganzzahlige Quadrate. Die Näherung liegt auf dieser normierten Domäne höchstens 0,059958 % zu tief. Die Exponentenskalierung ist separat getestet. Die Tabelle braucht zusätzlich Code, einschließlich Rückfall auf die Bibliotheksfunktion. Das isolierte Programm dafür belegt 1.238 Byte, die Variante mit `1 / sqrtf` 902 Byte. Für `sqrt(E)` über eine inverse Wurzel kommt noch die Multiplikation mit E hinzu. Für `E = 0` ist direkt null zu verwenden. Eine neue Tabelle wird vorerst nicht eingeplant.

**Was ein Prozent bedeutet.** Bei 100 mm/s und 1.000 mm/s² beträgt der ideale Bremsweg 5 mm. Ein Überschwingen auf 101 mm/s erhöht ihn auf 5,1005 mm. Ein Prozent Fehler in E ergibt dagegen nur rund 0,5 % Fehler in v. Beides sagt wenig über die Differenz zweier Nachbarwerte.

Der Rampentest setzt `Eᵢ = i · ΔE` mit `ΔE = 2a` in Schritteinheiten. Gemessen wird der Fehler von `ṽᵢ` gegenüber `sqrt(Eᵢ)` und von `(ṽᵢ² − ṽᵢ₋₁²) / ΔE` gegenüber eins. Letzteres ist die diskrete Beschleunigung aus der Wegableitung der rekonstruierten Energie. Für das 16-Schritt-Fenster beträgt der Nenner `16 · ΔE`. Bei 152,38 Schritten/mm und bis zu 15.238 Schritten/s sind das 761 bzw. 7.619 Schritte. Die Maxima gelten vor der Timerquantisierung.

| Rekonstruierte Geschwindigkeit | Fehler v bei 1.000 mm/s² | Fehler a je Schritt | Fehler a über 16 Schritte | Fehler a je Schritt bei 100 mm/s² |
|---|---:|---:|---:|---:|
| Abgerundete Ganzzahlwurzel | 0,091918 % | 8,7331 % | 0,5906 % | 99,9869 % |
| Obere Geometriewurzel | 0,027430 % | 7,1483 % | 0,6074 % | 88,2014 % |
| E × Quake, ein Schritt | 0,174950 % | 8,2500 % | 4,3326 % | 8,7962 % |
| E × Quake, zwei Schritte | 0,000463 % | 0,0397 % | 0,0116 % | 0,3253 % |
| E × inverse Tabelle | 0,059072 % | 10,3401 % | 1,1909 % | 99,9051 % |

Konstante relative Abweichungen verändern die Steigung wenig. Wechselnde Rundungsfehler werden beim Differenzbilden mit dem Verhältnis von E zu ΔE verstärkt. Die erste Zeile illustriert den Fehler, wenn gerundete Wurzeln erneut quadriert werden. Der [bestehende Schrittkern](../../Repetier/PreparedQueuedProfile.h) behält E und nutzt die Wurzel für die Periodenberechnung. Hieraus folgt kein Befund über reale Vibrationen, Jerk, Jolt oder die Druckoberfläche.

## Was schon in der Firmware steckt

- [HAL.h](../../Repetier/HAL.h) liefert `U16SquaredToU32`. Der gelinkte Testaufruf braucht 22 Takte gegenüber 88 für den einfachen C++-Ausdruck. Im Aufrufer fällt der Vorteil deutlich kleiner aus. `Div4U2U` braucht bei 16 / 24 / 32 Bit Dividend im Median 278 / 418 / 575 Takte gegenüber 588 / 606 / 615. Beim Verdoppeln des 16-Bit-Restes muss `2d − 1 ≤ 65535` gelten. Der ungenutzte Helfer liefert bei `65536 / 65535` tatsächlich 0. Die neue Testfunktion verwendet ihn nur für `1 ≤ d ≤ 32768` und `x ≤ INT32_MAX`. Der Rückfall auf gewöhnliche Division liefert 1. Der Fall bleibt im AVR-Test.
- Division einer positiven normalen Gleitkommazahl durch kleine Zweierpotenzen kann allein über die Exponentenbytes erfolgen. Der Versuch kostet im Median 180 statt 569 Takte, bei Fehltreffern 650. Die Variante mit 8 / 6 benötigt 196 Byte mehr Flash. Bei 127 Raten und 16 Schritten fällt der Median von 7.043 auf 6.667, bei 15 Schritten steigt er von 7.053 auf 7.126. Der Vorteil hängt vom tatsächlichen Eingabemix ab.
- Die [frühere gelinkte Messung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) in `task0032/linked-fastroot98.json` ergibt für die obere Geometriewurzel direkt 141–146 Takte, ohne unseren Prüfrahmen. [Motion.cpp](../../Repetier/Motion.cpp) nutzt sie unter definierten Bedingungen. [HAL.cpp](../../Repetier/HAL.cpp) und [ExactEnergyRoot.h](../../Repetier/ExactEnergyRoot.h) korrigieren eine Wurzelschätzung exakt. Für `2²⁴ ≤ E < 2³⁰` ergaben 7.487 Proben 152 / 181 / 185 Takte. [ExactQueuedPeriod.h](../../Repetier/ExactQueuedPeriod.h) verwendet eine Restkorrektur zur exakten Aufrundung. Der Bereich ab Nenner 8.192 lag bei 78 / 83 / 86 Takten, 512–8.191 bei 87 / 131 / 136. Diese Werte betreffen andere Funktionen als die isolierten Gleitkommaproben.
- Der [Spitzentest](combined.h) vergleicht `G ≤ |E₂−E₁| + 2·floor(max(E₁,E₂)/32) + 1`. Das ist bei erreichbaren Endpunkten äquivalent zum früheren halbierten Überschuss. Die rechte Seite bleibt unter 2³⁰. Bei höchstens 255 Schritten und einer Beschleunigung bis 8.421.504 passt `G = 2aN` in 32 Bit. Größere Faktoren gehen über den breiten Pfad. Der kurze Gewinn kostet hier 201 statt 278 Takte, der breite Pfad 382 statt 281. Auch hier zählt die Verteilung.

## Exakt zwischen zwei Schrittrastern umrechnen

`r = n/d` ist das Verhältnis der **quadrierten** Skalen des neuen und alten Rasters. Gesucht ist `floor(E · r)`, damit die Übergabe die physische Geschwindigkeit nicht nach oben rundet. Untersucht sind `1/2 ≤ r ≤ 2` und `0 ≤ E ≤ 31.250²`. Achslimits, mechanische Eckgrenzen, die Erreichbarkeit auf der Empfängerseite und ein einseitig auf null gerundeter Übergang brauchen eigene Entscheidungen.

1. Bei 16-Bit-Faktoren kostet die breite Direktrechnung im Median 1.242 Takte. Das Aufteilen in zwei Divisionen zur Basis 65.536 kostet 1.483. Ein vorberechneter Q16-Bruch braucht 319 Takte, verliert aber in 200.000 Versuchen bis zu 14.855 Energieeinheiten. Ein vorberechneter Q32-Bruch mit Ganzzahlanteil und Restkorrektur braucht 647 Takte, seine Vorbereitung 1.319. Er war in allen Fällen exakt. In 10.854 Fällen war die Korrektur nötig.
2. In beiden vorbereiteten Kreisfenstern hatten je 35 von 47 Übergängen eine andere Skala. Davon passen nach Kürzen nur fünf in 16-Bit-Faktoren, 30 Verhältnisse sind verschieden. Die aus binären Achsdistanzen gebildeten, nur auf gemeinsame Zweierpotenzen gebrachten Faktoren benötigen bis zu 62 Bit. Ein Preisvergleich allein mit kleinen Brüchen wäre irreführend.
3. [WideRatio](arithmetic.h) verwendet bei `d < 2⁶³` den Faktor `k = floor(2³¹ · r)`. Null kodiert den Sonderfall r = 2. Der Schätzwert `q = floor(E · k / 2³¹)` ist exakt oder eins zu klein. Solange `(E · k mod 2³¹) + E ≤ 2³¹` gilt, steht das Ergebnis bereits fest. Sonst liefert der Rest `E · n − q · d` die Entscheidung. Er liegt zwischen null und 2d exklusiv. Deshalb genügt selbst bei überlaufenden Einzelprodukten die vorzeichenlose Subtraktion modulo 2⁶⁴.
4. Bei einmaliger Nutzung normiert `once` für `2³² ≤ d ≤ 2⁶²` den Nenner auf 32 signifikante Bits. Der Zähler wird nach unten, der Nenner nach oben gerundet. Der Verlust vor der Ganzzahlabrundung ist kleiner als `E · (1+r) / 2³¹ < 2`. Zwei Restvergleiche reichen zur exakten Korrektur. Ein Regressionstest erzwingt beide Schritte. Für kleinere und größere Nenner gibt es getrennte exakte Pfade.

| Breite Faktoren, bereits als n und d vorhanden | Proben | Minimum / Median / Maximum in Takten |
|---|---:|---:|
| Q31-Faktor vorbereiten | 12 | 229 / 4.243 / 5.161 |
| Vorbereitet, Intervall eindeutig | 75 | 140 / 487 / 488 |
| Vorbereitet, Restvergleich erforderlich | 9 | 1.313 / 1.315 / 1.318 |
| Einmalig mit 32-Bit-Normierung | 35 | 2.065 / 3.045 / 3.303 |

Die Zeitstichprobe enthält zwei reale Kreisverhältnisse in beiden Richtungen und Grenzfälle. Die Bildung der Faktoren aus der Geometrie, ihre Ablage und ein Cachezugriff sind nicht enthalten. Bei den Medianen rechnen sich zwei eindeutige Nutzungen desselben Faktors bereits knapp. Die geringe Wiederholung im Kreis spricht gegen einen pauschalen Cache je Zug. Für die einmalige Übergabe wäre selbst der Median von 3.045 Takten höher als die 1.533 Takte Differenz im X4-Stressfall. Das ist ein Hinweis für die nächste Lastprobe, keine gemessene Kombination.

[scales.py](scales.py) verwendet unabhängige Bruchrechnung und reicht die tatsächlichen Faktoren samt Sollwert an die beiden C++-Kerne weiter. Je Fenster waren alle 35 normalen und 6.204 von 6.254 Bremsüberträgen schon durch das Intervall entschieden. Die übrigen 50 verlangten einen Resttest. Beide Kerne trafen alle **12.578** Sollwerte über beide Fenster. Die zwei Fenster haben dieselbe XY-Geometrie. Die 200.000 breiter gestreuten Zufallsproben benötigten 43.071 Resttests. Die Quote im Kreis ist keine allgemeine Schranke.

## Nachvollziehen und weiterarbeiten

Im Verzeichnis [task0044-lookahead](.) laufen die beiden schmalen Prüfungen lokal ohne Downloads. Die erste kompiliert mit aktivierten Assertions und Sanitizern für undefiniertes Verhalten und ungültige Fließkommakonversionen. Die zweite prüft den Hash des verwendeten Arduino7-Compilers und bindet die beiden HAL-Funktionen direkt aus dem Quelltext ein.

```sh
python3 run.py
python3 avr_probe.py --avr-bin "$AVR_TOOLCHAIN/bin"
```

Der [Projektinterpreter](../../tools/avr-motion-diagnostics/linked_motion.py) zählt die tatsächlich durchlaufenen Befehle im gelinkten ELF für ATmega2560 mit `-Os -flto`, vom Funktionseintritt bis einschließlich RET. Drei Byte Rücksprungadresse sind im Stackwert enthalten. Der aufrufende CALL, Unterbrechungen und reale Gerätezeiten fehlen. Die Ringvarianten werden jeweils separat gelinkt. Der große Vergleich aller Rechenkerne ist kein Produktionskandidat.

**Nächste Abnahmefrage.** Bleibt bei 4 / 3 gegenüber 4 / 5 unter echtem G1-Nachschub genug Zeit für Empfangen, Vorbereiten, Rasterwechsel und die Übergabe der nächsten beiden Züge? Zuerst eine gemeinsame Zeitachse mit Rückstau und leer laufender Queue prüfen. Aufeinanderfolgende identische Divisionen und die doppelte Rekonstruktion frisch geprüfter Geometrie sind konkrete Kandidaten. Das Ergebnis muss für Bremsung, Barrieren und Abbruch erhalten bleiben. Erst auf dem abgestimmten Firmwarestand können die vier Board-Builds den Nettoflash, sämtliche gleichzeitig lebenden Felder und die Stack-/Heap-Reserve belegen.
