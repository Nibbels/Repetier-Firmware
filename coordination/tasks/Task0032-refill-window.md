# Task0032 · Nachschub bei kurzen und wechselnden Wegen

[#305](https://github.com/Nibbels/Repetier-Firmware/pull/305) ist auf [3f93190b](https://github.com/Nibbels/Repetier-Firmware/commit/3f93190bb518096c79cf6f79a84b6de1cb41835e) in `ai-firmware-review` integriert und für die Weiterentwicklung geprüft. Grundlage ist [#304](Task0032-junction-search.md). Die Ergebnisse stammen aus dem Hostmodell und aus AVR-Simulationen. Tests am Drucker stehen aus. Die [Folgeprüfung auf #306](Task0032-paired-g1.md) behandelt die Zweiergruppen.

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

## Gelinkter RF1000 ohne Vorfüllung

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/100d9f308cb71a473fc92622ab318ebcf920c624/tools/task0032-refill-trace.py) lädt das zugehörige Native-Archiv mit festem ZIP-Digest und der exakten Commit-ID. Er vergleicht 196 Firmware-Eingaben je Quellbaum und verwendet den zugehörigen Beobachter. Warm gestartete Motoren, Advance L20 und laufender Timer ab dem ersten Befehl. Die Angebote sind vollständige Binary-V2-Frames zu absoluten Zeitpunkten. Die Firmware verarbeitet die Befehle und veröffentlicht die Quittungen. Ein Empfänger im Modell übernimmt die Ausgabe. UART, Heizlast, Display und andere Hauptschleifenarbeit sind hier ausgeklammert.

