# Solo X44 · X und Z in aktiven Stackrahmen

**Für 307 Schreibstellen und 279 Lesestellen führt der
[Prüfer](solo_qual_xzframe.py) die Adresse auf lokale Bytes im eigenen
Rahmen oder im Rahmen eines Aufrufers zurück.** Die 586 Befehlsadressen
stimmen in Arduino #2997 und Native #1433 überein. Aus der
[Bestandsaufnahme](solo_qual_post.md) für X und Z bleiben nach diesem
Schritt 913 Schreibstellen und 2.398 Lesestellen ohne Zuordnung.

| Adressierung | Schreiben | Lesen |
|---|---:|---:|
| X | 28 | 16 |
| X danach erhöht | 70 | 15 |
| X vorher verringert | 4 | 0 |
| Z mit festem Abstand einschließlich null | 192 | 215 |
| Z danach erhöht | 13 | 33 |
| Gesamt | 307 | 279 |

## Woher die Adressen kommen

Der Lauf beginnt bei 647 Einstiegen im Vordergrundgraphen. Er verfolgt
jedes Registerpaar als Abstand zum Stackpointer beim Eintritt oder als
Abstand zu einem übergebenen Registerpaar. Andere Werte bleiben
unbekannt. Die Übernahme des Stackpointers nach Y, Registerkopien,
erkannte konstante Additionen und Subtraktionen sowie die Fortschaltung
bei Speicherzugriffen führen diese Angaben weiter. Bei zusammenlaufenden
Wegen behält der Prüfer nur übereinstimmende Angaben.

Abgelegte Register und der Rücksprung zum Aufrufer zählen nicht zum
lokalen Speicher. Eine Adresse muss bei jeder erreichbaren Nutzung auf
ein reserviertes lokales Byte zeigen. Bei Übergabe durch mehrere
Funktionen gilt das für alle eingehenden Aufrufe. Eine unbekannte
Herkunft oder ein Zyklus in dieser Rückverfolgung lässt die Stelle offen.
Die [Rahmenprüfung](solo_qual_frame.md) liefert die Voraussetzungen für
die Änderungen des Stackpointers, Y und das Nullregister.

Über Aufrufe hinweg verfolgt der zusätzliche Lauf die Register r2 bis r17.
Er prüft die Sicherungen und Rückgaben für jeden erreichten Einstieg.
Für `0x3c45a` verwirft er r8 und r9. Für `0x3c51c` und `0x3c552`
verwirft er wegen r16 das ganze Registerpaar für Adressen. X und Z
selbst gelten nach einem Unteraufruf als unbekannt.

## Schleifen und Gegenproben

Bei 80 Kopier- und Löschschleifen rekonstruiert der Lauf die Zahl der
Durchläufe aus dem geladenen Zähler und dem Rücksprung nach Dekrement.
67 davon liefern mindestens eine der zugeordneten Befehlsadressen.
Zum Beispiel schreibt `0x7240` 64 Bytes ab Y+3. Die Stelle zählt
einmal, alle 64 Adressen müssen in den lokalen Bytes liegen.

Sechs Änderungen an unterschiedlichen Stellen lassen im gemeinsamen
Gegenlauf jeweils die betroffene Zuordnung entfallen. Sie verändern
die Schleifenlänge, den ersten oder letzten Pufferplatz, die Kopie nach
Z, einen festen Abstand und eines von mehreren übergebenen Argumenten.
Eine siebte Änderung stellt bei `0x8738` das falsche Register wieder her
und muss die Rückgabeprüfung abbrechen.

Der Nachweis gilt für die gebundenen Programme unter den dokumentierten
Stack- und Interruptbedingungen und bei intakten gesicherten Bytes.
Er garantiert die Zugehörigkeit zu lokal reserviertem Speicher.
Die Grenzen einzelner C++-Objekte innerhalb desselben Rahmens, deren
Initialisierung und die übrigen X- und Z-Ziele bleiben getrennt zu
prüfen. `releaseProof=False`.

```sh
python3 -IB solo_qual_xzframe.py 2997.zip 1433.zip
```

`verify(code, graph)` gibt die Menge der geprüften Befehlsadressen zurück.
`analyze(code, graph)` liefert zusätzlich die jeweiligen Rahmen und
Bytepositionen sowie die offene Menge für anschließende Prüfungen.
