# Task0032 · Nachschub bei kurzen und wechselnden Wegen

## Verhalten

[MotionPlanner.cpp](../../Repetier/MotionPlanner.cpp) misst die Zeit zwischen zugelassenen Befehlen. Eine zeitweise leere Queue ist ein Hinweis auf langsamen Nachschub. Löschen wir dabei den Anfang der Messung, kann der nächste Befehl denselben Mangel erneut auslösen. Die Messung läuft daher über einen Leerstand weiter. Der lokale Zeitaufschlag bei niedriger Belegung, die Freigabe der Plätze und die Bremsplanung behalten ihre eigenen Aufgaben.

- **Erster Messwert.** Bei einem Eintrag kann schon das erste Intervall von 4 bis 125 ms die Rate setzen. Reicht die Rate selbst nach Abzug der Reserve für die aktuelle Bewegung, behalten wir nur den neuen Zeitstempel. Ein schnelles Befehlspaar liefert dann keinen irreführenden Startwert. Bei einer leeren Queue verwerten wir auch ein begonnenes Fenster mit mehreren Intervallen ab 4 ms Gesamtzeit und bis zu 125 ms pro Befehl im Mittel. Die 1.000-ms-Grenze, die Beschränkung auf gewöhnliche XY-Hostbewegungen mit 2 bis 64 Primärschritten derselben Achse und das Verhalten bei fast voller Queue bleiben erhalten.
- **Lange Folgen.** Nach höchstens acht Intervallen oder beim ersten Überschreiten von 192 Schritten werten wir das Fenster aus. Der letzte Summand ist höchstens 64. Damit kann die Summe höchstens 256 und der Quotient ab 4 ms höchstens 64.000 erreichen. Bisher konnte jeder fünfte 64er-Befehl die gesamte Messung löschen. Ab 14 Einträgen muss eine neue Messung alle acht Intervalle umfassen, um erstmals eine Rate zu setzen. Eine bestehende Rate kann weiter nachgeführt werden.
- **Andere Weglänge.** Vor der Korrektur für die Belegung verwenden wir für einen Weg mit n Schritten mindestens 8n als lokale Schätzung in Schritten/s. Das entspricht einem Befehl pro 125 ms. Die Reserve von einem Achtel lässt davon mindestens 7n übrig. Damit kann dieser einzelne Begrenzer den Weg rechnerisch auf höchstens 1/7 Sekunde strecken. Ein niedrigerer angeforderter Vorschub, Achsgrenzen und sichere Rampen bleiben wirksam. Für die wirkliche Fahrzeit gilt diese Schranke nicht.

Der Native-Test lässt die Queue nach zwei 2-Schritt-Zulassungen tatsächlich leerlaufen und prüft dann vier 64er, einschließlich des ersten bei Belegung null, des aus beiden Zeitstempeln nachgerechneten neuen Messwertes und beider Endsalden.

Die Änderung braucht keine zusätzliche Einstellung, keinen weiteren Zustand und keine Arbeit in der Schritt-ISR. [Reguläre Grenztests](../../tests/task0044-grid.cpp) prüfen unter anderem 192/193, 256 und die Folge mit vormals 257 Schritten, 3/4 und 125/126 ms, Zeitüberlauf, 1.000/1.001 ms, den Übergang von 2 auf 64 Schritte und die Reserve an 13/14 und acht Plätze vor dem jeweiligen Queue-Ende.

## Hostvergleich