Vergleich der [Referenz #304](Task0032-junction-search.md) mit #305. Viermal 96 Bewegungen zu je 0,05 mm bei angeforderten 60 mm/s, dann separat ein Versuch mit sechs unterschiedlich langen Wegen. Leerstände zählen bis zur letzten Zulassung. Nullwerte bezeichnen die Sollrate beim X-Impuls. Nullwerte und Abstände beziehen sich auf die inneren 80 % des Weges. Die Laufzeit und E-Rückpulse umfassen den gesamten Versuch.

| Eingabe | Leerstände | Nullwerte | Längster X-Abstand innen in ms | E-Rückpulse | Laufzeit in ms |
|---|---:|---:|---:|---:|---:|
| Alle 25 ms | 0 → 0 | 5 → 0 | 7,60 → 3,97 | 0 → 0 | 2.793 → 2.813 |
| Alle 50 ms | 47 → 1 | 77 → 0 | 27,17 → 8,03 | 0 → 0 | 4.789 → 5.669 |
| Vierergruppen mit 15 ms Abstand und 80 ms Zusatzpause | 2 → 2 | 6 → 6 | 10,58 → 10,58 | 0 → 0 | 3.858 → 3.858 |
| Schnellstmöglich | 0 → 0 | 0 → 0 | 0,778 → 0,778 | 4 → 4 | 388 → 392 |
| Wechsel von zwei auf 64 Schritte | 1 → 1 | 2 → 2 | 3,06 → 4,57 | 11 → 0 | 287 → 748 |

Jeder der vier längeren Versuche endet bei 731 X-Schritten und netto 49 E-Schritten. Bei 50 ms sinkt der Variationskoeffizient der inneren X-Abstände von 82,47 % auf 5,52 %. Dafür dauert der gesamte Lauf rund 18,4 % länger. Mit Anlauf und Ende steigt der größte Einzelabstand dort von 27,17 auf 29,23 ms. Bei schneller Versorgung steigt die innere Streuung von 15,89 % auf 17,47 %. Im Viererfall bleibt sie bei 13,57 %. Die beiden verbleibenden Leerstände im Viererfall sind weiterhin ein Ansatzpunkt.

Der letzte Versuch bietet die sechs Befehle bei 0, 80, 150, 154, 158 und 162 ms an. Auf die ersten beiden kurzen Wege folgen viermal 64 Schritte. Vor dem ersten langen Weg ist die Queue tatsächlich leer. Die vier Obergrenzen fallen von 1.946, 3.210, 4.096 und 4.752 auf jeweils 448 Schritte/s. Die Streuung der inneren Abstände sinkt dabei von 82,93 % auf 13,46 %. Der Endsaldo bleibt bei 260 X-Schritten und netto 17 E-Schritten. Der [reguläre Test](../../tools/task0044/task0044-timed-admission.py) prüft zusätzlich die getrennte 110-ms-Folge mit angehaltenem Timer während der ersten zwei Zulassungen sowie den Viererfall.

## Flash und Nachweise

Der [erste Versuch mit der Reserveprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50661497327/job/156325100619) erhielt für RF2000 keine zulässige Aufteilung mit beiden 256-Byte-Abständen. Der zugehörige Canonical-Lauf #2967 wurde durch den Nachfolger abgelöst. Die Durchsicht ergab keinen zweiten aktiven Nachschubfilter und keine verbliebenen Pfade für die bereits entfernten Filamentprogramme, PrintUsage oder DblFq. Keine weitere Funktion und kein Warntext musste entfallen. Die endgültige Fassung schreibt nur unvollständige Fenster zurück. Beim Abschluss kann ein einzelnes Intervall wegen der Obergrenze von 64 Schritten ausschließlich ein früher Anfangswert sein. Die Intervallzahl reicht daher auch nach der Division für diese Entscheidung. Alle 7.503 Hostzeilen stimmen mit der Filterregel vor dem Umbau überein.

| Board | Flash in Byte | Frei bis 253.952 | Statisches SRAM | Bedingt frei nach Stapelansatz |
|---|---:|---:|---:|---:|
| RF1000 | 246.646 | 7.306 | 5.590 | 787 |
| RF2000 | 253.656 | 296 | 5.722 | 640 |
| RF2000v2 | 253.616 | 336 | 5.742 | 620 |
| RF2000-X44 | 248.448 | 5.504 | 5.590 | 774 |

Die drei regulären 1.000er-Folgen auf RF1000 ergeben 15,394 mm/s gerade, 18,766 mm/s gemischt und 14,222 mm/s auf der langen Diagonale. Keine Nullwerte im Messfenster. 15, 30 und 790 Täler nach 18, 28 und 790 auf #304. Die E-Salden 512, 668 und 512 sowie die Rückpulse 3, 3 und 17 bleiben gleich.

Die [Bildprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/e7fc255a8086e1a67398cc7a0c63af2247d7738e/tools/task0032-junction-images.py) erlaubt gegenüber #2962 nur die zwei geprüften Änderungen unter den 200 Sketch-Eingaben. Alle 135 Übergänge je Board liefern dieselben Resultatbits und ganzzahligen Raten. Die 117 direkten Register-Schreibstellen je Board stimmen nach Zuordnung der beiden bekannten internen Funktionsnamen überein. Je sechs Negativkontrollen scheitern wie vorgesehen. Die bedingten Reserven sind keine globale Stapelgarantie. Indirekte Zugriffe über Zeiger bleiben offen. P0 unverändert bei 19/48. H1 bis H4 bleiben offen.

## Zweiergruppen mit langer Pause

Der [RF1000-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/02d8f409ddb69367f67d68fda4622bfa90373aef/tools/task0032-refill-trace.py) erweitert den Versuch ohne Vorfüllung um 96 G1 mit 25 ms Abstand und einer Zusatzpause nach jedem zweiten Befehl. Die Angebote bei 150 ms Zusatzpause liegen bei 0, 25, 200, 225 ms usw. Die anderen elf Zusatzpausen betragen 120, 125, 130, 140, 160, 170, 175, 180, 190, 200 und 250 ms. Die Fallnamen beginnen mit `two25plus`, gefolgt von der Pause in ms. Für die Referenz dienen die Programme von #1400, für die Änderung die von #1404. Beide Bestände stimmen jeweils mit denen des anderen geprüften Ereignisses überein.

Bei 150 ms bleiben auf #304 nach dem letzten Angebot über eine Sekunde Arbeit übrig. Für diese zwölf Versuche lässt der Prüfer deshalb vor dem normalen Abschluss die geplanten Bewegungen bis auf höchstens drei ablaufen. Eine zweite Auswertung mit zehn Sekunden Gesamtauslauf statt dieser Trennung liefert für alle 24 Läufe dieselben Messwerte. Die 731 X-Schritte und netto 49 E-Schritte bleiben erhalten.

| Zusatzpause | Leerstände #304 → #305 | Nullwerte innen | 99. Perzentil innen in ms | Größter X-Abstand gesamt in ms | Laufzeit in s |
|---|---:|---:|---:|---:|---:|
| 120 ms | 5 → 23 | 5 → 66 | 25,68 → 84,05 | 152,02 → 116,03 | 9,43 → 8,42 |
| 150 ms | 5 → 25 | 5 → 72 | 29,89 → 103,99 | 186,05 → 146,04 | 10,98 → 9,82 |
| 175 ms | 5 → 29 | 5 → 74 | 33,94 → 126,04 | 215,04 → 170,99 | 12,45 → 11,06 |
| 200 ms | 10 → 24 | 24 → 48 | 100,64 → 209,24 | 244,81 → 243,48 | 12,06 → 11,96 |
| 250 ms | 47 → 47 | 77 → 77 | 264,51 → 264,51 | 264,84 → 264,84 | 14,19 → 14,19 |

Bis einschließlich 200 ms steigen in allen elf geprüften Fällen die Leerstände und das innere 99. Perzentil. Gleichzeitig verkürzt sich der einzelne größte Abstand. Bei 150 ms wächst die gesamte Leerlaufzeit vor dem letzten Befehl von 0,64 auf 1,43 s. Die frühere Gesamtankunft am Ziel verdeckt die häufigeren Unterbrechungen.

Im 150-ms-Beispiel ergibt die erste Messung auf #305 291 Schritte/s. Beim zehnten Befehl liegen acht Intervalle mit insgesamt 61 Schritten in rund 800 ms vor. Obwohl nur etwa 76 Schritte/s nachkommen, setzt die schrittweise Korrektur den Schätzwert erst auf 238, danach auf 198, 168, 145 und 128. Erst ab dem 59. Befehl sind es weniger als 110. Die Messung erklärt, warum sich das Verhalten auch nach dem Anlauf wiederholt.

## Heizlast, voller Puffer und Übertragungsfehler

Der [gleiche Versuchsaufbau](Task0032-junction-search.md#heizlast-und-serieller-betrieb) vergleicht #303, #304 und #305. Alle vier Boards durchlaufen je 256 G1 mit 0,0625 mm bei angeforderten 75 mm/s sowie je 256 G1 mit 0,11 und 0,2 mm bei angeforderten 100 mm/s. Bei freiem Hostkredit sendet die Leitung mit 250.000 Baud, ein Byte alle 640 CPU-Takte. Der Name v2-20k bezeichnet die zweite Geometrie. Der Drucker muss dauerhaft so viele Befehle verarbeiten können, wie er auf dem jeweiligen Weg tatsächlich verbraucht.

Die [Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/e7fc255a8086e1a67398cc7a0c63af2247d7738e/tools/task0032-compare-flow.py) gibt jeder der zwölf Fahrten dasselbe Gewicht. Das Geschwindigkeitsfenster umfasst N17 bis N269, die CPU-Messung N79 bis N206. Die Streuung der Geschwindigkeit ist die Standardabweichung der Geschwindigkeiten über je acht aufeinanderfolgende G1 geteilt durch deren Mittelwert pro Fahrt. Das misst Schwankungen entlang der Bahn. Mechanische Schwingungen lassen sich daraus allein nicht bestimmen.

| Mittel der Fahrten, soweit keine Summe angegeben | #303 | #304 | #305 |
|---|---:|---:|---:|
| X-Geschwindigkeit in mm/s | 21,868 | 21,962 | 22,250 |
| Langsamste acht G1 in mm/s | 14,558 | 14,559 | 14,557 |
| Streuung der Geschwindigkeit über acht G1 | 6,865 % | 6,741 % | 5,073 % |
| Streuung der X-Flankenabstände | 13,946 % | 13,966 % | 13,426 % |
| 99. Perzentil der X-Abstände in µs | 576,86 | 576,28 | 576,02 |
| Größter X-Abstand in µs | 713,48 | 713,76 | 712,13 |
| E-Rückpulse mit Anfang und Ende, Summe | 77 | 75 | 75 |
| G1 ohne Wartefunktion, Takte für 128 Befehle | 3.865.611 | 3.826.373 | 3.827.318 |
| Davon Lookahead, Takte | 1.030.781 | 991.424 | 991.637 |
| Verstrichene Takte im CPU-Fenster | 10.824.299 | 10.787.827 | 10.856.558 |

Gegenüber #303 sinkt die mittlere Geschwindigkeitsstreuung relativ um 26,1 %. Acht der zwölf Fahrten verbessern sich. Die größte Verschlechterung beträgt relativ 6,03 %. Gegenüber #304 verbessern sich sechs Fahrten, der Mittelwert sinkt relativ um 24,7 %. Über alle zwölf Tests steigt die mittlere Geschwindigkeit gegenüber #303 um 1,75 %, in zwei Fällen sinkt sie um bis zu 0,183 %. Alle zwölf brauchen weniger G1-Rechenzeit als auf #303. Die verstrichene Zeit im CPU-Fenster steigt im Mittel um 0,30 %. Auf RF2000 bei 0,0625 mm brauchen 128 G1 ohne Warten 3.836.020 Takte. Für 75 mm/s stünden nur 1.706.666 zur Verfügung. In allen zwölf Fällen bleiben die Wege, E-Reste und Endsalden erhalten. Keine verfrühte X-Flanke, keine Überschreitung der geplanten Höchstrate und kein Leerstand vor dem Auslauf.

**Rückmeldung an den Host.** 67.584 Bytes, 3.072 Quittungen in der erwarteten Reihenfolge, höchstens 110 von 127 Bytes ausstehend. In den acht Fahrten mit den kürzeren Wegen warten 648 von 2.048 Aufrufen auf einen freien Platz, bis zu 500.646 Takte (31,29 ms). Die Quittung für den angenommenen Befehl liegt dann bereits vor. Die nächste folgt erst nach dem Warten. Größter Abstand der Quittungen in diesen acht Fahrten 36,088 ms. Über alle zwölf vergehen vom Ende eines Frames bis zur eigenen Quittung höchstens 115,83 ms. Der [reguläre Fehlertest](../../tests/serial-recovery.inc) prüft separat die volle 40er-Queue und beide Befehlsplätze, `busy`, N1 bis N7 jeweils einmal, `Resend:3` nach beschädigtem N3, 31 Nullbytes und Wiederaufnahme sowie DOR und M112 beim Warten. Eine Quittung bestätigt die Annahme.

**Interrupts und Extrusion.** Die geringste beobachtete Reserve bis zum übernächsten Byte beträgt 294 Takte nach 132 und 136. Längste beobachtete Zeit bis zum Lesen von UDR 986 Takte, längste zusammenhängende Interruptsperre im Vordergrund 689 Takte. Auf #305 fiel kein Sendeschluss mit dem Schreiben zusammen. Die [UART-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/e7fc255a8086e1a67398cc7a0c63af2247d7738e/tools/task0032-uart-marker.py) umfasst acht Programme, 622.080 Ringkonstellationen und 65.536 geordnete Fehlerpaare. Der offene E-Saldo bleibt zwischen −2 und +2 bei Spitzenvorlauf 17. Mindestens zwei Schritte gleichen Vorzeichens liegen höchstens 5.848 Takte am Stück an, genau einer bis zu 3.645.213 Takte. Alle 3.072 Segmente erfüllen beide [Bedingungen für gemischte Extrusionsfolgen](Task0032-junction-search.md#gemischte-extrusionsfolgen). Die beobachteten Zeiten sind keine allgemeinen Obergrenzen.

## Prüfstand und Herkunft

| Ereignis | Geprüfter Commit | Canonical | Native/CMake | Simulation |
|---|---|---|---|---|
| [PR #305](https://github.com/Nibbels/Repetier-Firmware/pull/305), Kopf [3e912bad](https://github.com/Nibbels/Repetier-Firmware/commit/3e912bad08dd770c779127629c29d418f35e5b5a) | [a7355261](https://github.com/Nibbels/Repetier-Firmware/commit/a7355261de652fdf140f37fff2fe000dc4ca0934) | [#2968](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50662408440/job/156328031414) | [#1404](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50662408374/job/156327926828) | [#1924](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50662408468/job/156327927555) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50662408468/job/156327927978) |
| Push ai-firmware-review | [3f93190b](https://github.com/Nibbels/Repetier-Firmware/commit/3f93190bb518096c79cf6f79a84b6de1cb41835e) | [#2969](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50670172411/job/156352191163) | [#1405](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50670172476/job/156352191737) | [#1925](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50670172420/job/156352191700) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50670172420/job/156352192129) |

Beide Ereignisse sind grün. Eltern `1fa3f5aab97491c408dea578ddb31a28df020e7a` und `3e912bad08dd770c779127629c29d418f35e5b5a`, Baum `489da36fdd1d1441355b478a66b2b80dadd4baac`. Die aktiven Zusatzprüfungen decken archivierte Kosten und den Taktvergleich ab. Die Kennung in beiden Archivberichten und der Canonical-Digest im Paarvergleich stimmen je Ereignis. Die Bewegungsmessungen auf dem Testmerge gelten für dieselben acht Programme auf der Integration. Alle 16 ELF- und HEX-Prüfsummen wurden einzeln verglichen.

| Board und Programm | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 Repetier.ino.elf | `7d858dbcdcb4054c1f733dae09d9cce22ad6db22ef83df4ba68c03867cd99db2` | `d91b72d691148d17c6a3a3ed8c12b6359230ca3e0b1677c8a5b216ad97a46d4d` |
| RF1000 Repetier.ino.hex | `5348c62054545504846397aa254e67bdabe25fc250c40e34563beed57435a9fa` | `a3e0b2d00b341f55b0a13e8d28789bc8f1228671fc82474414ae78c2f1e75c0e` |
| RF2000 Repetier.ino.elf | `a86729ee8090443e7b5dae4ee36cfdfa179495b35b649a3e337500234c154a36` | `037f0b4cdc75b068b627a4607245734208db5134bbcb9725013c5ba403be85eb` |
| RF2000 Repetier.ino.hex | `4587e920ccb5b5c67cbddeb8fa5ad63425c169af74a0c96b630ae529de8f13c2` | `585358eec6f612a08fe007667555260ce2271d98b2007f1aaad0f02d301eaa86` |
| RF2000v2 Repetier.ino.elf | `9c409bb4082b92cf1164329fc34cde73d9b2129d1ea4860dcde20e16df5553a1` | `92c7d3581d245148facb6d093499e378fb809c04642e72982000c577039dec50` |
| RF2000v2 Repetier.ino.hex | `5b0a65438eb9325b5633c8a15a70add251d51ba3e007349841807f3693be84cb` | `97684e9935d1a6887cd21ce6ae284f0e5d51657ebdeddf1aca9869708fc281b8` |
| RF2000-X44 Repetier.ino.elf | `6198c91c30b0942917fb4cc8fa61bfc0c223ffc21ed60a002527551f0128d8aa` | `62d7b92fdbd5cbf8a78a33abfb1f0906561f9ce6ee9e5b4efdabb1ac9a08b132` |
| RF2000-X44 Repetier.ino.hex | `e28fc11ba88c9512008e1692071af474872c7066542efea6eb86a98587baee4c` | `123e96030728f12c1474f0776439232353edc5646465a5ce33fa5473b37b4a5d` |

Nur die Integrationsarchive liegen unter `Repetier-Firmware-Archive/new-evidence/Task0032/`. Die Rücklesung bestätigt jeweils Bytezahl und SHA-256. Die Testmerge-Archive sind nur über ihre Herkunft dokumentiert.

| Ereignis und Datei | Bytes | SHA-256 | Rücklesung |
|---|---:|---|---|
| [PR #2968 · 17382424325](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50662408440/artifacts/17382424325) | 90118711 | `4005060f14f6d4b1a4b3fc3e31de6a1d038cf4c176dc46aed472dca8398e737b` | – |
| [PR #1404 · 17383147177](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50662408374/artifacts/17383147177) | 31457220 | `2fd15c02e229ff45adc61a9ee3cebf7743daeb283a64e4cc34b62c68346a7f7c` | – |
| [canonical-2969-3f93190b-artifact-17385313702.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50670172411/artifacts/17385313702) | 90118448 | `173729f86c72890dc4aef8e26b70bfead87149eab1a0fd00985bace3ed97e449` | 50674687833 |
| [native-1405-3f93190b-artifact-17384929639.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50670172476/artifacts/17384929639) | 31457035 | `9c0a10d4f2ef5429b34c3473d0e0f72980d820d33c40d7915eb41dd06bc90d61` | 50674769735 |
