# Solo X44 · Vordergrund bei Heizfreigabe und Bewegungswartezeit

**Bei regulärem Vorlauf reichen ab 0xe438 einschließlich einer möglichen Timer3-Synchronisierung 520 Takte bis zur ersten garantierten Öffnung.** Ohne Kenntnis der letzten ADC-Veröffentlichung genügen bei höchstens einer Synchronisierung 525 Takte. Bleibt TOV3 bei beiden ersten Prüfungen frei, genügen 392 Takte. Für die angeschnittenen Abschnitte des Vordergrunds gelten folgende kumulierte Obergrenzen ab der jeweiligen Rückkehradresse.

| Adresse und Fall | F1 | F2 | F3 | F4 | F5 | F6 | F7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0xe436, regulärer Vorlauf | 1 | 521 | 523 | 525 | 527 | 529 | 531 |
| 0xe438, regulärer Vorlauf | 520 | 522 | 524 | 526 | 528 | 530 | 532 |
| 0xe436, höchstens eine Synchronisierung | 1 | 526 | 528 | 530 | 532 | 534 | 536 |
| 0xe438, höchstens eine Synchronisierung | 525 | 527 | 529 | 531 | 533 | 535 | 537 |
| 0xe436, beide Tests frei | 1 | 393 | 395 | 397 | 399 | 401 | 403 |
| 0xe438, beide Tests frei | 392 | 394 | 396 | 398 | 400 | 402 | 404 |
| 0x9fde, Queue belegt | 1 | 20 | 22 | 24 | 25 | 27 | 32 |
| 0x9fe0, Queue belegt | 19 | 21 | 23 | 24 | 26 | 31 | 33 |

[solo_tx_heater.py](solo_tx_heater.py) verwendet die Vordergrundkontexte von #2995 und die [Timer3-Prüfung](solo_adc_wrap.md). Die Funktion `rows(ins, contexts, closed, sites, cost, target, cumulative)` erhält die Argumente von `solo_adc_wrap.foreground` ohne `labels`. Sie liefert je ein Wörterbuch für beide freien Tests und für höchstens eine Synchronisierung. Nach `proof = publication(g, root, ins, target, q)` mit den Argumenten von `solo_tx_grid.pwm` liefert `rows(..., warm=proof)` zusätzlich ein drittes Wörterbuch für den regulären Vorlauf. Alle enthalten die zwei Warteadressen. Die üblichen Annahmen zu Stack, Objekten, erhaltenen Registern, Nullregister und Zugriffen auf die Timer gelten weiter.

## Bedingungen der Heizfreigabe

Der Fehlerzweig bei 0xdc16 bleibt wie in der bisherigen Vordergrundrechnung ausgeschlossen. Das Schreiben einer positiven Leistung muss nicht gelingen. Der Aufruf bei 0xe450 bleibt in der Rechnung. Im gesperrten Abschnitt bis zur Momentaufnahme bleibt der Zustand „angeforderte Leistung für Kanal 0 ungleich null“ zwischen den Lesezugriffen bei 0xdbd2 und 0xd158 gleich.

Bei angeforderter Leistung für Kanal 0 muss der zugehörige **Timer3-Vergleich A** zum Zeitpunkt der Synchronisierung freigeschaltet und gültig sein. Erforderlich sind ein gesetztes OCIE3A bei 0xd164, ein erfolgreicher Fristtest bei 0xd17a und ein freies OCF3A bei 0xd17c. Damit geht die Prüfung über 0xd17e nach 0xd1ac. Diese Bedingung betrifft die Heizung. Sie schließt einen konkurrierenden Timer0-COMPA für den Extruder nicht aus. Ist die Leistung für Kanal 0 null, entfallen beide Prüfungen dieses Kanals über 0xdbd8 und 0xd15e. Der zweite Heizkanal darf in beiden Fällen aktiv sein.

In der Momentaufnahme darf höchstens ein Überlauf einschließlich eines bereits gesetzten TOV3 vorkommen. Beim [regulären Vorlauf](solo_adc_wrap.md) genügt dafür dieselbe letzte abgeschlossene Veröffentlichung, wenn der Abstand von ihrem TOV3-Test bis zum Ende der Momentaufnahme kleiner als 65.536 × 256 Takte bleibt. Bei gesetztem Bit an 0xde54 quittiert der Aufruf bei 0xde56 das Flag bei 0xd1fa. Bleibt es an 0xde54 frei und ist erst an 0xde66 gesetzt, führt 0xde72 zum Aufruf bei 0xde74. Dann ist es an 0xde84 wieder frei. Es gibt keinen weiteren Schreiber in diesem Abschnitt. Ein Überlauf nach dem letzten Test darf für spätere Fenster nicht entfallen.

| Angeforderte Leistung von Kanal 0 | Kein Aufruf | Aufruf bei 0xde56 | Aufruf bei 0xde74 |
|---|---:|---:|---:|
| Null | 380 | 504 | 519 |
| Positiv und Vergleich gültig | 392 | 510 | 525 |

