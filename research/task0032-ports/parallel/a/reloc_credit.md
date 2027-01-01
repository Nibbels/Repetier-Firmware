# X44 mit Schichtkorrektur · Anrechenbare Arbeit für E

[Prüfer](reloc_credit.py) auf dem lokalen Programm 9c95d83b zu
f37aed6b. CPython mit Assertions, B auf [d9390045](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/STATUS.md)
als zweiter Modulpfad. Die beiden Abschnitte zu
[E-Anforderungen](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/revised_credit.md) und
[X als Primärachse](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/x_credit.md) geben die Annahmen vor.

Vier Funktionen umfassen dieselben 1.923 Befehlspositionen.
Gegenüber dem Diagnosebild #3001 betreffen die Änderungen 429
direkte Speicherzugriffe mit gleich gebliebenem Register und
um acht verschobenem Ziel, 55 verlegte Sprung- und Aufrufziele
sowie sieben Konstanten der Adressbildung. Der zusätzliche
Vergleich `--old` bindet diesen Schritt an das damalige ZIP.
Für das neue Bild sind die Befehlsbytes samt Adressen und die
Positionen der Funktionen unmittelbar gebunden. Die Rechnung
erzeugt die Graphen aus dem jeweiligen Eingabebild neu.

* 18 Bedingungen für die E-Achse, aktive Ausgabe ohne Sperre,
  ungestörte Bewegung mit gültigem Auftrag und Vorhalt.
  Bei Kürzung auf höchstens 216 eigene Takte zwischen den
  Pflichtöffnungen ergeben sich mindestens 801 je produktivem
  Timer1-Aufruf. Die erste Öffnung liegt nach 118. COMPA benötigt
  höchstens 262 eigene Takte einschließlich Ein- und Austritt.
  Der ungekürzte Maskenwert des Timer1-Graphen ist 1.378.
* Für X primär ohne nominelle Y- oder Z-Bewegung und ohne
  unterdrückte X-Flanke gelten pro vollständigem Lauf N mit e
  Grundbuchungen die Untergrenzen 920 N − 54 für e = 0 und
  1.048 N + 31 e − 54 für 0 < e < N. Bei positiver Ablage steigt
  der Faktor 31 auf 55. Für eine Wiederholung den Abzug ebenfalls
  wiederholen. Die Z-Korrektur ist zugelassen.
* Unter den expliziten Annahmen zur COMPA-Bedienung, Restzeit,
  Flankenrichtung und Einspeisung tragen vier volle Slots eine
  positive XY-Grundbuchung einschließlich ECMP bei I = 36 bis 40.
  Für den untersuchten Siebenerblock bei I = 40 reicht die
  gekürzte Arbeit für mindestens zwei Rückpulse. Im dichteren
  Block bleibt der Saldo innerhalb −140 bis +161. Diese Prüfung
  betrachtet die gerichteten Teilfenster innerhalb des Blocks.

Das sind Grenzen der anrechenbaren Arbeit. Die getrennte Rechnung
mit realen Fristen braucht insbesondere eine belegte Auswahlzeit.
Für Bs kritisches Entleerungsfenster mit 430.162 Takten reicht
eine Auswahlgrenze 4.230 gerade noch mit drei Takten Abstand.
Bei 4.231 verfehlt die Rechnung die Grenze. Daraus folgt kein
Nachweis für eine Verspätung im Druck. Die M400- und
[Konturendeprüfungen](reloc_endings.md) verwenden den jeweils
erreichten Zustand.
