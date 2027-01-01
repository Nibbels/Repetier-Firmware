# Letzte Lage der Ausblendung bei geändertem Nachschub

**Ein vorab geplanter Folgeauftrag kann der noch laufenden Lage den
ECMP-Zuschlag nehmen.** Bei gleicher geschlossener Kontur im Tal
ergeben sich 35 statt 36 E-Nettoflanken. Nach der vierten Seite sind
Vorhalt und offener Auftrag jeweils null. Die fehlende Menge und der
unterschiedliche ECMP-Rest lassen sich durch den geplanten
Schichtwechsel erklären. Die E-Uhr hat alle Buchungen bedient.

## Auslöser

Die [Schichtverwaltung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Motion.cpp#L216-L220)
bestätigt eine neue Höhe beim **Planen** des ersten positiven
E-Schritts nach einer Z-Änderung. Die
[Neuberechnung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/BedMesh.cpp#L59-L89)
verwendet die zuletzt bestätigten beiden Höhen zusammen mit dem
**ausgeführten** nominalen Z. Ab dem Ausblendende braucht
[BedCompensation](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/BedCompensation.h)
für einen Zuschlag genau die beiden Grenzen der überquerenden Lage.

Zeitnull ist hier die erste Neuberechnung bei Z = 2.880 Schritten
(2,25 mm). Vorherige Schicht 2.560, erste 320, Relief 128. Die
Ausblendung endet bei 320 + 20 × 128 = 2.880. Unten im Tal ist daher
die Z-Korrektur schon null, die letzte Schicht aber noch 16 Schritte
dicker als die nominalen 320. Der lokale ECMP-Zuschlag beträgt
16/320 oder gerundet 419.430 Einheiten zu 2⁻²³.

* Die ersten vier G1 bilden ein Quadrat ab X65 Y40 mit Seitenlänge
  0,75 mm, erst +X, dann +Y, −X, −Y. Jede Seite fordert 1/32 mm
  Filament. Fluss 100 %, Advance 20 ms, I = 36. Der fünfte G1 plant
  Z = 3.200. Dieser Auftrag **allein** lässt das Verhältnis intakt.
* Der sechste G1 fordert +0,75 mm X und erneut 1/32 mm Filament.
  Erfolgt seine Planung **vor** der Neuberechnung für das Quadrat,
  ist die vorherige Schichthöhe bereits 2.880, die aktuelle 3.200.
  Die Bedingung „vorherige Höhe kleiner als Ausblendende“ entfällt
  und der Faktor geht schon für das Quadrat auf null. Wird der
  sechste G1 **erst nach** der Kontur zugelassen, bleibt die volle
  Gewichtung bis zur vierten Ecke erhalten.

## Prüfergebnis

Die vier Queue-Einträge des Quadrats sind unverändert. Die Tabelle
zeigt die E-Zählung nach jeder Seite bei durchgeführtem COMPA-Dienst.

| Ecke | X / Y nominal und Motor | Grundmenge | Vorhalt | Netto früh / spät | ECMP-Rest spät |
|---|---:|---:|---:|---:|---:|
| 1 | 10.019 / 6.095 | 9 | 2 | 11 / 11 | 3.774.870 |
| 2 | 10.019 / 6.209 | 18 | 2 | 20 / 20 | 7.549.740 |
| 3 | 9.905 / 6.209 | 26 | 2 | 28 / 29 | 2.516.572 |
| 4 | 9.905 / 6.095 | 35 | 0 | 35 / 36 | 6.291.442 |

Früh bleibt der ECMP-Rest null. Die Differenz nach vier Seiten
beträgt vor Ganzzahlrundung 35 × 419.430 / 2²³ ≈ 1,75 Schritte.
Je nach Eingangsrest sind das ein oder zwei ausgegebene Schritte.
Die Anzahl betroffener Grundbuchungen hängt vom Zeitpunkt der
Veröffentlichung ab. Der Übergang passiert bei monoton wachsenden
Schichthöhen pro Ausblendung einmal. Eine lineare Hochrechnung über
jede Schicht wäre falsch. Bei unveränderten weiteren Buchungen und
gleicher späterer ECMP-Gewichtung bleibt die Differenz der
ungerundeten Summen erhalten. Die Z-Höhe, die XY-Endpunkte und der
Druckvorhalt erklären sie nicht.

## Nachprüfung und Grenze

[contour.py](contour.py) als Python-Modul `parallel.b.contour`
mit denselben Eingaben wie [der Wiederanlauf](restart.md). Die
Probe nutzt die [vorbereitete Geometrie](balance.md) im durchgehend
gleich tiefen Bereich. Sie führt auf Arduino #3000 und Native #1436
den G1-Dispatcher, die vollständige Planung, Neuberechnung, alle
456 XY-Schritte des Quadrats und COMPA durch. Rückwärts- und
Vorwärtspulse gehen mit Vorzeichen ein. Am Ende sind in beiden Fällen
Z und die erste Linie der nächsten Schicht noch in der Queue.

Es handelt sich um **vorbereitete, funktionale Abläufe**. Die
Neuberechnung ist vor der Kontur und an den Ecken aufgerufen.
COMPA wird nach jedem produktiven Aufruf bis zur Abschaltung bedient.
Die tatsächlichen Zeitabstände, ein Start ab Reset, EEPROM-Laden
und die physische Abweichung sind nicht Gegenstand der Probe.
[Commands.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Commands.cpp#L224-L231)
lässt die Neuberechnung auch bei belegter Queue zu. Für die
Übertragung auf einen Gesamtlauf sind die Lage der letzten
Schichtbestätigung, der nächste Aktualisierungstermin und die
bis dahin ausgeführten E-Buchungen zusammen zu prüfen.
