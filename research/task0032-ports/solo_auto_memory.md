# Solo X44 · Der aktuelle GCode über sechs Funktionen

[Der Prüfer](solo_auto_memory.py) ordnet auf Arduino #2997 und Native
#1433 je **4 weitere Schreibstellen und 473 weitere Lesestellen** zu.
Nach der [Direktfahrt](solo_qual_xzdirect.md) waren 193 Schreibstellen
und 1.448 Lesestellen offen. Es bleiben **189 und 975**. Die Mengen
der offenen Befehlsadressen und die neuen Zuordnungen müssen auf
beiden Bildern übereinstimmen.

| Funktion | Schreiben | Lesen |
|---|---:|---:|
| Hauptschleife | 0 | 3 |
| `Commands::executeGCode` | 0 | 174 |
| `dispatchMachine` | 4 | 247 |
| `EEPROM::update` | 0 | 19 |
| `StartLine::runPrepared` | 0 | 23 |
| `rejectLegacySimulation` | 0 | 7 |

## Ein geprüfter Einstieg

Das ELF enthält ab `0x1690` zwei Plätze zu je 45 Bytes. Danach folgen
Leseindex, Schreibindex und Füllstand. Der Konstruktor setzt alle drei
auf null. Im untersuchten Vordergrund und den Interrupts schreiben
nur zwei direkte Befehle in `popCurrentCommand` den Leseindex.
Sie speichern nach dem Erhöhen entweder eins oder beim Erreichen
von zwei wieder null. Der Prüfer verfolgt die Null in r1 bis zum
zweiten Schreibbefehl.

`peekCurrentCommand` liefert bei leerer Schlange null. Andernfalls
multipliziert es den Leseindex mit 45 und addiert `0x1690`.
Die Hauptschleife kopiert beide Ergebnisbytes nach r16 und r17.
Erst danach prüft sie, ob mindestens eines der Bytes gesetzt ist.
Bei `0x3645e` bleibt ein einziger Vorgänger, der den Test bestanden
hat. Hier startet die Weiterverfolgung der beiden möglichen Adressen.

## Prüfung aller Aufrufer

Die [vorhandene Datenflussanalyse](solo_qual_xzstatic.md) verfolgt
das Registerpaar über Kopien, Verschiebungen und Funktionsargumente.
Für jede neue Befehlsadresse müssen sämtliche eingehenden Wege
denselben Abstand innerhalb eines Platzes ergeben. Insbesondere
erreicht `rejectLegacySimulation` den Befehl auch über den
[Parser](solo_qual_pointer.md) und dessen getrennten Schreibindex.
Die vier Schreibstellen bei `0xb878` bis `0xb87e` liegen an den
Abständen 18 bis 21. Alle 45 Abstände kommen bei den neuen Zugriffen
vor. Kein Ziel liegt in den drei Verwaltungsbytes.

## Wiederholung und Reichweite

Der Lauf erwartet die beiden unveränderten Arduino- und Native-ZIPs in
dieser Reihenfolge und Python mit aktiven Assertions. Er berechnet die
neun bisherigen X/Z-Zuordnungen erneut und zieht sie jeweils nur von
den noch offenen Adressen ab. Zwölf Gegenproben je Bild ändern die
Initialisierung, Indexgrenze, Rücksetzung, Platzgröße, Nullbehandlung,
Übergaben und Einzelabstände. Beim Verschieben der Vierergruppe auf
Abstand 42 scheitert der letzte Zugriff an der Platzgrenze. Eine
falsche Übergabe an `dispatchMachine` nimmt 293 Stellen aus der
Zuordnung, einschließlich verschachtelter Aufrufe.

Es gelten die bisherigen Bedingungen für Objekte, Registererhalt,
Interrupts und Stack. Fremde indirekte Schreibzugriffe dürfen den
Leseindex nicht verändern. Die Adressgrenze des Befehlsplatzes sagt
nichts über die Lebensdauer von Textdaten aus, auf die ein Feld
verweist. Die gesonderte Prüfung des Empfangspuffers und die
abschließende Abnahme bleiben offen. `releaseProof=False`.
