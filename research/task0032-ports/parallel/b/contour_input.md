# Vier innere Halte bei gleicher E-Summe

**Die absolute Eingangsauflösung kann den Bewegungsablauf schon bei
konstantem Fluss verändern.** Im [Langversuch](contour_long.md)
gleicht sich die E-Summe in diesem Fall am Ende jeder Seite aus.
Die X44-Firmware legt dennoch vier der sieben inneren Übergänge
einer geraden Strecke auf Stillstand, wenn durch den großen E-Ursprung
vier positive Zuwächse beim Übergeben der Felder zu null werden.

## Gegenprobe auf beiden AVR-Programmen

Zeitnull vor der Planung, X65 Y40 Z2,25, E-Rest und Vorhalt null.
Acht absolute G1 mit F5880 erhöhen X um je 1/16 mm und das
E-Soll um je 1/512 mm. Die Eingabefelder sind auf binary32 gerundet.
Fluss 100 %, Advance 20 ms, 280 E-Schritte/mm, kein ECMP. Alle acht
Linien stehen vor der ersten Aktivierung hinter vier Aufwärmeinträgen.

Die ersten vier Werte jeder Sequenz wiederholen sich einmal.
„Halt nach“ zählt die G1 ab eins und lässt das Streckenende aus.

| E-Ursprung in mm | E-Zuwachs in 1/512 mm | Grundschritte | Q16-Faktor für Advance | Halt nach |
|---:|---|---|---|---|
| 0 | 1, 1, 1, 1 | 1, 0, 1, 0 | 75, 75, 75, 75 | keiner |
| 16.384 | 1, 1, 1, 1 | 1, 0, 1, 0 | 75, 75, 75, 75 | keiner |
| 32.768 | 0, 2, 2, 0 | 0, 1, 1, 0 | 0, 143, 159, 0 | 1, 3, 5, 7 |

Die [Materialklassifikation](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MotionPlanner.cpp#L374-L380)
bewahrt positive E-Wünsche auch bei null ganzzahligen Grundschritten.
Dazu muss der Zuwachs im eingegangenen Feld noch vorhanden sein.
Wechselt bei aktivem Advance das Kennzeichen zwischen Druck und
Leerfahrt, lässt die [Planung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MotionPlanner.cpp#L530-L541)
die beiden Übergangsraten bei null. Im Test sind es genau diese
Stellen, an denen der Executor trotz gefüllter Queue keinen aktiven
Nachfolger hat und die Rate null ist. Ein weiterer Aufruf aktiviert
die nächste Linie. Alle drei Varianten erreichen X9.981 in Schritten
nach 76 X-Flanken.

Die vorzeichenbehaftete E-Ausgabe plus Restauftrag minus Vorhalt
stimmt an allen acht Grenzen mit der Summe der Grundbuchungen überein.
Nach dem letzten COMPA-Dienst sind vier Nettoflanken ausgegeben,
Restauftrag und Vorhalt null. Die inneren Halte entstehen vor der
Buchung. Ein Verlust bereits gebuchter Schritte ist hier ausgeschlossen.

## Reichweite und Nachprüfung

Für A und D folgt daraus, dass eine durchgehend positive E-Vorlage
und eine korrekte Gesamtsumme keinen durchgehenden Druckzug belegen.
Maßgeblich sind die nacheinander gelieferten E-Felder und der Wunsch
nach Flussskalierung. Für den geprüften Zuwachs ist 16.384 mm noch
fein genug. Die Grenzstelle hängt vom gewählten Zuwachs ab.

[contour_input.py](contour_input.py) als Python-Modul
`parallel.b.contour_input` mit denselben drei Eingaben wie die
[Konturprobe](contour.md). Geprüft auf Arduino #3000 und Native #1436.
Der vorbereitete Zustand setzt bereits dekodierte G1 voraus.
COMPA wird nach jedem produktiven Aufruf bis zur Abschaltung bedient.
Die Probe trifft keine Aussage über die vorherige Entstehung der
Koordinaten, die ASCII-Konvertierung, Zeitabstände oder reale
Standzeiten.
