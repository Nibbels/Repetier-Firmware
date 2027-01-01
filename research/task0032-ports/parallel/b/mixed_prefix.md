# Aufnahme bei wechselnden kurzen Abschnitten mit hoher E-Dichte

**Bis zu 70 beliebig dichte E-Grundbuchungen und danach mindestens
166 mit je fünf oder mehr Primärschritten pro E dürfen beliebig oft
aufeinanderfolgen.** Bei ECMP bis 419.431 / 2²³ gilt dann
−L−57 ≤ q ≤ 60 für q = offen − Vorhalt bei 0 ≤ Vorhalt ≤ L ≤ 16.383.
Richtung, Stückelung und Fluss dürfen von Block
zu Block wechseln. Beide Teile bestehen aus vollständigen Linien.
Für jede dünnere Linie zählt ihr quantisiertes Verhältnis N/|E| ≥ 5.
Leerfahrten dürfen überall dazwischenliegen.

Das ist ein Beispiel für den [Prüfer](mixed_prefix.py). Er benötigt
eine konstante Anzahl ganzzahliger Operationen je Linie. Die bisherige
[Fensterrechnung](density.md) über einzelne Buchungen bleibt für
engere Grenzen verfügbar. Hier genügen die [Arbeitsbedingungen für
Advance](revised_credit.md) zur Diagnose von X44 `28e18589` mit
festem I = 36 bis 40. Anfangs ausgeglichene Bilanz, p = h = 0.
Die Aussage betrifft die Aufnahmereserve. Sie garantiert weder einen
physischen Rückzug noch eine Wartezeit.

## Ein Prüfschritt je Linie

S = 801 angerechnete Takte pro Primärschritt auf einer E-Linie,
B = 2.908 je weiterem Puls, F = 8.940 bis zum ersten Puls bei
anhaltendem Bedarf ab zwei. Jede Richtung s = ±1 führt einen Wert
D ab null. Für n = |E| > 0 und N Primärschritte gilt

    d = n B w − N S
    D ← max(0, D + d)

Dabei ist w bei Gegenrichtung −1, sonst +1 mit einem möglichen
ECMP-Zuschlag nur bei positiver XY-Deposition. Der Zuschlag ist das
höchste Verhältnis dieser Linie. Bei n = 0 bleibt D unverändert.
Der Prüfer skaliert alle Beträge mit 2²³. Als W gilt die globale
Obergrenze für w in der jeweiligen Richtung. Mit dem größten bisher
erreichten D je Richtung gilt

    U = 1 + ⌈(Dmax + F + 2 S) / B + W⌉.

Damit liegt q von −L−U₋ bis U₊. Solange U₊ ≤ 16.382 und L+U₋ ≤ 32.765
bei jedem Präfix gelten, bleiben die zwei möglichen Schritte der
nächsten Buchung reservierbar. Ein fehlgeschlagener Test lässt die
Aufnahme offen. D = 0 darf auch bei offener physischer Schuld auftreten.

## Warum Teilstücke abgedeckt sind

Dmax begrenzt die Summe von d für jede zusammenhängende Folge ganzer
Linien. Ein Suffix mit k Buchungen enthält ab dem ersten zugehörigen
Slot mindestens kN/n Slots bis zum Linienende. Sein Überschuss ist
höchstens max(0,d). Für ein Präfix oder ein Fenster innerhalb derselben
Linie beträgt der Abstand vom ersten bis zum letzten Slot wegen
⌊jN/n⌋ mindestens (k−1)N/n − 1. Der Überschuss ist dort höchstens
max(0,d) + BW + S. Ein positiver Randwert entspricht dem Einschluss
der ganzen Linie, ein negativer ihrem Weglassen. Die gewählten Linien
bleiben zusammenhängend. Somit begrenzt Dmax + BW + S den Überschuss
jedes Fensters. Der erste angefangene Slot kostet einmalig weitere S.
In der gerichteten Fensterrechnung folgt daraus die obige Grenze U.

Bei ECMP bis 419.431 / 2²³ kann jeder dichte Schritt höchstens
2.252,401 beitragen. Jeder dünnere baut mindestens 951,599 ab.
166 reichen auch nach 70 solchen Schritten. Ohne laufenden Überschuss
erlaubt die gleiche Rechnung einmalig bis zu 21.142 beliebig dichte
Buchungen bei regulärem ECMP oder 22.602 ohne ECMP. Das sind
Schwellen dieser Rechnung über mehrere mögliche Linien.

Ab `research/task0032-ports` unter Python 3.12 mit aktiven Assertions
das Modul `parallel.b.mixed_prefix` ausführen. Für 4.096 Linienfolgen
kontrolliert es jedes Teilfenster beider Richtungen und vergleicht
die Salden mit der Rechnung über einzelne Buchungen.
