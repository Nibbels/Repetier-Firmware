# Task0032 · Umgekehrte Vorschubwirkung bei geringer Belegung

Stand 21. Dezember 2026 auf [#2977 und #1413](Task0032-filter.md). Die sieben untersuchten Ersatzregeln bleiben im Diagnosezweig. Das Verhalten der Firmware ist unverändert. Ziel ist eine monotone Antwort auf den Vorschub bei gleichem Weg und gleichem Nachschubzustand. Gleichzeitig müssen langsame Anlieferung und unregelmäßige Schübe ohne zusätzliche harte Einbrüche beherrschbar bleiben.

## Reproduktion mit dem RF1000

[Der native Test](https://github.com/Nibbels/Repetier-Firmware/blob/f433b692148168e4abee97631caff1d5edaeb7da/tools/task0032-pace-avr.py) spielt 24 Fälle mit vollständigen Binary-V2-Befehlen, 8 oder 16 X-Schritten, zwei E-Basisschritten je G1 und Advance 20 ein. Der Drucker ist referenziert, die Motoren sind bereit, die Ruhefrist ist noch nicht abgelaufen. Vor dem untersuchten G1 stehen null, eine oder zwei gleich lange Fahrten mit F3600. Der Nachschubbegrenzer greift in diesen Fällen nicht ein. Der AVR-Simulator führt Timer1 und Timer0 einschließlich Überlauf aus. Leitung, echte TX-Zeiten, Heizung, DMS und Anzeige sind ausgeklammert.

Die Tabelle zeigt bei acht X-Schritten die vorbereitete Obergrenze in Primärschritten/s und die **Zeit zwischen erster und letzter X-Flanke** aus sieben gemessenen Intervallen. Die Wartezeit vor der ersten Flanke gehört nicht dazu.

| Vorher belegte Plätze | F240 · Grenze / Zeit | F600 · Grenze / Zeit | F3600 · Grenze / Zeit |
|---|---:|---:|---:|
| 0 | 387 / 20,97 ms | 219 / 36,83 ms | 177 / 45,48 ms |
| 1 | 474 / 17,18 ms | 384 / 21,14 ms | 347 / 23,35 ms |
| 2 | 512 / 15,92 ms | 512 / 15,92 ms | 512 / 15,92 ms |

Bei leerer Queue verlangt F3600 den 15-fachen Vorschub von F240. Die sieben Abstände dauern zusammen rund 2,17-mal so lange. Bei 16 Schritten fällt die Grenze von 775 bei F480 auf 368 bei F3600. Die Vergleichsgruppe mit zwei Plätzen bleibt bei 1.024. `--expect legacy` sichert die Reproduktion. `--expect monotone` verlangt eine nicht fallende Grenze bei steigendem F.

## Ursache

Für die angeforderte Dauer `t` unter `T = 250.000` CPU-Takten und weniger als zehn Einträge verwendet [paceShortMove](../../Repetier/MotionPlanner.cpp) die Dauer `t + (T − t) × 3 / (Belegung + 1)`. Die Zeitkonstante T entspricht bei 16 MHz genau 15,625 ms. Die UART-Baudrate hat mit diesem Zahlenwert nichts zu tun.

| Belegung | Dauer nach der Streckung |
|---|---|
| 0 | `3T − 2t` |
| 1 | `1,5T − 0,5t` |
| 2 | `T` |

Bei null und einem Eintrag fällt die Dauer mit wachsender Anforderungszeit. Die Formel kann so eine langsamere Anforderung schneller fahren lassen als die schnellere. Eine Mindestdauer, die den bisherigen Schutz bei sehr schnellem Vorschub beibehält, verlängert zwangsläufig auch einige zuvor langsam angeforderte Bewegungen. Die unabhängigen Achslimits und die Nachschubmessung können den Effekt überlagern.

## Ersatzregeln im idealisierten Host

[Der Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/ddab44418146edfc06d79419d2d18d09d4cf6fd1/tools/task0032-pace-floor.py) ändert ausschließlich gewöhnliche Hostbewegungen mit X oder Y als Hauptachse, ohne Z, mit 2 bis 64 Primärschritten und null oder einem Eintrag. Er wählt die längere Dauer aus Anforderung und einem vom aktuellen F unabhängigen Mindestwert. Für die drei konstanten Varianten wird die bisherige Formel bei T, T/2 oder null ausgewertet. Für die weiteren vier Varianten dient die Schrittzahl mal einer, zwei, drei oder vier Mindestperioden von 512 Takten als Eingabe. Das sind Rechenwerte für die Bremse. Die realen Schrittperioden folgen aus der Planung.

Je Regel 6.891 allgemeine Fälle, 612 Starts, 8.400 Schübe und 2.240 Angebote aus dem [Filtervergleich](Task0032-filter.md). Alle 18.143 Endpositionen für X und E stimmen paarweise. Die Zählfenster für Nullziele unterscheiden sich je Gruppe. Die folgende Tabelle zählt deshalb Fälle mit Verschlechterung gegenüber dem unveränderten Stand. Jeder Fall zählt je Spalte höchstens einmal. Die drei regulären [Mischprofile](../../research/task0044-lookahead/mixed_refill.py) werden separat mit unveränderten Grenzen geprüft.

| Eingabe für die Zeitformel | Mehr Leerläufe | Mehr Nullziele | Mehr Rückpulse | Größter Zeitverlust | Mischprofile |
|---|---:|---:|---:|---:|---|
| T | 5.343 | 2.670 | 5.217 | 33,44 % | Blockwechsel verfehlt |
| T/2 | 2.209 | 1.939 | 2.161 | 34,06 % | Blockwechsel verfehlt |
| 0 | 142 | 573 | 359 | 29,07 % | Wechselprofil verfehlt |
| 512 × Schritte | 113 | 545 | 259 | 29,04 % | bestanden |
| 1.024 × Schritte | 77 | 332 | 201 | 29,02 % | bestanden |
| 1.536 × Schritte | 43 | 184 | 346 | 28,99 % | bestanden |
| 2.048 × Schritte | 187 | 475 | 850 | 11,31 % | Blockwechsel verfehlt |

Das Ändern der Zeitformel berührt auch den [Quellennachweis zur Nachlieferung](../../tests/task0032-refill-arrival.py) und die [Berechnung der G1-Perioden](../../tools/task0032/g1_period_scope.py). Beide wiesen die versuchsweise Obergrenze mit Eingabe null bereits beim Quellvergleich ab. Die Prüfungen und ihre Grenzwerte bleiben bestehen.

## Warum ein glatterer Lauf länger dauern kann

Bei 96 G1 mit 16 X-Schritten, F3600, 4 ms Abstand und 80 ms zusätzlich nach jeweils zwei Befehlen fällt im idealisierten Modell die Zeit vom Ende der zweiten Fahrt bis zur dritten Ankunft von 212.690 auf 159.600 Takte, wenn 512 × Schritte eingesetzt wird. Die Ruhefrist liegt in diesem Ablauf bei 208.000 Takten. Im ersten Fall warten vier Anlaufeinträge. Im zweiten beginnt die Nachschubmessung bei 16 Schritten in 84 ms mit 190 Schritten/s. Die acht folgenden Intervalle liefern 128 Schritte in 352 ms und damit 363 Schritte/s. Der Anstieg um ein Achtel der Differenz holt diesen Abstand nur langsam auf.

Bei der letzten Veröffentlichung sind noch 24 statt neun Einträge belegt. Die Leerläufe fallen von fünf auf einen, die inneren Nullziele von zwölf auf null und die E-Rückpulse von acht auf null. Die Bewegungszeit wächst jedoch von 77.892.798 auf 100.513.191 Takte.

[Zwei Änderungen der Nachschubmessung](https://github.com/Nibbels/Repetier-Firmware/blob/7c1dc1518a6dc0fa551344f10aa8a2cc590bd140/tools/task0032-pace-floor.py) wurden ebenfalls verworfen.

- Wird das verworfene schnelle erste Intervall ohne Veröffentlichung einer Startrate in das folgende Fenster übernommen, sinkt die Laufzeit im 80-ms-Fall auf 78.324.258 Takte. Sechs innere Nullziele kehren zurück. Bei 64 ms Zusatzpause entstehen drei Leerläufe, zwölf innere Nullziele und vier zusätzliche Rückpulse gegenüber der 512er-Regel. Diese Gegenprobe gilt auch für das Beibehalten des Intervalls mit der bisherigen Zeitformel.
- Die halbe positive Differenz nach acht Intervallen bei vier bis 13 Einträgen bringt den 80-ms-Fall auf 85.354.466 Takte. Mit zusätzlicher Begrenzung auf 3/16 werden es 87.166.608 Takte. Das Wechselprofil erreicht dabei 32 beziehungsweise 31 Rückpulse statt höchstens 29. Beide Änderungen verfehlen die Grenze auch ohne Änderung der Zeitformel.

## Prüfung mit weiteren Vorschüben und AVR-Zeiten

[2.880 zusätzliche Hostfälle](https://github.com/Nibbels/Repetier-Firmware/blob/2fdfac3cb5cfe5966416ff68aa0d5478dadfcc32/tools/task0032-pace-feed.py) variieren F240, F600, F1200, F2400, F6000 und F9000. Die 1.536er-Regel senkt die Summen der Leerläufe von 3.793 auf 3.637 und der Rückpulse von 20.378 auf 17.908. Die inneren Nullziele steigen dennoch in 294 Fällen. Besonders ungünstig sind 38 X-Schritte bei F600 und 20 ms Abstand mit 150 ms Zusatzpause nach jeweils acht G1.

[Der native Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/a3d99d948341caf014936c8f5bea21e558178bf4/tools/task0032-pace-pairs.py) trennt die Zeit ab dem vorigen Angebot von der Zeit ab der vorigen Veröffentlichung. Nur die Referenz mit `FLOOR_TICKS = 0` ist ein unveränderter Programmlauf. Die drei Projektionen ersetzen den Operanden der letzten Intervallteilung bei sehr geringer Belegung und kontrollieren die neue Geschwindigkeitsgrenze unabhängig. Die Rechnung der Ersatzregel kostet im Modell keine zusätzlichen Takte. Die folgenden Zeiten schließen die letzte Ausführung ein.

- Bei F3600 wurden fünf Schrittlängen mit beiden Zeitbasen verglichen. Daraus ergeben sich 40 Läufe einschließlich der drei Projektionen. Bei 16 X-Schritten und Zeit ab Angebot übernimmt schon das bestehende Bild den Wert 190. Die Dauer liegt zwischen 6,343 und 6,346 s. Bei Zeitmessung ab Veröffentlichung braucht die Referenz 5,127 s, die 512er-Regel 6,550 s. Die 1.536er-Regel behält in diesen zehn Vergleichen jeweils die Zahl der vorzeitigen Leerläufe, inneren Nullziele und E-Rückpulse bei.
- Bei 38 X-Schritten und F600 ist der erste Befehl bereits länger als T. Nur diese erste Bewegung wird bei leerer Queue vorbereitet. Die Referenz setzt 1.523 Schritte/s an. Die Projektionen liefern 855, 904 oder 960 Schritte/s. **Bei Zeitmessung ab Angebot steigen die inneren Nullziele von zwei auf 27 und die vorzeitigen Leerläufe von einem auf drei.** Die Gesamtdauer sinkt von 4,340 auf rund 3,955 s. Bei Zeitmessung ab Veröffentlichung entstehen in allen vier Läufen drei Leerläufe und 25 innere Nullziele. Für den Test `--slow` verwenden.

**Entscheidung.** Die Umkehr der Vorschubwirkung ist reproduziert und bleibt offen. Der nächste Versuch muss die Wirkung auf den ersten Messzeitpunkt und die Zeit bis zur Erholung berücksichtigen. Zur gemeinsamen Prüfung gehören die beiden Pausen von 64 und 80 ms, der Fall mit 38 Schritten bei F600, die [vierte Sendepause](Task0032-restart.md) und die bestehenden Start- und Mischprofile. Keine der hier verworfenen Varianten rechtfertigt einen weiteren vollständigen CI-Lauf.

## Warum die Pause übersehen wird

[Der erweiterte Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/3993b1325e717e483f85356fef1f0338b2ef4b7b/tools/task0032-pace-pairs.py) prüft beim Fall mit 38 X-Schritten die beiden Queue-Abfragen getrennt. Er verfolgt nach der Paarplanung den lesenden Zugriff bei `0x259fc` im nativen RF1000 von [#1414](Task0032-ci-runtime.md) und die folgende Millisekundenabfrage. Die Nachrechnung der Messfenster, Raten und Restschritte stimmt an allen 768 Veröffentlichungen der acht Läufe. Alle bisherigen Ergebnisfelder stimmen mit #1413 überein. Das gilt auch für die drei Projektionen je Zeitbasis, bei denen nur der Operand der Intervallteilung ausgetauscht wird.

Bei Zeit ab Angebot und 1.536 Takten pro Schritt als Eingabe für die Zeitformel liegt die Obergrenze des ersten G1 bei 960 statt 1.523 Schritten/s. Die nächste Bewegung ist wieder gleich schnell zugelassen. Schon bei N3 unterscheiden sich die Belegungen.

| Ereignis | Unverändertes Bild | Projektion |
|---|---|---|
| N2 bei 21 ms | Ein Platz, Startwert 1.900 verworfen | Ebenso |
| N3 bei 40 ms | Ein Platz, Startwert 2.000 verworfen, neuer Beginn bei 40 ms | Zwei Plätze, Beginn bleibt bei 21 ms |
| N8 bei 141 ms | Fünf Intervalle, 190 Schritte angesammelt | Sechs Intervalle, 228 Schritte in 120 ms ergeben 1.900 Schritte/s |
| N9 bei 311 ms | Sechs Intervalle, 228 Schritte in 271 ms ergeben 841 Schritte/s | Nächstes Fenster begonnen, 38 Schritte angesammelt |
| N10 bei 330 ms | Obergrenze mit Reserve 736 Schritte/s | Obergrenze 1.523 Schritte/s |

Der erste nicht verworfene Messwert entsteht auf unterschiedlichen Seiten der Sendepause. Bei N9 im unveränderten Programm sieht die Vorbereitung vier Einträge und `recordSupply` nur noch drei. Wer die frühere Belegung für die spätere Nachrechnung übernimmt, kann den Startwert falsch erklären. Mit Abstand ab Veröffentlichung haben beide Varianten drei Leerläufe und 25 innere Nullziele.

## Andere Grenzen für das Messfenster

[Die Versuche am Host](https://github.com/Nibbels/Repetier-Firmware/blob/f18c28d8fbdf121e405c430c15cd2bd2d0d063cc/tools/task0032-pace-floor.py) erlauben bis zu acht Intervalle mit insgesamt 512 Schritten. Der Quotient bleibt bis zur Sättigung bei 31.250 in 32 Bit. Bei 512 Schritten in 4 ms ergäben sich vorher 128.000. Die Anfangsmessung bei ein oder null Einträgen, der Ablauf nach 1.000 ms und die obere Intervallzahl bleiben erhalten. Nur die Auswertung beim Überschreiten von 192 Schritten ändert sich. Die Spalten zählen Fälle mit einer Zunahme gegenüber der Referenz. Das Zeitmaximum ist die größte relative Verlängerung eines Einzelfalls.

| Verlängerung über 192 Schritte | Mehr Leerläufe | Mehr Nullziele | Mehr Rückpulse | Größter Zeitverlust | Mischprofile |
|---|---:|---:|---:|---:|---|
| Immer bis acht Intervalle | 1.332 | 1.057 | 1.316 | 38,13 % | bestanden |
| Nur solange die Rate null ist | 1.094 | 1.016 | 1.164 | 7,77 % | Blockwechsel verfehlt |
| Nur mit bestehender Rate | 901 | 863 | 756 | 38,13 % | Blockwechsel verfehlt |
| Solange weniger als 500 ms vergangen sind | 691 | 597 | 647 | 38,13 % | bestanden |
| Solange weniger als 125 ms vergangen sind | 41 | 177 | 165 | 25,22 % | bestanden |
| Unter 125 ms und geänderte Zeitformel mit 1.536 Takten | 70 | 333 | 419 | 28,99 % | bestanden |

[Die Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/c704776cb39c79af1bf9d6577bcaa2f0aee0508a/tools/task0032-pace-report.py) prüft je Variante die Reihenfolge und die Endpositionen der 18.143 gemeinsamen Fälle. Sie zählt die 2.880 zusätzlichen Vorschubfälle getrennt. Sieben manipulierte Eingaben mit fehlenden, zusätzlichen oder veränderten Zeilen wurden abgewiesen. Zur Reproduktion die unten angegebenen Varianten mit `task0032-pace-floor.py` und `task0032-pace-feed.py` ausführen. Die Aufteilung der Ausgaben steht im Kopf von `task0032-pace-report.py`. Die Mischprofile separat über `mixed` ausführen. Referenz für das Testgerüst ist `4e487094`, für den Planer `f3eb2e0e`.

- **Ablauf.** Bei 126 ms pro Befehl ergeben acht Intervalle 1.008 ms. Die Messung kann vor ihrer Auswertung verfallen. Bei 64 Schritten, 80 ms Grundabstand und 200 ms zusätzlich nach vier Befehlen steigen mit `eight-reference` in 96 G1 die Leerläufe von fünf auf 95 und die Rückpulse von 15 auf 326. Auch `first-reference`, `tracked-reference` und `halfage-reference` verschlechtern einzelne Gruppen deutlich.
- **Kurzes Fenster.** Bei `short-reference` gibt es in den 2.880 Vorschubfällen insgesamt 3.579 statt 3.793 Leerläufe und 17.546 statt 20.378 Rückpulse. In den separaten 8.400 Schubfällen erzeugen 48 Schritte mit 1,1 ms Abstand und 100 ms zusätzlich nach jeweils fünf Angeboten jedoch 44 statt 13 Rückpulse. Bei 64 Schritten, 1,1 ms Abstand und 120 ms nach drei Angeboten steigen die inneren Nullziele von 15 auf 27.
- **Zusammenspiel.** Beim 38er-Fall ergibt `short-slot3` im idealisierten Host einen Leerlauf und drei innere Nullziele. `slot3` hat vier und 27, die Referenz einen und zwei. Das ist keine neue AVR-Messung. Im zusätzlichen Vorschubvergleich verursacht die Kombination in 324 Fällen mehr innere Nullziele als die Referenz.

**Folgerung.** Die zeitliche Begrenzung ist für weitere Untersuchungen interessant. Eine breitere Messung allein rechtfertigt keine Änderung. Insbesondere die Zweier-, Dreier- und Fünfergruppen sowie die Grenze zum Messablauf müssen erhalten bleiben. Die nächste Untersuchung sollte die Dauer bis zum Verbrauch der bereits vorbereiteten Bewegungen bei gleichem Füllstand variieren und die Schätzung des Hostnachschubs getrennt halten.

## Gleiche Belegung und gleicher Restweg

[Der Vergleich am nativen RF1000](https://github.com/Nibbels/Repetier-Firmware/blob/161c7af4c817733eb50d9ad28cc4c2fa2881a27d/tools/task0032-prefix-time.py) führt 20 Fälle auf dem unveränderten [Bild #1414](Task0032-ci-runtime.md) aus. Das Programm erwartet den Quellbaum, das native ZIP, dessen SHA-256 und den geprüften Commit. Es gelten die Eingangsbedingungen des ersten Versuchs mit Advance 20. Der letzte G1 hat immer acht X-Schritte bei F3600 und zwei E-Basisschritte. Die Einträge davor variieren in Länge, Fortschritt, Geschwindigkeit und Reihenfolge. Der Nachschubschätzer setzt keine Grenze. Alle Endpositionen und E-Salden stimmen nach dem Abschluss.

Die Zeiten beginnen beim Eintritt in die Vorbereitung des letzten G1. Der Restweg ergibt sich aus den noch ausstehenden X-Flanken. Das erste Nullziel ist die nächste X-Flanke mit Sollrate null. Die letzte Flanke der vorigen Befehle kann wesentlich später liegen. Ein Nullziel ist kein Nachweis eines mechanischen Stillstands.

| Weg vor dem letzten G1 | Offene X-Schritte | Bis zum ersten Nullziel | Bis zur letzten vorigen X-Flanke | Grenze des neuen G1 in Schritten/s |
|---|---:|---:|---:|---:|
| 8 bei F3600 | 8 | 55,650 ms | 55,650 ms | 347 |
| Ende von 512 bei F3600 | 8 | 8,379 ms | 8,379 ms | 347 |
| Ende von 512 bei F600 | 8 | 8,422 ms | 8,422 ms | 347 |
| 512 bei F3600 | 512 | 115,010 ms | 115,010 ms | 347 |
| 512 bei F600 | 512 | 361,864 ms | 361,864 ms | 347 |
| 8, dann 512 | 520 | 54,080 ms | 170,415 ms | 512 |
| 512, dann 8 | 520 | 113,411 ms | 142,634 ms | 512 |
| Viermal 8 | 32 | 50,389 ms | 110,080 ms | 822 |
| Dreimal 8, dann 512 | 536 | 50,380 ms | 208,240 ms | 822 |

Bei gleicher Belegung und gleichem Restweg kann sich die Zeit bis zum Nullziel um mehr als den Faktor sechs unterscheiden. Die neu geplante Acht-Schritt-Fahrt ist bereits auf 177 Schritte/s begrenzt. Die lange Fahrt mit F3600 hat eine Obergrenze von 9.142 und bremst vor dem Ende. Eine lange vierte Fahrt fügt hier rund 98 ms Gesamtzeit hinzu, während das erste Nullziel fast gleich liegt. Die zwei geschützten Übergänge liegen davor.

**Günstiger Vergleich.** Für eine einzelne Fahrt mit positiver Obergrenze `vMax` entspricht `rest > (vMax >> 5) + 1` einer nominalen Zeit von mehr als 31,25 ms, wenn man das möglicherweise schon angebrochene erste Intervall ausnimmt. Der Test vergleicht den Ausdruck für jede positive 16-Bit-Rate an fünf Stellen mit der Multiplikation in breiter Arithmetik. Die Grenze ist ein Versuchswert aus der [bisherigen Untersuchung](Task0032-horizon.md). Die Prüfung nutzt die beobachteten Flanken. Sie ist keine Laufzeitgarantie für gespeicherte Schrittzähler.

**Alter des Messwerts.** Bei 9.142 Schritten/s reichen rechnerisch 287 Restschritte für diesen Vergleich. Im Fall `crossing` sind bei der Vorbereitung genau 287 offen, bei Veröffentlichung nur noch 279. Dazwischen liegen 18.556 Takte. Das Ergebnis kippt von wahr auf falsch. Wegen der Bremsung dauert die Fahrt bei der Veröffentlichung tatsächlich noch 61,494 ms. Der Vergleich kann also vorsichtig ausfallen. Die Nachbarn `before` und `after` bleiben jeweils auf derselben Seite der Grenze.

Für eine mögliche Änderung die [durchgehende Fahrzeit](../../docs/motion-timing.md#querying-buffered-motion) nur bis zur nächsten Unterbrechung werten. Die Wirkung einer möglichen Lockerung beginnt erst beim neu geplanten G1. Deshalb zusätzlich die noch veränderbaren Einträge nach dem geschützten Anfang prüfen. Wiederholungen, Aufgaben zwischen den Fahrten, gruppierte Pulse und die Zeit vom Ablesen bis zur Veröffentlichung brauchen eine eigene Prüfung. Keine allgemeine Freigabe über eine feste Schrittzahl und keine neue Abfrage im Interrupt.
