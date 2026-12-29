# X44 · Z-Warten zwischen den Erhöhungen des SenseOffset

Bei laufender Druckkorrektur kann der SenseOffset **bis auf 300 µm
anwachsen**, ohne die Queue wegen der Z-Differenz anzuhalten.
Voraussetzung ist, dass nur regulär freigegebene Erhöhungen vorkommen.
Für Arduino #2995 gilt dann bei 1.280 Z-Schritten/mm die folgende
ausreichende Obergrenze für die Höhendifferenz D im gemessenen Profil.

| Feste Ausgangswerte | Größter Zuwachs in Schritten | D bei beliebigem Z | D bei ausschließlich positivem nominalem Z |
|---|---:|---:|---:|
| Referenz und manueller Offset null | 32 | 275 | 288 |
| Beliebige gültige Referenz und manuelle Korrektur | 33 | 274 | 287 |

Die [Rechnung zur Bettform](wait_mesh.md) für Slots 1 bis 9 gilt
unverändert. Zu Beginn müssen das zuletzt veröffentlichte Ziel und der
angewendete Stand **beide im Intervall des aktuellen Sense-Werts s**
liegen, also in `I(s) = [O(s) − D, O(s) + C]`. O(s) ist der kombinierte
gerundete Offset in Schritten, C der Z-Nullzuschlag von 13 oder bei
durchweg positivem Z gleich null. Profil, Referenz, manuelle Werte,
Kalibrierung und aktiver Ausgleich bleiben bestehen. Die Abschnitte
beginnen mit konsistentem Offset und ohne ältere schwebende Bearbeitung.

## Warum immer nur ein Zuwachs zählt

* `PressureFeatures.cpp` 143–198 verlangt vor einem wirksamen Zuwachs
  eine gültige Beobachtung bei offenem Gate. Die Freigabe kann während
  der ungesperrten Rechnung widerrufen werden. Die Übernahme verlangt
  weiterhin den vorbereiteten Zustand. Jede tatsächliche Änderung von
  s auf t ruft unter derselben Interruptsperre `expectOffsetLocked`
  auf. Damit geht das Gate nach `Publish`.
* `BedMesh.cpp` 81–91 veröffentlicht Ziel, Extrusionskorrektur und den
  verwendeten Offset gemeinsam. Erst ein passender Offset erlaubt den
  Wechsel nach `Apply`. Nun müssen angewendete und angeforderte
  Korrektur **einmal gleichzeitig gleich** sein. Das beobachtet
  `beginSenseOffsetService` unter Sperre über `correctionSettledLocked`.
  Aus `Fresh` öffnet der Controller erst bei passendem Zeitvergleich
  für einen neuen Messbeginn. Ein Widerruf in `Fresh` führt nach
  `Apply` zurück. Bei `Open` kann die Freigabe erhalten bleiben.
* Schon beim Gleichstand liegen beide Werte in I(t). Weitere
  Veröffentlichungen können den Gleichstand aufheben. Sie bleiben
  aber in I(t), ebenso jeder Schritt in Richtung eines neuen Ziels.
  Deshalb reicht die einmalige Beobachtung bis zum nächsten Zuwachs.
  Zwischen Änderung und Gleichstand liegen beide Werte wenigstens im
  gemeinsamen Intervall von I(s) und I(t). Dessen Breite beträgt
  `D + C + O(t) − O(s)`. Ist sie höchstens 320, bleibt die Queue
  auch während des Nachführens frei von diesem Wartegrund. Ohne
  Gleichstand kann beliebig lange weiter nachgeführt werden, eine
  nächste Erhöhung bleibt gesperrt.

