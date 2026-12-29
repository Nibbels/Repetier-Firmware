# Solo X44 · Indirekte Zugriffe der EEPROM-Verwaltung

[Prüfer](solo_auto_eepromxz.py) · [Gemeinsame Inventur](solo_auto_inventory.py)

Auf Arduino #2995 und #3000 sowie Native #1431 und #1436 stimmen alle
92 zusätzlichen Befehlsadressen und ihre Zielmengen überein. Je Bild
sind es 4.543 Kombinationen aus Befehl, Objekt oder Stackframe und
Zielbyte. Die Mengen enthalten auch konservativ einbezogene Alternativen.

| Geprüfter Bereich | Schreiben | Lesen |
|---|---:|---:|
| patchMask, PatchProvider und saveChecked | 1 | 27 |
| semanticInvalid | 0 | 8 |
| Host-Felder und Portauswahl in EEPROM::update | 2 | 1 |
| Werkseinstellungen, BlockEncoder und RecoveryPlan | 1 | 8 |
| SessionGuard, ReadyByteIO und Storage | 4 | 28 |
| Blockprüfung und BlockDecoder | 0 | 9 |
| Menüebene und Temperaturkanal | 1 | 2 |
| Summe je Bild | 9 | 83 |

## Felder, Masken und Schreibziele

Das Programm verwendet 88 gepackte Feldbeschreibungen und fünf separat
behandelte Motorstromwerte. Der Prüfer bestimmt Block, Anfang und Ende
aller 93 Felder und gleicht die 65 Einträge der Host-Tabelle einschließlich
ihrer Drahttypen ab. Für Block 19 gilt der physische Slot 23. Vor der
ersten Maskenprüfung greift die Änderung über M206 auf die alte Nutzlast
zu. Dafür gelten die Grenzen der Host-Tabelle. Die spätere Veröffentlichung
eines Ports benötigt zusätzlich das Schreibbit. Die Adresse `0xae6` hat
dieses Bit nicht. Würde sie zugelassen, ergäbe sich bei `0x12acc` der
Index 5 für eine Tabelle mit fünf Einträgen. Tatsächlich bleiben die
Indizes 0, 2, 3 und 4.

Die elf Aufrufstellen von `persist` haben insgesamt 19 Übergaben.
Drei Aufrufstellen teilen sich mehrere Sprungwege mit unterschiedlichen
Stackadressen. Zusammen mit den Druckgrenzen und den direkten Übergaben an
`saveChecked` entstehen Listen mit höchstens zwei Einträgen zu je sieben
Bytes. Der innere Überlappungsvergleich läuft damit nur für den zweiten
gegen den ersten Eintrag. Der Prüfer verfolgt die im Aufrufer gespeicherten
Zeiger und Anzahlen. Erst eine erfolgreiche Prüfung der ganzen Liste
erlaubt dem Provider den Zugriff auf die Nutzlast. Schreibstelle `0x1113e`
kann je nach Aufruf den Puffer ab Y+1 oder ab Y+30 im selben 71-Byte-Frame
verwenden. Beide liegen unter der gesicherten Referenz bei Y+63.

## Lebensdauer der lokalen Objekte

Die zwölf Paare aus Konstruktor und Destruktor der Sitzung begrenzen die
Nutzung von elf lokalen Speicherobjekten. Zwei Abschnitte von `loadFull`
verwenden dieselben Offsets. Der Prüfer ordnet 56 Aufrufe in diesen
Abschnitten einer Instanz zu, prüft die gespeicherten Referenzen bis zum
Aufruf und führt die Zuordnung entlang von 90 internen Kanten bis zum
Fixpunkt fort. Die Geräteadresse steht im ersten Wort von `Storage`,
die Kennung im zweiten. Bei der semantischen Prüfung stehen zwei
Vier-Byte-Masken in der 16 Byte großen Struktur des Aufrufers.
Der lokale Lesepuffer reicht bis Y+29, die Referenz liegt bei Y+31.

Bei der Wiederherstellung kopiert `0x12fb4` fünf Bytes ab `0x49f`.
Dort fehlt ein eigenes ELF-Symbol. Die Linkerkarte weist einen
`.rodata`-Beitrag dieser Länge zwischen `Lighting::White` und
`tempController` aus. Die initialisierten Daten enthalten den Reset-Wert
2 und die aktive Maske für die Blöcke 1 bis 21. Nur für diese Prüfung
ergänzt `with_recovery` eine Kopie der Objektliste um diese fünf Bytes.

## Decoder und beide Bauwege

13 Konstruktoraufrufe und 134 Leseaufrufe belegen die Decoder der
einzelnen Aufrufer. Zwei Hilfsfunktionen erhalten denselben Decoder
über zusammen drei weitere Aufrufe. Die Prüfung umfasst die Grenzen
des übergebenen Bereichs, die Blocklänge und die Nullrückgabe bei einem
ungültigen Feld. Die 21 Einträge der Sprungtabelle bei `0x35036`
verweisen in Arduino und Native auf unterschiedlich angeordnete
Zwischensprünge. Der Prüfer löst jeden Eintrag bis zur Zieladresse
auf und verlangt dieselben 19 Ziele in derselben Zuordnung.

Die 32 Gegenproben je Bild ändern 20 Befehle und drei Dateneinträge,
entfernen vier Objektbytes oder fügen fünf Vorgänger im Kontrollfluss
hinzu. Die manuellen Argumente zu einzelnen Verzweigungen und
Registerübergaben gelten für die geprüften Befehlsfolgen. Vorausgesetzt
bleiben die bisherigen Nachweise zu Menüebene, Temperaturkanälen,
Registererhalt, gültigen Stackframes und der Ausschluss fremder
indirekter Änderungen an lebenden Objekten. Der Nachweis betrifft die
SRAM-Zielmengen. Er erteilt keine Druckfreigabe.
