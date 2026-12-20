# Task0032 · Nachschub bei kurzen und wechselnden Wegen

## Verhalten

[MotionPlanner.cpp](../../Repetier/MotionPlanner.cpp) misst die Zeit zwischen zugelassenen Befehlen. Eine zeitweise leere Queue ist ein Hinweis auf langsamen Nachschub. Löschen wir dabei den Anfang der Messung, kann der nächste Befehl denselben Mangel erneut auslösen. Die Messung läuft daher über einen Leerstand weiter. Der lokale Zeitaufschlag bei niedriger Belegung, die Freigabe der Plätze und die Bremsplanung behalten ihre eigenen Aufgaben.

- **Erster Messwert.** Bei null oder einem Eintrag kann schon ein Intervall von 4 bis 125 ms die Rate setzen. Die 1.000-ms-Grenze, die Beschränkung auf gewöhnliche XY-Hostbewegungen mit 2 bis 64 Primärschritten derselben Achse und das Verhalten bei fast voller Queue bleiben erhalten.
- **Lange Folgen.** Nach höchstens acht Intervallen oder beim ersten Überschreiten von 192 Schritten werten wir das Fenster aus. Der letzte Summand ist höchstens 64. Damit kann die Summe höchstens 256 und der Quotient ab 4 ms höchstens 64.000 erreichen. Bisher konnte jeder fünfte 64er-Befehl die gesamte Messung löschen.
- **Andere Weglänge.** Vor der Korrektur für die Belegung verwenden wir für einen Weg mit n Schritten mindestens 8n als lokale Schätzung in Schritten/s. Das entspricht einem Befehl pro 125 ms. Die Reserve von einem Achtel lässt davon mindestens 7n übrig. Damit kann dieser einzelne Begrenzer den Weg rechnerisch auf höchstens 1/7 Sekunde strecken. Ein niedrigerer angeforderter Vorschub, Achsgrenzen und sichere Rampen bleiben wirksam. Für die wirkliche Fahrzeit gilt diese Schranke nicht.

Der Native-Test lässt die Queue nach zwei 2-Schritt-Zulassungen tatsächlich leerlaufen und prüft dann vier 64er, einschließlich des ersten bei Belegung null, der neu abgeschlossenen Messung und beider Endsalden.

Die Änderung braucht keine zusätzliche Einstellung, keinen weiteren Zustand und keine Arbeit in der Schritt-ISR. [Reguläre Grenztests](../../tests/task0044-grid.cpp) prüfen unter anderem 192/193, 256 und die Folge mit vormals 257 Schritten, 3/4 und 125/126 ms, Zeitüberlauf, 1.000/1.001 ms, den Übergang von 2 auf 64 Schritte und die Reserve an 13/14 und 31/32.

## Hostvergleich

Der [Testtreiber](https://github.com/Nibbels/Repetier-Firmware/blob/0efef3dcda5b6d3a9b2ae3ac38855a4c669b5fd0/tools/task0032-low-fill.py) verwendet je Quellbaum die fünf Gruppen basic, extended, wide, jump und switch. Referenz ist der Kopf von [#304](https://github.com/Nibbels/Repetier-Firmware/commit/9f99b7aea4a9c9bc810308bf10dda1d4ecad3e9e). Die 2.017 ursprünglichen Fälle stimmen zuvor mit #303 überein. Je Fall 1.000 Befehle, 20 vorgelegt, 40 Plätze, idealer Timer, Advance aus oder L20. Der Test zählt vorzeitiges Leerlaufen ohne reguläres Ende und getrennt davon die Nullwerte der geplanten Rate an X-Flanken von 5 bis 45 mm. Die Zahl der physischen Rückpulse im Modell umfasst auch den Abschluss. Die X- und E-Endsalden stimmen in allen 6.891 Paaren überein.

| Eingaben | Fälle | Leerstände | Nullwerte | E-Rückpulse | Bewegungszeit gesamt |
|---|---:|---:|---:|---:|---:|
| basic ohne lange Pausen | 1.717 | 5.427 → 244 | 5.530 → 185 | 4.355 → 4.350 | +0,04 % |
| basic mit langen Pausen | 300 | 1.029 → 965 | 1.400 → 1.339 | 3.744 → 3.695 | +0,01 % |
| Gleichmäßig alle 20 bis 60 ms | 1.134 | 327.539 → 3.568 | 201.215 → 1.456 | 19.416 → 2.481 | +1,07 % |
| Gruppen mit Pausen von 16 bis 80 ms | 1.260 | 9.392 → 938 | 10.233 → 1.412 | 5.703 → 3.849 | +0,20 % |
| Gleichmäßig alle 50 bis 150 ms | 384 | 141.470 → 127.331 | 81.698 → 72.122 | 56.150 → 56.005 | −0,07 % |
| Gruppen mit Pausen von 120 bis 250 ms | 768 | 66.846 → 18.991 | 58.268 → 11.170 | 21.009 → 9.174 | +0,41 % |
| Wechsel auf 31 bis 64 und zurück auf 3 Schritte | 896 | 435.232 → 209.510 | 96.072 → 9.428 | 274.118 → 8.111 | −2,71 % |
| Sechs schnelle 64er nach 2, 6 oder 16 Schritten | 432 | 2.634 → 1.891 | 259 → 26 | 3.889 → 3.321 | −33,48 % |
| Gesamtes Testfeld | 6.891 | 989.569 → 363.438 | 454.675 → 97.138 | 388.384 → 90.986 | −0,96 % |

**Entscheidende Gegenproben.** Bei 2 Schritten alle 125 ms bis Befehl 62 und einer Lücke von 400 ms erhielten die ersten vier längeren Wege bisher je 14 Schritte/s. Nun erhalten alle sechs 448 Schritte/s. Der gesamte Test dauert 8,72 statt 26,02 s. Von 2.592 beobachteten 64er-Profilen lagen bisher 804 unter 448, jetzt keines. Bei 2 Schritten alle 50 ms bis Befehl 22 und einer Lücke von 40 ms erhöht sich die Zeit dagegen von 1,39 auf 2,28 s (+64,22 %). Das ist der größte relative Anstieg. Der größte absolute Anstieg beträgt 3,67 s über 1.000 Befehle in einer Folge mit wiederholten 250-ms-Pausen.

In 263 Einzelfällen stiegen die Leerstände, höchstens von 20 auf 49 beim Wechsel von 16 auf 32 Schritte alle 125 ms. Mehr Nullwerte gab es in 86 Fällen (maximal +24), mehr E-Rückpulse in 49 (maximal +4). Die Gesamtsummen hängen stark von den gezielt langsamen Eingaben ab. Sie sind keine Prognose für einen typischen Druck.

**Verworfen.** Die lineare Abschwächung des bisherigen Zeitaufschlags bei niedriger Belegung erzeugte in basic 214.414 Leerstände gegenüber 6.456. Den ersten belegten Platz ohne Messwert wie eine leere Queue zu behandeln, senkte die Summe auf 1.178. Bei 0,13 mm alle 15 ms mit 80 ms Pause nach je vier Befehlen stiegen damit aber die Leerstände von 3 auf 245 und die E-Rückpulse von 10 auf 494. Beide Gegenproben stehen als linear und short ausschließlich im Testtreiber.
