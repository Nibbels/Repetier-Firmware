# N57 → N59 · die zweite Prüfung im laufenden Druck

**Ein vollständig quittierter G1 und eine positive erste Prüfung reichen
nicht aus. Eine Veröffentlichung des Bewegungsplatzes erst nach Entnahme
N55 kann trotzdem rechtzeitig sein.** Zwei Abläufe ab Reset zeigen beide
Richtungen. RF2000-X44, c48c392c, Native #1436. Die Startzeiten von
N58 sind Vorgaben im [Fünfermodell](refill.md). Keine reale Messung
am Server. Die Ergebnisse reichen über N59, nicht bis zum Druckende.

## Drei Starts nahe der Entscheidung

Zeitnull der Tabelle ist einheitlich der Takt **144.000.000** ab Reset.
Alle Spalten in CPU-Takten bei 16 MHz. Die letzte Zeile ist eine
Belegung, keine Zeit. I ist die Timer1-Auswahl, W die Entnahme von N55.

| Ereignis | A | B | C |
|---|---:|---:|---:|
| Erstes Startbit N58 M105 | 42.000 | 46.000 | 50.000 |
| N59 vollständig auf dem Draht | 58.640 | 62.640 | 66.640 |
| Letztes Byte von N59 im Ring | 58.695 | 62.695 | 66.695 |
| Letztes Byte von N59 entnommen | 109.353 | 106.926 | 110.794 |
| Aufnahme N59 in Befehls-FIFO | 110.578 | 108.389 | 112.339 |
| Veröffentlichung ok 59 | 111.625 | 109.933 | 113.883 |
| Aufruf G1 | 112.986 | 111.803 | 115.753 |
| LF59 fertig auf dem Draht | 120.311 | 117.892 | 122.994 |
| Erste Prüfung N59 | 137.420 | 136.089 | 140.118 |
| Zweite Prüfung N59 | 147.339 | 145.675 | 155.589 |
| I | 147.363 | 147.393 | 147.521 |
| W | 148.560 | 148.590 | 148.718 |
| N59 in Bewegungsqueue veröffentlicht | 153.132 | 146.404 | 155.823 |
| Restliche Vordergrundtakte bis I ab zweiter Prüfung | 24 | 1.385 | −2.252 |
| Abstand letzter X-Schritt N57 zum ersten von N59 | 5.228 | 4.926 | 49.482 |
| Bewegungsplätze nach N57 | 27 | 28 | 31 |

**Start +42.000.** Beide Prüfungen sehen drei Plätze. Bei der zweiten
Prüfung steht der positive Paarwert 6.009 im Registerpaar. Die
[19 eigenen Takte](planner.md) bis zur Wiederherstellung von SREG
liegen innerhalb der 24 verbleibenden Takte. Timer1 wird ausgewählt,
N55 entnommen und die Queue enthält zwei Plätze. Die Veröffentlichung
erfolgt 4.572 Takte nach W, aber lange vor der Entnahme N56 bei
145.370.576. Der Anschluss bleibt gültig. Zwischen den beiden
STEP-Aufrufen ist kein eigener Aktivierungsaufruf. Die 24 Takte sind
kein zulässiger zusätzlicher Sendeverzug.

**Start +46.000.** Trotz 4.000 Takten späterem Beginn erfolgt die
FIFO-Aufnahme 2.189 Takte früher als in der ersten Spalte. Schon
die M105-Annahme verschiebt sich von +56.487 auf +54.014. Ein
konstantes Zeitbudget vom Drahtende bis zur Prüfung würde diese
Verschiebung verfehlen. Die 84 zusätzlichen Zeichen zwischen beiden
Quittungen sind in allen drei Spalten gleich.