Zwei weitere Zusammenhänge folgen aus den Befehlen. Die Prüfung bei 0xe3fc lässt nur die Kanäle 0 und 1 bis zum geschützten Abschnitt gelangen. Das in r17 gespeicherte Argument geht bei 0xe4c6 und 0xe536 an die beiden Aufrufe von `leaseLive`. Kanal 0 verzweigt bereits bei 0xd254. Für Kanal 1 scheidet der Sprung bei 0xd258 aus. Eine verworfene Probe bei 0xe510 setzt r13 auf null. Auf dem Weg über 0xe4a6 bleibt das Register bis 0xe4c2 unverändert. Damit muss 0xe4c4 nach 0xe454 springen. Die Laufzeit dieses Ablehnungswegs wird weiter berücksichtigt.

## Warum der Vorlauf fünf Takte spart

Vor der TX-Auswahl müssen die zu den letzten 64 COMPB-Flags gehörenden Dienste im gültigen Timer0-Raster abgeschlossen sein. Der ADC läuft warm und ungestört. Nach einem Erfolg ist die folgende Wandlung innerhalb von 4.032 + 1.567 + 1.792 < 2 × 4.096 Takten ab dem B-Flag bereit. Daher kann höchstens jeder zweite Dienst aussetzen. Die 64 Dienste enthalten wenigstens 32 Erfolge und somit für jeden anfänglichen Probenzähler von 0 bis 31 mindestens eine Veröffentlichung. Eine Ausrichtung des Zählers ist entbehrlich.

Der Prüfer verfolgt alle 17.013 B-Zustände. Ohne Abfrage oder bei einer bloßen Fortschaltung des Probenzählers ergeben sich zwei Folgen. Bei Veröffentlichung führen alle Wege über 0xe036, 0xe042, 0xe054 und den ersten TOV3-Test bei 0xde54. Die acht im Graphen enthaltenen Kombinationen der drei möglichen Synchronisierungen bleiben zugelassen. Bei jedem Aufruf kommt 0xd1f4 vor der Quittierung bei 0xd1fa. Danach schreibt jede Veröffentlichung bei 0xe0c8 den Wert null nach 0x04d8 und erreicht erst dann die Rücksetzung des ADC-Zählers bei 0xe102. Beide bisherigen Werte von `heaterBatchPrevious` bleiben im vorausgehenden B zulässig.

Am ersten Test dieser Veröffentlichung ist TOV3 bereits frei oder wird im zugehörigen Aufruf quittiert. Ein Überlauf nach diesem Test, auch zwischen dem letzten Test und 0xe0c8, muss weiter zugelassen werden. Bis zum betrachteten Vordergrundabschnitt vergehen höchstens 64 × 4.096 Takte bis TX und danach weniger als 2.560 Takte für den Beginn eines im RX-Fenster benötigten gesperrten Abschnitts. Einschließlich der allgemeinen [874 Vordergrundtakte](solo_tx_foreground.md) sind das weniger als 65.536 × 256. Die Schranke wird nur für den bereits begonnenen, bis zur Momentaufnahme durchgehend gesperrten Abschnitt verwendet.

Außer der Initialisierung und 0xe0c8 schreibt allein 0xd1f4 nach 0x04d8. Jede solche Synchronisierung verbraucht ein gesetztes Überlaufbit. Wenn bis zur aktuellen Momentaufnahme ein anderer Aufruf den zuvor zurückgesetzten Wert geändert hat, bleibt kein Überlauf für die aktuelle Synchronisierung. Findet die Synchronisierung der aktuellen Momentaufnahme statt, muss sie daher bei 0xd1e8 null lesen. CPSE bei 0xd1ec überspringt den Sprung zum Löschen von `heaterBatchValid` und erreicht 0xd1f0. Für die beiden Zeilen der vorherigen Tabelle sinken die Takte mit Synchronisierung damit auf 499 und 514 beziehungsweise 505 und 520. Ohne Aufruf bleibt die Zeit gleich.

## Belegte Queue im Wartepfad

Bei 0x9fe6 muss der geschützte Zugriff auf 0x168f einen von null verschiedenen Wert liefern. CPSE bei 0x9fea führt dann den Sprung bei 0x9fec aus. Über 0xa08a gelangen beide Zweige zur Wiederherstellung von SREG bei 0xa00a. Damit entfallen die Abfrage der Kompensation und die Entleerung der Extruderausgabe in dieser Prüfung. Eine Beobachtung der Queue vor der Unterbrechung genügt dafür nicht.

Die Rechnung liefert Zeitgrenzen unter diesen Eingangsbedingungen. Für die RX-Folge sind zusätzlich die konkrete Timer1-Fortsetzung, die übrigen Vektoren und die Flagzeiten zu prüfen. `releaseProof=False`.