Der [Testtreiber](https://github.com/Nibbels/Repetier-Firmware/blob/0efef3dcda5b6d3a9b2ae3ac38855a4c669b5fd0/tools/task0032-low-fill.py) verwendet je Quellbaum die fünf Gruppen basic, extended, wide, jump und switch. Referenz ist der Kopf von [#304](https://github.com/Nibbels/Repetier-Firmware/commit/9f99b7aea4a9c9bc810308bf10dda1d4ecad3e9e). Die 2.017 ursprünglichen Fälle stimmen zuvor mit #303 überein. Je Fall 1.000 Befehle, 20 vorgelegt, 40 Plätze, idealer Timer, Advance aus oder L20. Der Test zählt vorzeitiges Leerlaufen ohne reguläres Ende und getrennt davon die Nullwerte der geplanten Rate an X-Flanken von 5 bis 45 mm. Die Zahl der physischen Rückpulse im Modell umfasst auch den Abschluss. Die [Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/100d9f308cb71a473fc92622ab318ebcf920c624/tools/task0032-compare-flow.py) vergleicht pro Verzeichnis die Dateien basic.jsonl, extended.jsonl, wide.jsonl, jump.jsonl und switch.jsonl. Die X- und E-Endsalden stimmen in allen 6.891 Paaren überein.

| Eingaben | Fälle | Leerstände | Nullwerte | E-Rückpulse | Bewegungszeit gesamt |
|---|---:|---:|---:|---:|---:|
| basic ohne lange Pausen | 1.717 | 5.427 → 177 | 5.530 → 118 | 4.355 → 4.348 | +0,14 % |
| basic mit langen Pausen | 300 | 1.029 → 965 | 1.400 → 1.339 | 3.744 → 3.695 | +0,02 % |
| Gleichmäßig alle 20 bis 60 ms | 1.134 | 327.539 → 1.723 | 201.215 → 772 | 19.416 → 2.333 | +1,17 % |
| Gruppen mit Pausen von 16 bis 80 ms | 1.260 | 9.392 → 880 | 10.233 → 1.296 | 5.703 → 3.826 | +0,37 % |
| Gleichmäßig alle 50 bis 150 ms | 384 | 141.470 → 127.284 | 81.698 → 72.108 | 56.150 → 56.005 | −0,06 % |
| Gruppen mit Pausen von 120 bis 250 ms | 768 | 66.846 → 18.696 | 58.268 → 11.770 | 21.009 → 9.118 | +0,49 % |
| Wechsel auf 31 bis 64 und zurück auf 3 Schritte | 896 | 435.232 → 209.196 | 96.072 → 9.218 | 274.118 → 8.050 | −2,71 % |
| Sechs schnelle 64er nach 2, 6 oder 16 Schritten | 432 | 2.634 → 1.755 | 259 → 24 | 3.889 → 3.302 | −33,15 % |
| Gesamtes Testfeld | 6.891 | 989.569 → 360.676 | 454.675 → 96.645 | 388.384 → 90.677 | −0,91 % |

**Entscheidende Gegenproben.** Bei 2 Schritten alle 125 ms bis Befehl 62 und einer Lücke von 400 ms erhielten die ersten vier längeren Wege bisher je 14 Schritte/s. Nun erhalten alle sechs 448 Schritte/s. Der gesamte Test dauert 8,72 statt 26,02 s. Von 2.592 beobachteten 64er-Profilen lagen bisher 804 unter 448, jetzt keines. Bei 6 Schritten alle 32 ms bis Befehl 22 und einer Lücke von 126 ms erhöht sich die Zeit dagegen von 1,40 auf 2,39 s (+70,37 %). Das ist der größte relative Anstieg. Der größte absolute Anstieg beträgt 5,69 s über 1.000 Befehle in einer Folge mit wiederholten 250-ms-Pausen.

In 57 Einzelfällen stiegen die Leerstände, höchstens von 20 auf 49 beim Wechsel von 16 auf 32 Schritte alle 125 ms. Mehr Nullwerte gab es in 33 Fällen (maximal +24), mehr E-Rückpulse in 42 (maximal +3). Die Gesamtsummen hängen stark von den gezielt langsamen Eingaben ab. Sie sind keine Prognose für einen typischen Druck.

**Verworfen.** Die lineare Abschwächung des bisherigen Zeitaufschlags bei niedriger Belegung erzeugte in basic 214.414 Leerstände gegenüber 6.456. Den ersten belegten Platz ohne Messwert wie eine leere Queue zu behandeln, senkte die Summe auf 1.178. Bei 0,13 mm alle 15 ms mit 80 ms Pause nach je vier Befehlen stiegen damit aber die Leerstände von 3 auf 245 und die E-Rückpulse von 10 auf 494. Beide Gegenproben stehen als linear und short ausschließlich im Testtreiber.

## Gegenproben aus der ersten CI

Der [erste Kandidat](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651235217/job/156293031145) scheiterte an drei echten Prüfungen. Die bisherigen Anforderungen und Grenzwerte gelten weiter.

- **Erste Schicht.** Bei 19 belegten Plätzen enthielt die erste verkürzte Messung von fünf 40er-Intervallen auch die Wartezeit auf die vorherige Z-Fahrt und die Anfahrt. 200 Schritte in 300 ms ergaben einen falschen Engpass von 666 Schritten/s. Die ungewollte Verzögerung veränderte die Messfenster der Drucksensoren. Die Reservegrenze verhindert diesen Startwert. Der Test über 125 Phasen ergibt wieder 250 vollständige positive Blöcke und 250 Z-Schreibvorgänge.
- **Langsame 0,11-mm-Wege.** Alle 32 ms kommt ein Befehl. Die erste Fassung wartete nach einem Leerstand bei angefangener Messung bis zum achten Intervall. Das führte zu einem zweiten Leerstand. Das Auswerten des Teilfensters beim Leerlaufen hält den bisherigen Grenzwert von höchstens einem Anlaufleerstand ein.
- **Queue-Größe.** Der neue Test hatte die Reservegrenze der 40er-Queue fest eingetragen. Die Gegenproben verwenden 24, 32, 40 und 48 Plätze. Der Test prüft die beiden direkten Nachbarn am Beginn der letzten acht Plätze für jede Größe.

## Anlauf ohne vorgefüllte Queue

Die [zweite Fassung](https://github.com/Nibbels/Repetier-Firmware/commit/89aa7a82766005460720dca924e6107177ba1462) bestand die damalige CI. Ein zusätzlicher Versuch mit der kompilierten RF1000-Firmware zeigte trotzdem einen Rückschritt. Bei vier G1 mit 15 ms Abstand und 80 ms Zusatzpause lagen die ersten beiden Zulassungen 14 ms auseinander. Sie ergaben 500 Schritte/s, obwohl über die ganze Gruppe nur rund 218 Schritte/s nachkamen. Die langsame Korrektur des Startwerts führte bei 96 Befehlen zu sieben statt zwei vorzeitigen Leerständen und 41 statt sechs Nullwerten im inneren Weg. Die neue Grenzprobe für 500 Schritte/s mit Reserve prüft 438 gegen die zulässigen 303, 438 und 439 Schritte/s. Der zusätzliche Native-Test prüft die dynamische Folge samt X- und E-Abschluss.

Das [Hostmodell](https://github.com/Nibbels/Repetier-Firmware/blob/5c60299d465175aa7c8cf62cd0c41b6a61c25957/tools/task0032-low-fill.py) prüft in der Gruppe startup separat 612 Kombinationen ohne bereitliegende Befehle. Je 96 Wege zu 0,05 mm bei angeforderten 60 mm/s und L20. Die 17 normalen Intervalle von 1 bis 50 ms werden mit Gruppen zu 2, 4, 8 und 16 Befehlen sowie neun Pausen von 0 bis 250 ms kombiniert. Die Eingaben ohne Zusatzpause wiederholen sich für jede Gruppengröße. Damit gibt es 561 verschiedene Zeitpläne. Gezählt wird über alle 612 Kombinationen. Das Modell misst die Abstände ab der letzten erfolgreichen Zulassung. Die Native-Gegenprobe verwendet absolute Angebote.

| Größe | #304 | Zweite Fassung | Mit Reserveprüfung |
|---|---:|---:|---:|
| Vorzeitige Leerstände | 6.359 | 4.431 | 2.503 |
| Nullwerte auf den inneren 80 % des Weges | 11.354 | 14.234 | 8.004 |
| E-Rückpulse | 183 | 159 | 161 |

Gegenüber #304 dauern die 612 Versuche in Summe 0,28 % länger. Alle erreichen 731 X-Schritte und netto 49 E-Schritte. In 76 der 612 Fälle gibt es mehr Leerstände, in 90 mehr Nullwerte und in einem einen zusätzlichen E-Rückpuls. Bei Zweiergruppen mit 25 ms Abstand und 150 ms Zusatzpause steigen die Leerstände von fünf auf 30. Das bleibt ein offener Fall. Die 6.891 Ergebnisse mit Vorfüllung bleiben gegenüber der zweiten Fassung exakt gleich. Die [Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/5c60299d465175aa7c8cf62cd0c41b6a61c25957/tools/task0032-compare-flow.py) liest für diesen Vergleich im Modus startup pro Stand die Datei startup.jsonl.
