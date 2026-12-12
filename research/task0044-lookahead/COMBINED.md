# Task0044 · Wie viel nützt ein zusätzlicher Platz in der Bewegungsqueue?

**[Aktueller Versuch mit bis zu 48 Zügen](QUEUE48.md)** · Die folgenden Zahlen beschreiben die ältere Variante mit fester Satzgröße.

**12.12.2026 · Forschungsmodell für den ATmega2560**

**Empfehlung für den nächsten Versuch.** Mit 24 Plätzen das Übergabe- und Bremsmodell absichern. Parallel dazu die Lebensdauer der Geometriefelder prüfen. 25 Plätze erscheinen mit einem kompakteren Datenlayout innerhalb derselben statischen Größe möglich. 28 und 32 sind interessante Vergleichsgrößen für sehr kurze Geraden. Über die reale Kapazität entscheiden erst die vollständige Speicherbilanz und die längste Rechenzeit auf allen vier Boards.

[Erste Studie](README.md) · [Firmwarevergleich](../../coordination/tasks/Task0044-lookahead.md) · [Ring](combined.h) · [Versuch und Gegenrechnung](combined.cpp) · [Speicherrechnung](budget.py)

## Drei Entscheidungen pro Nachschub

1. **Wie schnell darf der Drucker an jeder Grenze sein?** Die Planung behält das Quadrat der Schrittrate `E = v²` bis zur Ausgabe. Bei `s` Schritten darf es sich um höchstens `g = 2 a s` ändern. Am Ende des bekannten Weges gilt immer null. Rückwärts begrenzt der verfügbare Bremsweg jeden Eintritt, vorwärts die vom Vorgänger erreichbare Geschwindigkeit. Die lokale Obergrenze ist das Quadrat des kleinsten Werts aus beiden Zuglimits und dem Übergangslimit. Ein Übergang mit Limit null erzwingt Stillstand. Nur gleiches Schrittraster und gleiche Richtung sind in diesem Versuch zulässig.
2. **Welche Grenzen müssen wir erneut anfassen?** Nach der Idee von [Grbl](https://github.com/gnea/grbl/blob/40eb439bf2afc4c6f3003836c396e183ba72c45b/grbl/planner.c#L90-L197) merkt sich der Ring den letzten feststehenden Eintritt. Eine erreichte lokale Obergrenze kann durch Anhängen nie steigen. Dasselbe gilt für eine voll ausgeschöpfte Beschleunigung aus einem bereits festen Eintritt. Ein späterer fester Punkt fixiert auch das davor optimal gelöste Teilstück. Das alte Profil bleibt zulässig, weil es am bisherigen Ende bereits halten konnte. Der neue Zug kann immer aus dem Stillstand beginnen. Diese Begründung gilt für reines Anhängen unter unveränderten Bedingungen.
3. **Lohnt sich im einzelnen Zug eine weitere Spitze?** Mit dem höheren Randwert `H = max(Ein, Eaus)` kann der zusätzliche Anstieg in v² höchstens `(g − |Ein − Eaus|) / 2` betragen. Beim Aktivieren setzt der Versuch das Ziel auf H, wenn der ganzzahlig abgerundete Wert höchstens `H >> 5` beträgt. Das entspricht maximal rund 1,55 % zusätzlicher Geschwindigkeit. Die Zahl ist ein Versuchsparameter. Beide Endwerte müssen positiv sein und der Zug wenigstens zwei Schritte lang. Ein langer Abschnitt mit knapp darüberliegendem Solltempo behält seine Fahrt bis zum Soll. Bei Bremsanforderung gilt sofort Ziel null für den nächsten noch planbaren Schritt.

Die Spitzenregel verändert weder die Eintrittswerte noch die Geometrie. Sie vermeidet einen kurzen Anstieg mit anschließender Gegenbewegung. Änderungen der Übergangsgeschwindigkeit selbst bleiben möglich. Der Versuch enthält keine S-Kurve oder physikalische Ruckbegrenzung.

### Was im Ring feststeht

Der erste Durchlauf befüllt den Ring aus dem Stand. Danach wird immer genau ein Zug ausgeführt und, solange verfügbar, einer ergänzt. Beim Nachfüllen bleiben die zwei vordersten verbleibenden Züge **einschließlich ihres Austritts** fest. Der Ring läuft bis zum Stillstand leer. Zwei Planungsfelder halten die Eintrittswerte. Bereits endgültige Einträge sind in beiden identisch. Nur neu festgelegte Werte werden gespiegelt. Beim Verbrauchen rückt der feste Bereich um einen Platz auf. War der neue Eintritt vorher veränderlich, wird sein geerbter Wert ebenfalls gespiegelt.

Alle Operationen laufen im Versuch nacheinander. Vor dem Wechsel der Felder schreibt das Modell bereits in das alte Feld. Ein gleichzeitig lesender Timer wäre damit unzulässig. Vor Übernahme sind Besitz, Reservierung, veraltete Entwürfe, Abbruch und Wiederanlauf zu lösen. Eine Änderung an bereits eingeplanten Limits, ein anderer tatsächlicher Eintritt oder ein Feed-Override entwertet die Wiederverwendung.

## Messung am Host

96 X-Züge zu je 16 Schritten ergeben 10,080 mm bei 152,38 Schritten/mm. Vorgabe 100 mm/s, Beschleunigung 1.000 mm/s². Nachschub erfolgt idealisiert ohne Rechen- oder Transportverzögerung. Ein Besuch ist die Prüfung einer inneren Grenze in einer Richtung. Die erste Zahl zählt die Arbeit mit Wiederverwendung, die zweite den vollständigen Durchlauf bei gleicher Reservierung. Separat fallen bei jeder dieser Geraden 95 Spiegelungen an. Die Zeiten ergeben sich aus nominellen Schrittperioden des [vorhandenen Rechenkerns](../../Repetier/PreparedQueuedProfile.h) bei 16 MHz.

| Plätze | Max. geglättet mm/s | Spitzen vorher → nachher | Zeit vorher → nachher in ms | Besuche mit / ohne | Max. Besuche pro Einfügen | Längster Halt in Zügen |
|---:|---:|---:|---:|---:|---:|---:|
| 24 | 66,41 | 54 → 0 | 217,771 → 218,284 | 3.150 / 3.576 | 42 | 22 |
| 25 | 67,97 | 52 → 0 | 215,887 → 216,322 | 3.256 / 3.724 | 44 | 23 |
| 28 | 72,46 | 46 → 0 | 211,313 → 211,658 | 3.550 / 4.156 | 50 | 26 |
| 32 | 78,04 | 38 → 0 | 207,056 → 207,274 | 3.886 / 4.704 | 58 | 30 |
| 36 | 83,25 | 30 → 0 | 204,257 → 204,407 | 4.158 / 5.220 | 66 | 34 |
| 40 | 88,15 | 22 → 0 | 202,478 → 202,577 | 4.366 / 5.704 | 74 | 38 |
| 48 | 97,21 | 6 → 0 | 200,955 → 200,975 | 4.590 / 6.576 | 90 | 46 |
| 52 | 100,00 | 0 → 0 | 200,870 → 200,870 | 4.608 / 6.964 | 96 | 49 |

**Warum die Geschwindigkeit steigt.** Aus 100 mm/s benötigt der Bremsweg bei konstanter Verzögerung 5 mm. Bei 24 Plätzen bleiben nach den beiden reservierten Zügen und dem betrachteten Zug 21 weitere Stücke, also nur rund 2,205 mm Vorschau ab dessen Austritt. Bei 32 Plätzen sind es 29 Stücke oder 3,045 mm. Die geglättete Gerade dauert dadurch 5,04 % kürzer, bei 23,37 % mehr Grenzbesuchen. 52 ist ein Messpunkt nahe der Sättigung. Die Tabelle bestimmt keine Mindestkapazität.

**Wie ruhig wird es?** Eine Spitze zählt, wenn ein innerer Schritt schneller ist als beide Zugenden. Bei 24 Plätzen sinkt die Summe der absoluten Geschwindigkeitsänderungen über alle Schritte von 217,70 auf 132,82 mm/s. Das entspricht genau einem Hochlauf auf 66,41 mm/s und einem Auslauf. Der Preis beträgt 0,513 ms oder 0,24 %. Mechanische Schwingungen und Oberflächenqualität sind damit noch offen.

| Kontrollpfad | Plätze | Spitzen | Summe der Änderungen in mm/s | Nominelle Zeit in ms | Besuche mit / ohne |
|---|---:|---:|---:|---:|---:|
| Abwechselnd 16 und 15 Schritte | 24 | 54 → 0 | 211,49 → 136,05 | 214,340 → 214,780 | 3.170 / 3.576 |
| Abwechselnd 16 und 15 Schritte | 32 | 38 → 0 | 202,03 → 156,78 | 203,803 → 203,992 | 3.914 / 4.704 |
| Abwechselnd 24 und 8 Schritte mit Limits | 24 | 4 → 4 | 391,28 → 391,28 | 391,719 → 391,719 | 916 / 3.576 |
| Abwechselnd 24 und 8 Schritte mit Limits | 32 | 4 → 4 | 391,28 → 391,28 | 391,719 → 391,719 | 916 / 4.704 |

Bei 16/15 Schritten und 24 Plätzen bleibt trotz null innerer Spitzen eine Schwankung an den Zuggrenzen. Die Summe liegt rund 5,23 mm/s über dem reinen An- und Auslauf auf 65,41 mm/s. Hier lohnt als Nächstes eine gemeinsame Plateaugrenze über mehrere Züge unter denselben Bremsbedingungen. Beim Kontrollpfad mit Limits gilt alle zwölf Züge ein Eintrittslimit von 3.048 Schritten/s und zur Hälfte ein Halt. Der feste Bereich spart bei 24 Plätzen 74,4 % der Besuche. Zusätzliche Plätze bringen hier keinen Zeitgewinn. Die vier größeren Spitzen bleiben absichtlich erhalten.

## Prüfung und Grenzen

- Der [lokale Runner](run.py) enthält den Versuch. Vier Ringgrößen mit 3, 24, 25 und 52 Plätzen durchlaufen je 10.000 Einfügungen mit deterministischem Zufall, Entnahmen, Ringumlauf, vollständiger Leerung, veränderlicher Reservierung, Grenzwerten und Halten. Ungültige Eingaben und Überfüllung werden separat abgewiesen.
- Nach jedem Einfügen vergleicht der Test die optimierte Lösung mit demselben Verfahren ohne Überspringen und einer unabhängigen direkten Rechnung. Dafür wird jede mögliche Grenze k als Quelle einer Schranke am Punkt i betrachtet. Ihr Limit zuzüglich der aufsummierten Änderungen zwischen k und i ergibt die erlaubte Obergrenze. Das Minimum über alle k muss für jeden Punkt exakt dem gespeicherten Wert entsprechen. Reservierte Werte und der geerbte Eintritt bleiben bitgenau erhalten.
- In den zwölf geglätteten Läufen wird vor jedem Schritt und nach dem letzten Schritt der Nachschub abgeschnitten. Alle **18.348 Bremsanforderungen** erreichen null mit den gerade bekannten Zügen. Jeder Schritt muss die maximal mögliche Abnahme einhalten, jeder Wechsel den geplanten Austritt als Obergrenze. Der tatsächliche Restwert geht über die Grenze. Der längste Halt zählt auch teilweise genutzte Züge. Das Modell setzt bereits verbrauchte Schritte voraus. Die Timer- und Reservierungsrennen der realen Ausgabe bleiben offen, siehe [Bremsgegenbeispiel](README.md#4--der-entscheidende-bremsfall).
- Der Versuch zählt Arbeit und simuliert Bewegungszeit. Er misst keine AVR-Takte. Das breite Produkt wird pro Besuch erneut gebildet. Schon eine gespeicherte 32-Bit-Änderung je Zug würde bei 25 Plätzen weitere 100 Byte kosten. Vergleich am gelinkten Programm erst nach Klärung der Übergabe. Die Hostprüfungen verwenden zusätzliche Vergleichsringe und Arrays, die ausschließlich zur Gegenrechnung dienen.

## Was kostet die Vorschau im SRAM?

[Archivierter Referenzlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) für [7b8ddb51](https://github.com/Nibbels/Repetier-Firmware/commit/7b8ddb5144220c13cfeeff3155acb191a4aacbfc). Der optionale Archivvergleich von [budget.py](budget.py) gleicht die vier ELF-Hashes zwischen den Berichten, die Abschnitte, das Queue-Symbol und die Diagnosewerte ab. Die Zahlen beziehen sich ausschließlich auf diese Referenz.

| Board | Statisch inkl. Queue | Vor Stack | Vordergrund, Diagnose | Interrupts, bedingt | Rechnerischer Rest |
|---|---:|---:|---:|---:|---:|
| RF1000 | 4.382 | 3.810 | 1.642 | 136 | 2.032 |
| RF2000 | 4.523 | 3.669 | 1.731 | 137 | 1.801 |
| RF2000v2 | 4.543 | 3.649 | 1.731 | 137 | 1.781 |
| RF2000-X44 | 4.391 | 3.801 | 1.726 | 137 | 1.938 |

Alle Angaben in Byte. Der Rest ergibt sich aus 8.192 minus statischer Belegung, Vordergrunddiagnose und angenommener Interruptverschachtelung. Die letzte Spalte bleibt **vollständig unangetastet**. Der Bericht weist keinen geprüften Rest aus. Stackobergrenze, Heap-Nutzung, gleichzeitig laufende Änderungen und betriebliche Reserve sind gesondert nachzuweisen. Siehe [A73](../../tools/task0034/global-a73-evidence.py) und [Freigabeprüfung](../../tools/task0034/p0-release-gate.py).

### Entwurf innerhalb der heutigen 1.565 Byte

Der [bisherige Ring](../../Repetier/MoveQueue.h) besteht aus 24 × 65 Byte plus Zeiger und drei Zählern. Das verknüpfte Symbol bestätigt die Gesamtgröße. Ein [PrintLine](../../Repetier/Motion.h) enthält 4 Byte Flags und Achsen, 16 Delta, 4 Vorschub, 28 Vorschau, 8 Profil, 4 Restschritte und 1 Auftrag.

**Prüfidee für das Datenlayout.** Nach der [Berechnung der Nachbargrenze](../../Repetier/MotionPlanner.cpp) könnten die vier Geschwindigkeitskomponenten und der Kehrwert des Vorschubs nur noch für den jüngsten und den eintreffenden Zug nötig sein. Für die [Restwegabfrage](../../Repetier/MoveQueue.cpp) wären XYZ-Norm und Betrag der E-Geschwindigkeit, Distanz und Beschleunigung zusammen 16 Byte. Den bisherigen Platz für zwei 16-Bit-Raten würde ein gemeinsamer quadrierter Eintritt belegen. Hinzu kommen 2 Byte Übergangslimit und 4 Byte zweiter Entwurf. Das ergibt 65 − 28 + 16 + 2 + 4 = **59 Byte pro Zug**. Zusätzlich sind 5 Byte bisherige Verwaltung, 40 Byte für zwei Rohvektoren mit Kehrwerten und vorläufig 8 Byte weitere Verwaltung angesetzt.

| Plätze | Mehrbedarf bei heutigen 65 Byte, ohne Zusatzfelder | Entwurf mit 59 Byte und 53 festen Byte | Differenz zu 1.565 Byte | Max. Byte je Zug bei 53 festen Byte |
|---:|---:|---:|---:|---:|
| 24 | 0 | 1.469 | −96 | 63 |
| 25 | 65 | 1.528 | −37 | 60 |
| 26 | 130 | 1.587 | +22 | 58 |
| 28 | 260 | 1.705 | +140 | 54 |
| 32 | 520 | 1.941 | +376 | 47 |

Das ist eine Feldrechnung. Die Größe des Forschungsrings auf dem Host sagt nichts über das gelinkte Layout aus. Zu prüfen sind insbesondere die Lebensdauer der Rohvektoren, Neuberechnung nach Änderungen, identische Restweg- und Zeitanzeige, der gemeinsame Speicher mit dem Direktprofil, die Leserechte des Executors und Übergänge mit zwei unterschiedlichen Schrittrastern. Schon ein zusätzlicher Wert von zwei Byte je Zug würde den 25er-Entwurf über das Budget heben.

**Entscheidung vor jeder Vergrößerung.** Zuerst muss die spätere Firmware im selben Build je Board weniger oder gleich viel statischen Speicher belegen wie die abgestimmte Ausgangsversion. Nur nachgewiesene dauerhafte Einsparungen dürfen die Differenz finanzieren. Stack inklusive verschachtelter Interrupts, Heap-Höchststand oder belegter Verzicht auf Allokationen und die vereinbarte Reserve müssen separat mindestens gleich gut abgesichert bleiben. Arbeitsfelder gehören in die Bilanz. Zusätzlich sind maximale Planungsdauer, UART-Dienstlücken, Timerlast und tatsächliche Füllstände mit Task0032/0039 und Task0043 zu prüfen. Die reale Queue bleibt bei 24.
