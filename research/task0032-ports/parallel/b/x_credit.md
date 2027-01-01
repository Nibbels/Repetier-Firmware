# Anrechenbare Timer1-Arbeit bei X als einziger nomineller Raumachse

Diagnose für X44 `28e18589` mit Advance, [Arduino #3001 und Native
#1437](revised_mix.md). Beide CI-Läufe sind fehlgeschlagen. Die
Tabelle enthält Minima des gefilterten Befehlsgraphen in eigenen
angerechneten Takten einschließlich Rückkehr.

| Zustand des Primärschritts | Innen | Ende |
|---|---:|---:|
| E-Achse inaktiv | 920 | 866 |
| E-Achse aktiv, keine Grundbuchung | 1.048 | 994 |
| Grundbuchung, Richtung offen | 1.079 | 1.025 |
| Grundbuchung bei positiver XY-Deposition | 1.103 | 1.049 |

Für eine vollständige Linie mit N Primärschritten und e absoluten
E-Grundbuchungen ergeben sich folgende Untergrenzen.

* Bei e = 0 gelten 920 N − 54. Ein positiver Advance-Faktor ist
  zulässig. `setAxisSteps` setzt bei null Schritten kein Achsenbit.
  Die Prüfung lässt den Vorhalt und die resultierende E-Arbeit offen.
* Bei 0 < e < N gelten 1.048 N + 31 e − 54, bei positiver Deposition
  1.048 N + 55 e − 54. ECMP ist im positiven Pfad auch mit Verhältnis
  null zugelassen.

**Die letzten zwei Endwerte sind rein strukturell.** Die
Primärachsenwahl in `Motion.cpp` gibt bei Gleichstand E den Vorrang.
Mit X primär und 0 < e < N liegt die letzte Grundbuchung bei Index
N − ⌈N/e⌉ ≤ N−2 ab null. Der Endschritt hat dann keine Buchung.

Die [Arbeitsbedingungen](revised_credit.md) gelten weiter, mit
erweitertem Zählen auch auf X-Linien ohne E-Buchung. X ist primär,
jeder produktive Slot hat eine tatsächliche X-Flanke, kein nominelles
Y oder Z, kein abgewiesener X-Schritt und keine Überfahrt. Der
Z-Korrekturdienst bleibt offen. Der Graph schränkt Rasteranschluss
und Wiederholung nicht ein. `finishQueuedSegment` prüft die
Wiederholung erst nach dem Endzweig, lädt die volle Schrittzahl und
initialisiert die Schrittfehler erneut. Daher sind **beide Durchläufe
einer gespeicherten Wiederholung getrennt** mit je einem Endabzug 54
zu zählen. Ein Wechsel des E-Bits am Rasteranschluss verlangt die
jeweils passende Zeile.

Der [Prüfer](x_credit.py) unterscheidet beim Test `0x2dc28` das E-Bit,
beim Store `0x2d450` die Grundbuchung, bei `0x2d5f8` die X-Flanke,
bei `0x2d8e4` das Dekrement und bei `0x2d938` den positiven Restweg.
Die positive Variante erzwingt zusätzlich die Richtung und den
Eintritt in die ECMP-Prüfung. Bei der Suche bleiben diese Merkmale
auch über die zweite Kopie jedes geschlossenen Abschnitts erhalten.
Die Begrenzung auf 216 zwischen Pflichtöffnungen umfasst über die
Aufrufgrenze höchstens 98 ab der letzten Öffnung und 118 bis zur
ersten. Die Ergebnisse begrenzen weder reale Laufzeiten nach oben
noch die gemeinsame IRQ-Latenz.

Ab `research/task0032-ports` unter Python 3.12 mit aktiven Assertions
und NetworkX 3.4.2 das Modul `parallel.b.x_credit` mit Quellwurzel
`28e18589` und den ZIP-Archiven #3001 und #1437 in dieser Reihenfolge
ausführen.
