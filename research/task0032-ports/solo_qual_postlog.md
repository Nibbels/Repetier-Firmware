# Solo X44 · Leseschleifen mit Y-Fortschaltung

**In Arduino #2997 und Native #1433 liest `0x8786` genau 26 Bytes
aus dem Ereignisspeicher. `0x11078` liest höchstens 26 lokale Bytes
eines Aufrufers.** Die beiden Befehle `LD Rd,Y+` erhöhen Y nach dem Lesen.
Sie kommen zu den [Stellen mit konstantem Abstand](solo_qual_y.md) hinzu.
Die Zahlen beziehen sich auf Befehlsadressen im verknüpften Programm
und auf SRAM-Fenster, unabhängig vom Inhalt des EEPROM.

## Ereignisseite bei 0x8786

[Der Prüfer](solo_qual_postlog.py) verfolgt alle vier Aufrufe von
`EventLogPage::baseCrc`. Die [Objektprüfung](solo_qual_offset.md)
bindet das 200 Byte große Objekt `history` von `0x170a` bis `0x17d1`
und seine Adresse im Zeiger bei `0x16ed`.

| Aufruf | Herkunft | Gelesene Bytes einschließlich |
|---|---|---|
| `0x8866` | `0x1723` aus drei Übergaben an `0x87ac`, plus 10 | `0x172d…0x1746` |
| `0x184e0` | Konstante | `0x17a7…0x17c0` |
| `0x18f4e` | `history` plus 31 | `0x1729…0x1742` |
| `0x30b7c` | Konstante | `0x17a7…0x17c0` |

Die Funktion übernimmt den Startzeiger aus r18 und r19 in r16 und r17.
Unmittelbar vor der Schleife kopiert sie ihn nach Y und addiert 26 zum
Registerpaar r16 und r17. Nach jedem Lesen vergleicht sie das erhöhte Y
mit dieser Endadresse. Das letzte gelesene Byte hat Abstand 25.

## Blockdaten bei 0x11078

Die fünf Aufrufer von `writeBlock` übergeben in r20 und r21 jeweils
die Adresse des ersten lokalen Bytes. Die geprüften Rahmengrößen betragen
99, 80, 71, 29 und 82 Byte in der Reihenfolge `0x13210`, `0x13a30`,
`0x16ee2`, `0x1ac42`, `0x38bb2`.

`validPayload` liefert bei abweichender Länge null. Die Sonderprüfung
für Block 11 folgt erst nach dem Längenvergleich. Der Prüfer bindet die
[bereits beim Encoder verwendete Längentabelle](solo_qual_storage.md)
bei `0x21f3` ein und prüft die Schranke für alle 256 Blocknummern.
Die Tabelle hat maximal 26 als Eintrag. Oberhalb der Tabelle liefert
die Längenfunktion null.

Y bleibt zunächst am Anfang des Puffers. Die erste Schleife erhöht den
anderen Zeiger über Z und überträgt ihn nach r16 und r17. Nur wenn er
die in r10 und r11 berechnete Endadresse erreicht, ist die zweite
Schleife erreichbar. Diese vergleicht Y vor dem Lesen mit der Endadresse.
Bei Länge null entfällt jeder Zugriff in beiden Schleifen.

## Register und Geltungsbereich

Ergänzend zur [Rahmenprüfung](solo_qual_frame.md) verfolgt der Prüfer
für 160 Hilfsfunktionseinstiege die ursprünglichen Bytes von r7,
r10, r11, r16 und r17 über Registeränderungen, Stackablagen und
Rückgaben. Bei jeder erreichten Rückgabe müssen alle fünf Werte
wiederhergestellt sein. Das ergibt den Erhalt für endliche zurückkehrende
Aufrufbäume.

Vorausgesetzt sind die reguläre Initialisierung des Ereignisspeichers,
intakte Zeiger und Stackablagen, die geprüften Interruptbedingungen und
das Ausbleiben fremder indirekter Änderungen an diesen Daten.
Eine Aussage zur Korrektheit der Prüfsummen, zur EEPROM-Hardware oder
zu sämtlichen X- und Z-Zugriffen folgt daraus nicht. `releaseProof=False`.

Beide Bauwege weisen je 15 Gegenproben ab. Diese ändern unter anderem
Startadressen, Längentabelle, Registervergleich, Zeigerfortschaltung und
Registerrückgabe. Mit Python ab 3.11 und aktiven Assertions ausführen.

```sh
python3 -IB solo_qual_postlog.py 2997.zip 1433.zip
```
