# Solo X44 · Aufrufgrenzen der Bibliotheksfunktionen

[Der Prüfer](solo_auto_libxz.py) ordnet je Bild vier Schreib- und
zwölf Lesestellen zu. Der Vergleich umfasst jedes mögliche Zielbyte
im Modell, einschließlich der unterschiedlichen Stackrahmen.
Die Befehlsadressen beziehen sich auf die beiden geprüften X44-Bauwege.

| Bereich | Schreiben | Lesen | Obergrenze |
|---|---:|---:|---|
| Initialisierung der Motorströme | 1 | 1 | Fünf Vorgaben, vier bestückte Treiber |
| `memcpy` | 1 | 1 | 96 Nutzbytes des Empfangsrahmens |
| `memcpy_P`, `memset` | 2 | 0 | 26 Bytes in einem Puffer mit 29 Bytes |
| `memcmp` | 0 | 2 | Vier lokale Profilvergleiche und zwei Vergleiche in der Bewegungswarteschlange |
| `strtod`, `strncasecmp_P` | 0 | 8 | ASCII-Nutzdaten bis zum ersten Nullbyte |

## Längen und Objekte

Die beiden Schleifen ab `0x36090` und `0x3609e` verwenden dieselbe
Basis `0x7f5`. Der erste Abbruch vergleicht den weitergeschalteten
Zeiger mit `0x7fa`, der zweite den Zähler mit vier. Für die Kopie in
`pendingEmergency` gilt die bisherige [Rahmenprüfung](solo_auto_rest.md).
Der Längenwert bei `0x724` gehört zum belegten statischen Rahmen.
Das Ziel beginnt im lokalen Rahmen bei Y+6, die Quelle bei `0x729`.

Für die Werkseinstellungen kommen zwei Aufrufer mit eigenen Puffern
ab Y+1 infrage. Die Tabelle ab `0x21f3` bestimmt die Länge der
Nullfüllung. Außerhalb der 22 Einträge liefert der Längentest null.
Beim Kopieren aus Flash liefern 15 Vorgänger die Konstanten für die
beiden Längenregister. Die Leseanweisung für den Programmspeicher fällt
außerhalb der Bestandsaufnahme für SRAM. Alle vier Bibliotheksschleifen
subtrahieren eins, bevor sie auf das nächste Byte zugreifen.
Bei Länge null wird kein Byte gelesen oder geschrieben.

Beim Vergleich der vier lokalen Profile belegen die beiden Argumente
jeweils 2, 18, 8 oder 8 Bytes. Der dritte Aufruf verwendet die zuvor
als Schleifenende ermittelte Adresse Y+9. Die beiden Vergleiche der
Bewegungsdaten verwenden die bereits geprüften [Queue-Indizes](solo_qual_xzqueue.py)
mit 65 Bytes je Eintrag. Geprüft werden die Bereiche 4 bis 19 und
24 bis 51 innerhalb desselben Eintrags für beide Argumente.
Ein früherer Unterschied kann die Zugriffe verkürzen.

## Zahleneingabe

Nur die ASCII-Auswertung ruft die Zahlenfunktion bei `0x33928` auf.
Nach der [vorherigen Prüfung](solo_auto_rest.md) steht das abschließende
Nullbyte spätestens an Position 95. Der Positionstest umfasst alle 256
Bytewerte. Leerraum, Plus, Minus, Ziffern, Punkt und Exponentenkennung
können die nächste Lesung auslösen. Keine dieser Klassen enthält null.
Das Lesen mit Abstand eins bei `0x3b75a` und `0x3b822` folgt nur
auf ein passendes Vorzeichen. Bei den Vergleichen mit NAN, INF und
INITY ist jedes Flash-Zeichen ungleich null. Ein Nullbyte der Eingabe
bricht daher den Vergleich ab. Der Vergleich der letzten fünf Buchstaben
setzt die Gleichheit der ersten drei voraus. Ein nach dem Lesen erhöhter
Zeiger allein bewirkt keinen weiteren Zugriff.

Die 22 Gegenproben verändern Befehle, Objektenden und Aufrufermengen.
Die bisherigen Annahmen über gültige Rahmen, Nullregister, Registererhalt
und die Lebensdauer der Empfangsdaten gelten weiter. Die Zuordnung
bewertet weder Zahlenwerte noch die Zulässigkeit eines Druckauftrags.
