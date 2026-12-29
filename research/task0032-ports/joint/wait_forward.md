# X44 · Welche E-Schritte nach dem stehenden X-Ende möglich bleiben

**Nach einem regulären stehenden Ende der hier betrachteten X-Fahrt kann
der vorbereitete Vorwärtspuls beim Z-Warten nicht auftreten**, solange
keine neue Buchung, Vorhaltanforderung oder Entleerung dazwischenliegt.
Das schließt einen positiven Restsaldo bei gesperrtem Richtungswechsel
ausdrücklich ein. Rückpulse bleiben möglich. Der
[Verlust im vorbereiteten UART-Modell](wait_overlap.md) bleibt damit
ein eigener Testfall.

## Letzter Abstand

Zeit null ist der Beginn des SBI bei `0x2d65e` für die **vorletzte**
steigende X-Flanke der Linie. Es gelten die [Bedingungen der E-Uhr](../advance/interval.md)
mit Advance, festem I von 36 bis 40 und durchgehendem Besitzer, ECMP
bis 419.431 in 2⁻²³ mit fortlaufendem Rest und mindestens sieben
X-Schritten je E-Grundbuchung jeder produktiven Linie. Wir verwenden
den Buchungsabstand 7.307 einschließlich sieben RETI. Der
[Zeitanker](../solo_booking_scope.md) und die
[gemeinsame Lastgrenze bis zur letzten inneren Vorhaltänderung](../solo_block_terminal.md)
müssen gelten, einschließlich der dort genannten Begrenzungen der
Interruptquellen und der seriellen Last. Kein Abbruch, keine Pause,
Direktfahrt, Sperre, fremde E-Übernahme oder alte Entleerung.

Die Linie hat mindestens zwei X-Schritte und endet mit Energie null.
Die letzte Energiedifferenz beträgt höchstens 457.140. Somit ist der
Nenner der letzten Periode höchstens 676, auch im Dreiecksfall. Bis
zur letzten X-Flanke bleiben mindestens 47.338 Takte. Das setzt den
regulären X-Pfad und die unverändert ausgeführte letzte Periode voraus.
Ein nahtloser Übergang aktiviert den Nachfolger noch im gleichen
Timer1. Eine bloße Segmentgrenze garantiert daher keinen solchen
Stillstand.

* Bei N X-Schritten und e > 0 E-Grundbuchungen liegt die letzte
  Grundbuchung vor der X-Flanke mit Index ⌊(e−1)N/e⌋ ≤ N−7 ab null.
  Nach Zeit null bleibt die Grundmenge b konstant. Die 256 kurzen,
  256 gemischten und die lange F5880-Linie erfüllen die geometrische
  Teilbedingung in der [neutralen Referenz](../solo_e_inputs.md).
  Die Rechnung nimmt keinen Halt an jedem dieser Enden an.
* Sei M die Nettosumme der E-Flanken, q = b − M, h der Vorhalt und
  P = q + h die offene Schrittzahl. Bei q ≤ 0 kann auch ein Rückpuls
  q höchstens auf null erhöhen, denn er benötigt P < 0 und h ≥ 0.
  Die letzte innere Änderung von h ist nach höchstens 19.551 Takten
  abgeschlossen. Bis zur letzten X-Flanke bleibt h danach konstant.
* Nach Ablauf der Frist für die Grundmenge bis auf einen Schritt ist
  q ≤ 1. Falls q = 1 und h > 0, ist mindestens bis zum nächsten Puls
  P ≥ 2. Bei h = 0 und passender Richtung ist auch P = 1 bedienbar.
  Für beide genügen weitere 19.585 Takte. Die Tabelle nimmt den
  jeweils späteren der beiden Startpunkte und zählt keinen Puls auf
  der Schlussgrenze. Ein Takt Gleichheit reicht für diesen Test nicht.

