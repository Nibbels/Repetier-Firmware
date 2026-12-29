# X44 · Z-Wartebedingung bei aktivem SenseOffset im flachen Profil

**Bei aktiviertem Ausgleich im gültigen Slot 0, Referenz und manuellem
Offset null und fest 1.280 Z-Schritten/mm löst ein SenseOffset bis
180 µm keine zusätzliche Wartezeit vor der Queue aus.** Der Abstand
zur Grenze beträgt mindestens 90 Z-Schritte. Die Aussage gilt ab
passender Ausgangslage für jede Reihenfolge von Neuberechnung,
Ausführung und Stillstand. Sie umfasst auch eine Obergrenze von
250 µm. Dort darf die Differenz genau an der Schwelle liegen.

| SenseOffset von null bis | Ziele und zulässiger Anfangsstand in Schritten | Geprüfte Paare aus Ziel und Stand | Abstand zur Schwelle in Schritten |
|---|---:|---:|---:|
| 180 µm, Werkswert | 0 bis 230 | 53.361 | 90 |
| 250 µm | 0 bis 320 | 103.041 | 0 |

## Voraussetzungen für eine Anwendung bei `0xec24` oder `0xec26`

Der [Prüfer](zqueue_sense.py) belegt die Bedingung für die Entscheidung
in `HAL.cpp` 832–853. Wenn kein Queue-Segment aktiv ist, darf Timer1
zuerst einen Z-Korrekturschritt versuchen. Danach prüft er über
`StepExecutor.cpp` 178–186 die Wartebedingung in `ZMotion.cpp` 37–48.
Bei einem aktivierten Ausgleich reicht Ziel null oder ein Betrag der
Differenz von höchstens `queueWaitSteps_`. Bei ausgeglichener Bilanz
ist das Ergebnis ohnehin falsch. Damit entfällt hier der Wartezweig.
Die weiteren Voraussetzungen einer Queue-Aktivierung und die Zeiten
bis zum UART-Zugriff sind gesondert nachzuweisen.

* `QueueTask::None` mit Wert null bleibt eine eigene Voraussetzung für
  den normalen Dispatch. `Motion.cpp` 133 und 518 setzen ihn beim
  Vorbereiten von Bewegungen und Warmlaufeinträgen. `MoveQueue.h` 44–49
  kann einen anderen Auftrag publizieren. `StepExecutor.cpp` 212–233
  behandelt die beiden Pausenaufträge getrennt.
* `BedMeshState.h` 13–14 unterscheidet ein freigegebenes Profil und
  eine vorhandene Z-Form. Slot 0 hat bei gültigem Format nur das
  Profil. `BedMeshStorage.h` 238–268 kann bei expliziter Wahl eines
  leeren Slots 0 ein Profil mit beiden Offset-Feldern null anlegen.
  Ein bereits belegter Slot kann andere Werte enthalten. Die Wahl des
  Slots allein belegt weder die beiden Nullen noch eine Aktivierung.
  `Printer.cpp` 640–645 prüft die Freigabe zusätzlich.
* Z-Auflösung, gültiger Slot, gespeicherte Referenz null und manueller
  Offset null bleiben unverändert. Die aktive Sense-Korrektur und alle
  neuen Werte bleiben im jeweiligen Bereich. Der bereits veröffentlichte
  Zielwert und der angewendete Stand beginnen im zugehörigen Intervall,
  etwa beide bei null. Es gelten intakte Objekte, kohärente Übergaben
  unter der vorgesehenen Interruptsperre, die regulären Richtungen ±1
  und keine fremden oder indirekten Schreibzugriffe auf die Bilanz.
* Ausschalten beendet die Aussage. `Printer.h` 651–656 und `ZMotion.h`
  76–79 löschen die Freigabe und setzen das Ziel auf null. Bei einem
  noch angewendeten Schritt und möglichem Rückweg kann die Queue dann
  warten. Vor einer erneuten Anwendung sind die Voraussetzungen wieder
  zu prüfen.

## Zielwerte und Schreibzugriffe

`Constants.h` 38 und `RFx000Defaults.h` 29 ergeben 80 × 16 = 1.280
Schritte/mm als Vorgabe. Die tatsächlich geltende Einstellung kann
abweichen. Der Konstruktor und `configureTravel` in `ZMotion.h` 15–17
und `ZMotion.cpp` 8–17 berechnen hier 1.280 >> 2 = 320.
`Configuration.h` 78 gibt 180 µm vor. `SenseOffsetSettings.h` 14–16
lässt 1 bis 300 µm zu. Nach `ZOffset.h` 53–74 kann ein zulässiger
Zuwachs die Obergrenze aus einem passenden Startwert nicht überschreiten.
Bei einer nachträglichen Absenkung kann ein größerer Altwert erhalten
bleiben. Das Löschen des SenseOffset auf null ist zulässig.

`BedMesh.cpp` 58–91 überspringt bei fehlender Form die gesamte
Mesh-Rechnung einschließlich des Z-Nullzuschlags. Vor der gemeinsamen
Veröffentlichung prüft die Firmware die Freigabe erneut. Das Ziel
entspricht hier genau `zOffset.effectiveSteps()`. Nach `BedMeshProfile.h`
11–16, 32–47 und 70–79 liefert der Sense-Wert s in µm den gerundeten
Ausdruck `(128s × 1280) / 128000`. Die Multiplikation ist für alle
301 Werte einschließlich null exakt in binary32 darstellbar. Der
Prüfer rundet jede Stufe und vergleicht mit der unabhängigen Ganzzahl
`floor((64s + 25) / 50)`. Bei 251 µm ergeben sich 321 Schritte. Von
null aus wäre damit ein Warten bei freiem Verfahrweg möglich.

`ZMotion.cpp` 66–110 schreibt den angewendeten Stand nur um einen
Schritt in Richtung des Ziels fort. Das gilt auch beim Verrechnen
einer entgegengesetzten nominalen Bewegung. Bei Sperre oder Warten
bleibt der Stand erhalten. Die gemeinsame Rücksetzung in `ZMotion.h`
67–70 liefert wieder zwei Nullen. Somit verlässt der Stand das
Intervall auch dann nicht, wenn beliebig viele neue Ziele vor dem
nächsten Schritt eintreffen. Der Prüfer schließt sogar die beim
Runden übersprungenen ganzzahligen Ziele ein.

## Wiederholung

Die Quellbindung umfasst alle 200 Dateien mit Endung `.h`, `.cpp` oder
`.ino` in `Repetier` des Stands `1b16d0320fe91624862b47eaf07987b5c74c0f00`.
Die Inhalte wurden mit dem Sketch des Arduino-Archivs #2995 abgeglichen,
unter Entfernung der vorangestellten Zeilenhinweise und der für
`Repetier.ino.cpp` ergänzten Arduino-Hülle. Die Prüfung kontrolliert
zusätzlich die benannten Zuweisungen und Übergaben. Fünf veränderte
Quellkopien im Speicher müssen scheitern. Die [Tests](zqueue_sense_test.py)
prüfen die Rundung mit Dezimalrechnung, geänderte Referenz und manuelle
Werte, übernommene Altwerte und das Abschalten.

Im Verzeichnis `research/task0032-ports` mit der Referenzquelle ausführen.

```sh
python3 -B joint/zqueue_sense.py "$W/source"
python3 -B -m unittest joint.zqueue_sense_test
```

Der Quellbefund enthält keinen Nachweis einer konkreten Laufhistorie,
der indirekten Speicherzugriffe oder der allgemeinen Freigabe.
`releaseProof=False`.
