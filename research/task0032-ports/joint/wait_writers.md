# X44 · Welche neue E-Buchung vor dem Z-Warten möglich ist

**Vom letzten regulären stehenden Austritt einer produktiven Queue-Fahrt
bis zum Z-Warten entsteht im gewöhnlichen Betrieb keine neue
E-Grundbuchung und kein neuer Vorhalt.** Das gilt auch bei leerer Queue,
beim Nachfüllen und bei einer Korrektur zwischen zwei Terminen.
Der [Quellprüfer](wait_writers.py) schließt dabei weder physische
E-Schritte noch jede Entleerung aus.

Es gelten intakte Objekte und Timerbesitzer, aktives Advance,
unveränderte Einstellungen, eine reguläre Freigabe auf Vorhalt null
und ein Zielaufruf ohne aktiven Platz wie bei
[`0xec26`](wait_job_e.md). Keine Direktfahrt, Warteschlangenaufgabe,
Pause, Präsentation, Stoppbremsung, Sperre, Löschung oder Störung.
Timer1 bleibt bis zur Rückkehr gegen sich selbst gesperrt.
Die Rechnung über [zwei E-Pulse](wait_closure.md) verlangt zusätzlich
die dortige Bewegung und die dortigen Zeitbedingungen am **letzten**
Austritt. Eine beliebige ältere X-Flanke genügt dafür nicht.

## Vom Zielaufruf zurück

| Vorgang | Wirkung auf die E-Anforderung |
|---|---|
| G1 vorbereiten, veröffentlichen oder zusammenfassen | Planerrest und künftige Slotdaten können sich ändern. Die Veröffentlichung kann den Leerlaufzähler auf 70 setzen. |
| Reiner Z-Zwischenaufruf oder `needCmpWait()` wahr | Kein produktiver Slot, auch kein Leerlauftakt |
| Leere Queue ohne Wartepflicht | `onIdleTick` kann den Zähler reduzieren oder alten Vorhalt lösen. Bei null Vorhalt ändert sich der E-Saldo nicht. |
| Blockierter Platz, Warmup oder Motor noch nicht bereit | Platz freigeben oder Warmup entfernen, keine Grundbuchung |
| Erste produktive Aktivierung aus der Ruhe | Eintritt null und Vorhalt null. Der Platz bleibt aktiv. |
| Produktiver Schritt | `performMove` kann eine Grundbuchung und bei einer Queue-Fahrt eine weitere für ECMP ausgeben. Die abgeschlossene Rate kann den Vorhalt ändern. |
| Timer0 COMPA | Warten, Ausrichtung, Stillsetzen oder Abbau des Saldos um einen Schritt zum Nullpunkt |

Bei Wiederholung bleibt ein Platz aktiv. Bei einer nahtlosen Verkettung
schließt Timer1 den alten Platz und aktiviert den Nachfolger noch im
selben Aufruf. Der zeitweise leere Aktivzeiger ist für einen weiteren
Timer1 unsichtbar. Nur ein neuer regulärer Abschluss bringt eine
laufende produktive Queue unter den genannten Bedingungen zurück zum
inaktiven Zustand. Dieser Abschluss verschiebt den Ausgangspunkt des
Nachweises. Die alte Rechnung darf nicht über ihn hinweg fortgesetzt
werden.

Der Prüfer unterscheidet 41 inaktive und 40 aktive Zustände nach der
Platzanzahl einschließlich des aktiven Platzes. Er lässt vorsorglich
an jedem produktiven Schritt eine E-Buchung zu. Vom Ziel ohne aktiven
Platz geht er alle Vorgänger bis zum letzten produktiven Austritt
zurück. Für **jede der 41 Zielbelegungen** bleiben im vereinfachten
Graphen von 481 Kanten dieselben 203 Kanten zwischen inaktiven
Zuständen. Eine Gegenrechnung verfolgt die Buchung vorwärts.
Die Namen und Aufrufstellen sind an die 200 geprüften Quelldateien
gebunden. Das ist eine überprüfte Abstraktion der normalen Übergänge,
keine automatische Analyse beliebiger Zeigerzugriffe.