| I | Grundmenge bis auf einen Schritt | Verbleibende Takte bis zur letzten X-Flanke | Reserve nach 19.585 |
|---:|---:|---:|---:|
| 36 | 26.251 | 21.087 | 1.502 |
| 37 | 26.315 | 21.023 | 1.438 |
| 38 | 26.379 | 20.959 | 1.374 |
| 39 | 26.443 | 20.895 | 1.310 |
| 40 | 26.507 | 20.831 | 1.246 |

Nur mit h = 0 und anderer oder unbekannter Richtung kann q = 1
bleiben. Dann darf COMPA bei P = 1 weder die Richtung wechseln noch
pulsen. Auch das abschließende Setzen des Vorhalts auf null ändert
diesen Zustand nicht. Es folgt keine allgemeine Frist für diesen
gehaltenen Einzelschritt. Bei positivem vorletztem Vorhalt ist q beim
Abschluss bereits höchstens null.

## Queue, Z-Korrektur und erneutes Anlaufen

Der [Prüfer](wait_forward.py) führt je Programm 18 vorbereitete
Abläufe über insgesamt 1.192 verschiedene Befehlsadressen aus.
`finishQueuedSegment` setzt den Vorhalt auf null, gibt den Platz frei
und liefert 1.000 an den Zeitplaner. Das ist der angeforderte Wert.
Der endgültige TOP hängt vom Zähler und von den Flags ab. Der Prüfer
vergleicht eine weiterhin belegte Queue, eine leere und die erneute
Veröffentlichung eines vorbereiteten Platzes nach der Leerung. Die
Veröffentlichung allein erzeugt keine E-Buchung.

Bei einem vorbereiteten Rückstand von −400 und einer Schwelle von
320 führt der nächste isolierte Timer1 über `0xec26` und `0xecda`.
Die anschließende AllOutputs-Entscheidung erlaubt bei einem belegten
Platz keine Entleerung. Auch bei leerer Queue verhindert eine noch
ausführbare Z-Korrektur die Entleerung. Dagegen lässt eine leere Queue
bei ausgeglichenem Z und sonst freier Prüfung die Entleerung zu. Die
Gegenprobe mit q = +1 und DIR = −1 zeigt dann erst den Richtungswechsel
und anschließend den Vorwärtspuls. Diese Freigabe muss im gesamten
betrachteten Abschnitt ausgeschlossen sein. Ein aktuell belegter
Platz allein schließt eine vorherige Entleerung nicht aus.

[In den beiden Fahrten join1 und joinA0](../solo_block_stop_intervals.md)
steht am Ende von N175 bereits genau der E-Zustand der Gegenprobe an.
Der folgende Übergang nach 1.796 Takten enthält keinen Nachweis für
gleichzeitiges Z-Warten. Der [Vergleich beider Pulsrichtungen](wait_reverse.md)
prüft den letzten offenen Rückschritt am Heizpaar separat.

Bei q = −2, h = 2 und DIR = −1 vor der Freigabe sind anschließend
zwei Rückpulse möglich, auch ohne Entleerung. Diese Aufrufe prüfen
die Zustandsübergänge getrennt von den Zeitgrenzen. Es läuft keine
gemeinsame Uhr zwischen den Aufrufen. Sie stellen weder eine
gemeinsame Druckhistorie noch eine Verbindung zur Heizfreigabe her.
Nach einer neuen Aktivierung mit E-Anforderung, bei dichterer
Extrusion oder einer anderen Bewegung gelten die obigen Schlüsse
nicht automatisch.

## Wiederholung

Ab `research/task0032-ports` mit [den gebundenen Eingaben](../solo_auto.md#wiederholen),
NumPy und NetworkX 3.4.2. Die letzten beiden Archive sind optional.
Die Zeitrechnung nutzt die beiden Referenzbilder. Für die neueren
Programme vergleicht der Prüfer die Datumsänderung und wiederholt
die 18 Abläufe einschließlich der Prüfung der gelesenen Maschinenbefehle.

```sh
python3 -B joint/wait_forward.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip"
python3 -B -m unittest joint.wait_forward_test
```

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