`SenseOffsetControl.h` 205–239 begrenzt den positiven Überschuss bei
gültiger Druckschwelle auf 2. Der Zuwachs beträgt somit höchstens
1 + 2 × 12 = 25 µm. Unter dem eingestellten Limit kann die Dämpfung
diesen Wert nur verkleinern. Nach Absenkung des Limits unter einen
fortbestehenden Altwert kann die Subtraktion im Byte sogar umlaufen.
Dann lässt `ZOffset.h` 53–63 den Wert unabhängig vom angeforderten
Byte stehen. Der [Prüfer](wait_mesh_gate.py) betrachtet alle 90.300
Kombinationen von s und zulässigem Limit. Der größte ungerundete
Zuwachs beträgt 32 Schritte. Bei Grundoffset null bestätigen die
301 gerundeten Werte diese Grenze. Bei verschobener Referenz kosten
die beiden Rundungsfehler zusammen höchstens einen weiteren Schritt.
Bei R = −50 Einheiten von 1/128 µm und s von 0 auf 25 µm wird zum
Beispiel aus −0,5 und +31,5 gerundet −1 und +32.

## Wann die Folgerung endet

Die Neuberechnung und der Druckdienst laufen seriell im Vordergrund.
Die vier Aufrufe von `recalculateZCompensation` liegen in `Commands.cpp`,
`EepromZoneAvr.cpp` und `GCodeMotion.cpp`. Auch während eingeschränkter
EEPROM-Dienste sind neue Ziele möglich. Timer1 darf zwischen den
Veröffentlichungen nachführen. Eine veraltete Offsetberechnung darf
keine neuere Veröffentlichung überholen. Das Gate prüft den Offset
beim Wechsel von `Publish` nach `Apply`. Ein fremdes altes Ziel nach
diesem Wechsel könnte einen falschen Gleichstand liefern. Der Hosttest
prüft auch diese Grenze. Die Serialisierung und vollständige
Schreibstellenabdeckung bleiben Voraussetzungen.

Bei einem tieferen ausgeführten ersten Modellsegment (`Lower`) kann
`SenseOffsetMinimum.h` einen bleibenden Löschauftrag setzen. Ein solcher
Auftrag darf auch am Anfang nicht ausstehen. Das Löschen von 300 µm auf
null könnte bei einem Stand von 384 und einem neuen Ziel von −1 die
Queue warten lassen. Ebenso beenden Homing, Rücksetzen der Bilanz,
Profil- oder Offsetbearbeitung und Deaktivierung den Abschnitt.
`Printer.h` 651–656 fordert beim Abschalten eine erneute Veröffentlichung
an und setzt das Ziel auf null. `enableCMPnow` setzt bei erfüllten
Bedingungen die Freigabe. Der alte angewendete Stand muss danach erneut
geprüft werden. Eine gespeicherte Referenz bleibt auch dann relevant,
wenn der Live-Wert gelöscht wurde.

## Wiederholung

Der Prüfer übernimmt die Quellbindung des [Mesh-Prüfers](wait_mesh.py)
und verwirft fünf zusätzliche geänderte Quellkopien im Speicher.
Er schließt die Übergänge der fünf Gate-Stufen mit zwei Angaben zur
Intervallzugehörigkeit von Ziel und Stand. Zehn Zustände sind ab einer
Erhöhung erreichbar, alle 80 Übergänge werden geprüft. Ereignisse
ohne Stufenwechsel oder neue Zugehörigkeitsgarantie dürfen ausbleiben.
Der optionale [C++11-Hosttest](wait_mesh_gate_test.py) mit `CXX` oder
`c++` vergleicht direkt an den Headern 320 Ereignisfolgen und prüft
180.600 Offsetfälle mit zwei Referenzen, maximalem Überschuss und
allen Kombinationen von Wert und Limit. Die Interruptsperre ist im
Hosttest ein Platzhalter.

```sh
python3 -B joint/wait_mesh_gate.py "$W/source"
python3 -B -m unittest joint.wait_mesh_test joint.wait_mesh_gate_test
python3 -B joint/wait_mesh_gate_test.py --host "$W/source"
```

Die konkrete Druckhistorie, UART-Zeiten und die weiteren
[Dispatch-Bedingungen](zqueue_entry.md) bleiben separat zu prüfen.
`conditional=True`, `releaseProof=False`.
