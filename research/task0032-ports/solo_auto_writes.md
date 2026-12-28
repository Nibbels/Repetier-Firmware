# Solo X44 · Weitere 38 Schreibstellen über Z

[Der Prüfer](solo_auto_writes.py) beginnt bei den
[189 offenen Schreibstellen und 975 offenen Lesestellen](solo_auto_memory.md).
Er ordnet je **38 Schreibstellen** auf Arduino #2997 und Native #1433 zu.
Übrig bleiben **151 Schreibstellen und 975 Lesestellen**. Gezählt
werden Befehlsadressen. Ein Befehl mit zwei möglichen Zielbytes zählt
einmal.

| Gruppe | Stellen | Geprüfte Zielbereiche |
|---|---:|---|
| Vorbereitung der EEPROM-Änderungen | 17 | Zwei Einträge zu je 7 Bytes ab Y+1 bzw. Y+30 |
| Anhänge nach der letzten Dezimalziffer | 9 | Lokale Puffer Y+1…11, Y+4…15 und Y+10…25 |
| Geschwindigkeitsgrenze im Bewegungsplaner | 4 | Zwei 16-Bit-Ergebnisse ab Y+3 und Y+1 des Aufrufers |
| Vorheizprofile | 3 | ELF-Objekt `0x033b…0x0340` |
| Ende eines Wartevorgangs | 5 | Zeitstempel `0x0298…0x029b` und Statusbyte `0x02a0` |

## Wie der Prüfer die Ziele eingrenzt

Die drei Wege zum Aufbau der EEPROM-Änderungen erreichen die
Multiplikation mit sieben ausschließlich mit Index null oder eins.
Der Prüfer verfolgt beide Registerquellen rückwärts und prüft jedes
Zielbyte gegen die Grenzen des gewählten Eintrags im Stackframe.
Zwei Wege teilen sich die letzten vier Schreibbefehle ab `0x120ba`.
Dort müssen beide dieselbe Zielmenge ergeben.

Für die drei Dezimalausgaben stehen vor dem jeweiligen Anhang genau
zehn Bytes zur Verfügung. Der [bestehende Prüfer](solo_qual_posttext.py)
kontrolliert die Zehnerpotenzen und die Schleife. Je Stelle entfällt
eine führende Null oder es entsteht eine Ziffer. Die Einerstelle
erscheint immer. Vor jedem Schreiben wurden höchstens neun Ziffern
ausgegeben. Der Fehlerpfad mit Nullzeiger ist damit ausgeschlossen.
Alle Rückgabepositionen für eine bis zehn Ziffern lassen Platz für
den jeweiligen Anhang aus einem, zwei oder sechs Bytes. Der gemeinsame
Ziffernschreibbefehl bei `0x6e42` hat weitere Aufrufer und bleibt offen.

Bei `limitRestProfileSpeed` übergeben beide Aufrufe den Ergebniszeiger
auf dem Stack. Nach drei Bytes Rücksprungadresse, 18 gesicherten
Registern und 14 lokalen Bytes laden beide Ausgabepfade den Zeiger
aus Y+36 und Y+37. Der Prüfer verfolgt die beiden Bytes einschließlich
vorübergehender Verschiebungen von Y und prüft die Zeigerbildung im
Aufrufer.

Die Aufrufer von `PreheatProfiles::readStored` übergeben ausschließlich
null und eins. Die ersten beiden Bytes des Objekts werden einzeln
adressiert, die folgenden vier in Zweiergruppen. Bei `WaitOwner`
führen fünf Aufrufe auf vier lokale Instanzen zurück. Alle speichern
den Zeiger auf `Printer::inactivity`. Der Prüfer verfolgt ihn bis zum
Destruktor und kontrolliert den Registererhalt in `millis`.

## Wiederholung und Grenzen

`python3 -IB solo_auto_writes.py 2997.zip 1433.zip` erwartet beide
Originalarchive mit aktiven Assertions. Beide Läufe berechnen die
vorherigen X/Z-Zuordnungen neu. Die Zielmengen und die verbleibenden
Befehlsadressen müssen übereinstimmen. 14 Gegenproben je Bild ändern
unter anderem Index, Schrittweite, Pufferanfang, Stackübergabe und
Schreibabstand oder lassen das letzte Byte eines ELF-Objekts aus.

Die bisherigen Bedingungen für Stack, Registererhalt, Interrupts und
Objektlebensdauer gelten weiter. Insbesondere dürfen fremde indirekte
Zugriffe die abgelegten Zeiger nicht verfälschen. Die Ergebnisse beziehen
sich auf die beiden geprüften Programmbilder. `releaseProof=False`.
