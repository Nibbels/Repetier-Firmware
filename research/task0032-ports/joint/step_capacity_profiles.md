# X44 · E-Aufnahme bei 33 bis 300 % Fluss für drei F5880-Profile

**Bei aktivem Advance reicht die E-Aufnahme auf Arduino #2995 für
alle drei untersuchten Vorwärtsprofile über den ganzen M221-Bereich.**
Das gilt auch für eine Linie mit sieben X und drei E im Mischprofil,
wenn ihre Nachbarlinien die unten angegebene Folge einhalten.

## Reichweite

Der [Prüfer](step_capacity_profiles.py) verbindet die
[F5880-Eingaben](../solo_e_inputs.md) mit der
[Arbeitsrechnung im Timer1](step_capacity_clip.md). Es gelten deren
Voraussetzungen. X ist die einzige nominelle Raumachse, mit 152,38
Schritten/mm. E läuft mit 280 Schritten/mm, Advance 20 ms, I = 36,
altem Rest bis 40 Ticks und ECMP bis 419.431 / 2²³ bei fortgeführtem
Rest. Alle E-Grundbuchungen sind vorwärts. DigitFlow darf je Linie
zwischen 30 und 100 % liegen. Die absoluten V2-Ziele haben keinen
zusätzlichen Koordinatenrest. Die ausgeführten Schrittfolgen des
jeweiligen Profils dürfen sich wiederholen. Erneut gesendete absolute
Koordinaten ergeben im Allgemeinen andere Wege.

Erforderlich sind die geprüften Timer1-Wege, Interruptdienste,
intakten Uhren und Objekte sowie ununterbrochener Besitz ab
ausgeglichener Anfangsbilanz. Keine Pause der Bewegung durch den
Bediener, Direktfahrt, Überfahrt, Stoppbremsung, Sperre oder Störung.
Eine Wartezeit auf Hostdaten darf den Dienstbedingungen nicht
widersprechen. Die letzte Tabellenzeile lässt den Mengenfaktor pro
Linie im ganzen Bereich wechseln. Sie setzt weiterhin die gleiche
Geometrie und den gleichen Besitzer voraus. Sie belegt keine
konkrete Folge von Einstellbefehlen.

## Grenzen ab Buchung

Mit Grundmenge b einschließlich ECMP, Nettoflanken M und Vorhalt
zwischen null und L ≤ 16.383 gilt −L ≤ q = b − M ≤ U. Damit passen
auch die nächsten zwei Schritte. Die Zeiten in CPU-Takten beziehen
sich auf die damals gebuchte Grundmenge. Für die letzte Spalte muss
DIR bereits passen oder es müssen mindestens zwei Schritte fehlen.

| Profil | M221 in % | U | Bis auf einen Schritt | Vollständig bei DIR oder Abstand ≥ 2 |
|---|---:|---:|---:|---:|
| Kurze Linien oder 80 mm | 33–300, auch wechselnd | 11 | 79.579 | 86.245 |
| Gemischt | fest 33–228 | 11 | 79.579 | 86.245 |
| Gemischt | fest 229–300 | 15 | 106.243 | 112.909 |
| Gemischt | wechselnd 33–300 | 26 | 179.569 | 186.235 |

Die Vorwärtsgrundmenge sinkt nie. Mit nichtnegativem Vorhalt bleibt
sie daher eine [feste untere Zielschwelle](../solo_e_age_pulse.md).
Der erste Puls kostet höchstens F = 19.585, weitere je B = 6.666.
Bei mindestens zwei fehlenden Schritten folgen daraus F + (U − 2) B
und F + (U − 1) B. Fehlt nur einer und passt DIR, genügen bereits
12.663 Takte. Ein gehaltener einzelner Gegenschritt bleibt ohne
weitere Bedingung zeitlich offen. Die [engeren Fristen bei mindestens
sieben X je E](../advance/interval.md) gelten unter ihren eigenen
Voraussetzungen weiter.

## Warum die dichteste Linie allein nicht entscheidet

Für N X und e positive Grundbuchungen lautet der Beitrag einer ganzen
Linie zum Arbeitsüberschuss mit ρ = 419.431 / 2²³

    d = (2.604 × (1 + ρ) − 46) × e − 1.045 × N + 54.

Die 2.604 sind angerechnete Timer1-Arbeit. Für e = 0 gilt d = 0.
Die [Quantisierung](../solo_e_inputs.inc) begrenzt e zwischen dem
abgerundeten kleinsten Wunsch und dem aufgerundeten größten Wunsch.
Da d für positive e wächst, reichen der obere Wert und gegebenenfalls
die Null. Dieses Maximum gilt unabhängig vom eingehenden Rundungsrest.

* Bei den kurzen Linien stehen mindestens 30 X höchstens elf E
  gegenüber, bei 80 mm sind es 12.191 X und höchstens 2.688 E.
  Beide haben d ≤ 0.
* Im [Mischprofil](../solo_block_geometry.md) erzeugt nur (7, 3)
  einen positiven Beitrag, kleiner als 804. Bis 228 % sind bei
  sieben X höchstens zwei E möglich. Ab 229 % haben alle Linien
  mit 30 oder 31 X mindestens zwei und höchstens elf E, also
  d < −1.725. Auf jeweils 32 solcher Linien folgen 32 Linien
  mit sieben oder acht X, im letzten Block 31. Jeder Block enthält
  genau zwölf Siebenerlinien. Daher ist der größte zusammenhängende
  Überschuss D auch bei Wiederholung kleiner als 12 × 804.
* Bei wechselndem M221 zählt für alle 48 Siebenerlinien zusammen
  höchstens 48 × 804. Die erste Linie mit 1.524 X und 17 bis 525 E
  liefert d < −181.220. Damit kann sich der Überschuss über die
  Wiederholungsgrenze hinweg nicht aufbauen.

Die Randstücke der Arbeitsrechnung kosten höchstens 2.190.
Damit ist U = 1 + ⌈1 + ρ + (19.585 + 2.190 + D) / 2.604⌉.
Die [Gegenprüfung](step_capacity_profiles_test.py) zählt für
ausgewählte Bereiche alle zulässigen ganzzahligen E-Werte und alle
zyklischen Linienfenster nach. Sie verwirft auch eine zu dichte
Wiederholung, deren lange Zwischenlinie ohne E bleiben darf.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und NetworkX 3.4.2.
Das Modul `joint.step_capacity_profiles_test` enthält fünf Tests.
Der Prüfer nimmt optional mit `--host` das per SHA-256 gebundene
Arduino-Archiv #2995 entgegen. Dann prüft er zusätzlich F und B
aus dem Archiv und vergleicht 513 Linien bei 268 Flusswerten mit
der C++-Hostprobe. Die 137.484 Zeilen betreffen die ausgeführte
Quantisierung und deren Obergrenze. Der gekappte Timer1-Graph aus
[step_capacity_clip](step_capacity_clip.md) bleibt eine gesondert
zu prüfende Voraussetzung. Der separate Prüflauf für #2995 auf dem
Quellstand `1b16d032` bestätigte die verwendeten X-Kosten.

| JSON-Zeile mit LF | SHA-256 |
|---|---|
| Grundlauf | `d9aacec624e3414c0c4b7595fffb57b129eee12e3f009ac0dacdcf7e6594e2ee` |
| Mit Hostprobe | `17d17da863acb393c1cc999b0874985671e14f3914ef98542e2c175ccc7b7794` |

Keine Aussage über mechanische Toleranz, tatsächlichen Durchsatz,
UART-Fristen oder einen Druckertest. H1 bleibt offen.