**Start +50.000.** LF59 ist bereits 24.527 Takte vor I beendet.
Die erste Prüfung sieht drei Plätze, 7.403 Takte vor I. Bei der
zweiten sind nur noch zwei Plätze belegt. Der vorbereitete Wert
6.009 wird verworfen. Die beiden Messpunkte im Rücksetzpfad werden bei +155.594
und +155.598 erreicht. Von I bis zur zweiten Prüfung vergehen
8.068 Takte, davon 2.252 im Vordergrund. Das ist der beobachtete
Abstand zur Prüfung, keine hinreichende Verkürzung für den positiven
Pfad. Der [gesonderte Aktivierungsaufruf](planner_refill.md) liegt
zwischen den beiden STEP-Aufrufen. Der Auslauf ist im aktuellen
Verfahren stationär, trotz 31 verbleibender Plätze nach N57.
Kein UART-Verlust, kein leerer Bewegungsring an diesem Übergang,
keine Aussage über die mechanische Geschwindigkeit.

## Nachprüfung

[Aufnahme](nearby.py) wie [refill](refill.md) als Modul
`parallel.c.nearby` mit Bauweg native und eigenem Ausgabeordner.
Vorlauf ab Reset, Aufteilung an der Befehlsgrenze 143.999.901 vor dem
frühesten Startbit. Abbruch jeweils an der ersten Grenze ab
147.100.000. [Auswertung](nearby_audit.py) als Modul
`parallel.c.nearby_audit` mit der vollständigen Datei 144000000 aus
refill und anschließend den kurzen Zahlen-Dateien. Die kurze Fahrt
144000000 stimmt in den aufgezeichneten Beobachtungen mit dem
entsprechenden Ausschnitt der vollständigen Fahrt überein. Aktive
Assertions. Die Dateien werden getrennt von Git erzeugt.

| Start ab Reset | SHA-256 der kurzen Spur einschließlich LF |
|---:|---|
| 144042000 | `c930a06c1db0d9bfb06d3f6fa196b8d36e00830d2b6ede1c97cf4619aa7efcc9` |
| 144046000 | `0575654458ef7914b7b44ea7bcf0de4292a08b49b7e52c30c1d60ea9a4d1afd5` |
| 144050000 | `652d31ef69d7dc3352026b3c275ef6a0fef835f66292154dd63858b749c9e6a2` |

## Alle elf Lagen

Der letzte Prüfschritt bei Übergabe aller elf kurzen Dateien vergleicht
die Kombination der einzelnen SHA-256 in aufsteigender Startreihenfolge.
Die elf Roh-Hashes werden als je 32 Bytes verkettet und erneut mit
SHA-256 geprüft. Ergebnis
`118b86424ac426eb0fa559b1182c3477db4c6f4d0744011fae0c268ae2cc915a`.

Wieder Takte ab 144.000.000. Die letzte Spalte zählt nur den
Vordergrund zwischen entscheidender Prüfung und I. Bei Ablehnung
zählt sie ab I bis zum ersten oder zweiten Versuch, mit Minuszeichen.

| Start N58 | LF59 | I | Entscheidung | Vordergrund |
|---:|---:|---:|---|---:|
| 0 | 75.781 | 149.042 | Anschluss | 33.162 |
| 24.000 | 99.519 | 147.884 | Anschluss | 14.693 |
| 30.000 | 106.789 | 147.358 | Anschluss | 9.763 |
| 34.000 | 110.056 | 147.396 | Anschluss | 7.542 |
| 38.000 | 115.869 | 147.533 | Anschluss | 3.959 |
| 42.000 | 120.311 | 147.363 | Anschluss | 24 |
| 46.000 | 117.892 | 147.393 | Anschluss | 1.385 |
| 50.000 | 122.994 | 147.521 | zweite Prüfung abgelehnt | −2.252 |
| 55.000 | 131.428 | 147.249 | zweite Prüfung abgelehnt | −5.959 |
| 60.000 | 136.999 | 147.322 | erste Prüfung abgelehnt | −1.964 |
| 74.000 | 149.989 | 147.082 | erste Prüfung abgelehnt | −10.078 |

In allen elf Fällen gelangt N59 vor I in die Befehls-FIFO. Das
vollständige ok liegt in zehn Fällen vor I, darunter drei ohne
Anschluss. Bei allen vier Ablehnungen bleiben nach N57 noch 31
Bewegungsplätze belegt. Zwischen den gemessenen Startzeiten besteht
kein Nachweis für weitere Lagen. Die Zahlen sind keine Häufigkeiten
für den Betrieb am Drucker.
