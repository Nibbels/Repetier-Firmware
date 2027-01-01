# M400 · Wenn erst das Mesh eine neue Z-Korrektur auslöst

**Der erste zulässige Aufruf genügt auch bei laufender E-Uhr und
gespeichertem Rest**, falls bis zur nächsten Ablehnung in einer
periodischen Funktion die Bettform neu berechnet werden muss.
Der zusätzliche Zugang G aus der [allgemeinen Rechnung](drain_gate.md)
entfällt. Bei einem gehaltenen Gegen- oder Erstschritt gelten ab
Eintritt in `drain()` bis zur letzten steigenden Flanke höchstens
18.530 CPU-Takte, bei Restwort null 14.168 und bei zusätzlich
abgeschaltetem COMPA 11.672, jeweils unter den [Dienstbedingungen](drain.md).
Die Berechnung umfasst keine Frist für die Bewegung des Betts.

## Geltungsbereich

RF2000-X44 im Stand `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`,
Arduino #3000 und Native #1436. 16 MHz, feste 36 bis 40 Timer0-Ticks
für E, 152,38 Schritte/mm für X und Y, erste Mesh-Koordinate jeder
Achse in 0 bis 300 ganzen Millimetern. Gesunde normale
[Vordergrund- und Interruptwege](drain_gate.md), bei beiden
Transportprüfungen kein Fehler. Keine neuen E-Aufträge, Vorhalt
null, weder Besitzer- noch Moduswechsel.

Die Queue bleibt leer. Ab Aufruf liegen Z-Ziel und erreichte
Korrektur zunächst gleich. Als einzige Ursache für einen Widerruf
ist eine neue Z-Vorgabe aus der periodischen Berechnung zugelassen,
die dazu über die Interpolation bei `0x7692` oder `0x75c0` bis
zur Veröffentlichung bei `0x7900` läuft. Das umfasst insbesondere
ein gültiges aktives Mesh bei nichtnegativem nominalem Z unter dem
Ausblendende. Ändert sich das Ziel nicht, entfällt der Widerruf
ohnehin. Änderungen ohne Interpolation, wieder beweglich werdende
gesperrte Korrekturen und andere Urheber bleiben bei der allgemeinen
Rechnung.

## Warum der Widerruf zu spät kommt

Falls ein Vergleich trotz **positivem Restwort** freigegeben bleibt,
wurde ein altes Ziel in höchstens einem Tick Abstand übernommen.
Bei Neuprogrammierung hätte die Firmware den gesamten Rest schon
abgezogen. Das Flag ist ab der Probe nach höchstens zwei Ticks
sichtbar. Bei deaktivierter Uhr liegt die Probe im laufenden
`drain()`, bei bereits aktiver Uhr davor. Für diese erste Auswahl
zählen wir vorsichtshalber zusätzlich neun Takte für die Freigabe.

* Bis `0x9e08` in der periodischen Funktion vergehen allein im
  Prolog und beim ersten Transportaufruf mindestens
  16 + 1 + 5 + 122 = 144 Takte. Das übersteigt 128 + 9.
  Bei intaktem Transport bleiben AND und BREQ offen. Unter der
  [Timer1-Zulassung](drain_gate.md) ist der Wartedienst daher
  spätestens vor dem ersten Befehl bei `0x9e20` erledigt.
* Jetzt ist der gespeicherte Rest null. Auch wenn der Wartedienst
  eben erst einen neuen Vergleich programmiert hat, erreicht das
  Flag in höchstens 42 × 64 = 2.688 Takten die nächste Fälligkeit.
  Das gilt ebenfalls ohne anfängliches Restwort. Von `0x9e20`
  bis zur Rückkehr bleiben auf einem Pfad mit Neuberechnung
  mindestens **2.727 eigene Takte**. Bei einer anderen Position
  der Neuberechnung in einer späteren periodischen Runde steht
  mindestens dieselbe Arbeit zur Verfügung.
* Spätestens beim Rücksprung zu `0xa03c` greift die bereits
  geprüfte offene Stelle. COMPA hat bis zur nächsten gesperrten
  Z-Prüfung die Richtung gesetzt. Die Freigabe für den Folgeschritt
  hängt nun allein von der passenden Richtung ab.

## Rechenweg und Gegenprobe

[drain_mesh.py](drain_mesh.py) verwendet dieselben Argumente wie
[drain_gate.py](drain_gate.py) als Modul `parallel.b.drain_mesh`.
Der Prüfer sucht im verknüpften Programm die kürzesten Wege über
die erforderlichen Aufruf- und Veröffentlichungsstellen. Für nicht
bewertete Unterprogramme zählt nur der Aufruf. Verzweigungen
dürfen beliebige Wege nehmen, ausgenommen die dokumentierten
Terminalpfade und die festen Bedingungen der Transportprüfung.
Die Werte enthalten jeweils die berücksichtigten Aufrufe.

| Teilfunktion | Untergrenze in CPU-Takten |
|---|---:|
| Transportprüfung mit beiden Fehlerabfragen | 122 |
| Koordinatenintervall je Achse | 313 |
| Interpolation einer Strecke | 133 |
| Bettform an XY, zwei Intervalle und drei Strecken | 1.246 |
| Z-Berechnung über Bettform und Zielschreibzugriff | 1.618 |
| DMS-Dienst | 113 |
| Periodische Arbeit ab `0x9e20` mit Z-Berechnung | 2.727 |

Zur Transportprüfung zählen 37 eigene Takte, 23 für die direkte
Fehlerabfrage und mindestens 62 für den Sendedienst einschließlich
der zweiten Fehlerabfrage. Berücksichtigt sind leere und belegte
TX-Queue sowie eine ausstehende Bestätigung. Bei aktiver Ausgabe
zählt nur der feste Pfad bis `0xd3de`. Für die erste Mesh-Koordinate
werden je Bild alle 602 Konvertierungen bis `0x1e178` ausgeführt.
Erst danach geht die aktuelle Position in den Vergleich ein.
Der weitere Weg bis zur Rückkehr wird wieder nach unten begrenzt.

Die zusätzliche Probe setzt bei Z = 320, X = 8.381 und Y = 4.571
Schritten im [Testgitter](balance.md) einen alten ausgeglichenen
Z-Zustand und eine fällige periodische Neuberechnung voraus.
Das echte Programm veröffentlicht Ziel −128. Der vorbereitete
Wartedienst bei `0x9e08` und die Richtungswahl bei `0xa03c`
lassen genau einen Rückpuls trotz anschließendem Widerruf zu.
Die Positionen der Dienste sind künstlich vorgegeben. Die
Zeitbedingung beruht auf dem Mindestweg, nicht auf einer
ausgereizten Phase oder einem beobachteten Hardwareverlauf.