## Erster produktiver Termin nach einem neuen Start

Auch ein vorbereiteter Wert `vStart > 0` ändert die Neuaktivierung nicht.
`startQueuedEnergy` setzt die Energie auf null und übergibt null an
`initializeQueuedEnergy`. Erst **nach** dem Aufruf
`updateAdvanceSteps(move,entry)` berechnet die Firmware die erste
Periode. Der neue Endwert in `clock.peak` ist noch keine Anforderung.

Bei primärer Beschleunigung a kann die Endenergie höchstens 2a
betragen. Beide Zweige beginnen bei null und begrenzen den Zuwachs
auf 2a. Für den Stillstand auf beiden Seiten ist der Nenner höchstens
⌊√a⌋. Sonst genügt ⌊√(2a)⌋, gedeckelt durch 31.250. Mit der
[exakten Periodenrechnung](wait_forward.md) ist die Mindestperiode
das aufgerundete Verhältnis von 32.000.000 zu diesem oberen Nenner.

| Obergrenze a in Schritten/s² | Mindestens Takte | Einordnung |
|---:|---:|---|
| 228.570 | 47.338 | XY mit 152,38 Schritten/mm und 1.500 mm/s² |
| 914.280 | 23.669 | Dieselbe Auflösung bei 6.000 mm/s² |
| 1.580.641 | 18.008 | Letzte ganzzahlige Grenze oberhalb des Fensters |
| 1.580.642 | 17.998 | Allein aus der Periode folgt kein Ausschluss mehr |

Vom [Vergleich 11 bis 17](wait_end.md) liegen 18.006 Takte. Ist bei
11 kein Platz aktiv und erfolgt eine neue Aktivierung frühestens auf
diesen frischen Treffer, reicht die erste Periode unter der jeweiligen
Grenze bereits über das Fenster hinaus. Dasselbe gilt ab späterem
stehendem Austritt mit frischem Folgetreffer. Erforderlich ist die
[intakte CTC-Zeitbasis](../solo_booking_scope.md#warum-ein-zwischenvergleich-keine-zeit-zurückholt)
einschließlich erhaltener Restzeit. Der Bezug ist der Treffer der
Aktivierung, nicht das Ende des Aktivierungsaufrufs. Die Obergrenzen
für XY gelten nicht automatisch für andere Kalibrierungen oder E als
Primärachse.

## Wann die Entleerung getrennt zählt

`Commands::waitForMotion(AllOutputs)` benötigt eine leere Queue und
keine noch bewegliche Z-Korrektur. Das gilt auch bei Rückstand bis
320 oder bei Ziel null. In beiden Fällen kann der Timer1 bei
eingeschalteter Kompensation schon auf das Warten verzichten.
Bei 672 Kombinationen von Schwelle, Ziel, Richtung, Verfahrgrenze,
Motorbereitschaft, Referenz, Kompensation und Queue stimmen die
beiden Sperren bei jeder echten Wartepflicht überein. Das prüft
jeweils denselben Schnappschuss. Ein früherer freier Zeitpunkt oder
eine spätere Änderung des Z-Ziels bleibt möglich. Ein früher
freigegebener [Einzelschritt](wait_forward.md) muss separat betrachtet
werden. Die vier anderen Entleerungsstellen gehören zu Pause,
Präsentation und Stopp.

## Wiederholung

Mit aktiven Assertions und dem [gebundenen Quellstand](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_writers.py "$W/source"
python3 -B -m unittest joint.wait_writers_test
```

Drei Quelländerungen im Speicher prüfen die Ablehnung einer neuen
Buchung, eines positiven Starts und einer entfernten Z-Prüfung.
Die [Tests](wait_writers_test.py) prüfen außerdem falsche Übergänge
und die Grenzwerte der ersten Periode. SHA-256 der sortierten
JSON-Zeile mit LF ist
`33a6f2ac7bf9618a754c836c4c408342abf6fbcb99f4512cf56770abfb19ed26`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
