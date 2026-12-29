# Solo X44 · Profile, TWI-Übertragung und Messdaten

[Der Prüfer](solo_auto_profilexz.py) ordnet je Bild weitere
**3 Schreibstellen und 22 Lesestellen** zu. Der Lauf verwendet die
[Rasterschranke](solo_auto_scanxz.md) und die [vorher geprüften
Zähler und Medienzustände](solo_auto_finalxz.md).

| Bereich | Schreiben | Lesen |
|---|---:|---:|
| Seitenkopie und ProfileIO-Objekte | 1 | 3 |
| Profil schreiben und rücklesen | 0 | 4 |
| Aktiver TWI-Puffer | 2 | 1 |
| Optionale Referenz und letzte Messwerte | 0 | 10 |
| Drift-Ring | 0 | 4 |

## Welche Daten die Übertragung erreichen

Vier Aufrufer übergeben Nutzdaten an `writePage`. Die Kopierschleife
liest höchstens 64 Bytes. Ihre Fortschrittsprüfung zieht das untere
Byte des Anfangszeigers vom unteren Byte des aktuellen Zeigers ab.
Das Ergebnis stimmt für alle 256 Anfangsbytes und alle zulässigen
Längen, auch beim Übertrag. Das Ziel beginnt bei Y+3 hinter den zwei
Adressbytes. Acht Aufrufer übergeben bei `read` eigene lokale Fenster.
Die jeweilige ProfileIO-Instanz liegt über einen gespeicherten Zeiger
im zugehörigen Aufrufer. Die Auswertung trennt die Datenfenster von
den beiden Abfragen des ProfileIO-Flags bei `0x72a8` und `0xa2a8`.

Der Start bei `0x2a7e4` belegt im Leerlauf einen aktiven Transfer und
einen Puffer. Abbruch und Abschluss lösen beide Bindungen. Der Dienst
prüft die Identität des aktiven Transfers vor jedem Zugriff. Das untere
Adressbit legt Sende- oder Empfangsrichtung fest. Jeder der drei
Datenzugriffe prüft den bisherigen Index gegen die Länge. Beim Empfang
haben das letzte Byte und frühere Bytes getrennte Zielmengen.
Leere Bereitschaftsabfragen berühren keine Nutzdaten.

| Eigentümer | Senden | Empfangen |
|---|---|---|
| Kraftsensor | 1 Byte | 3 Bytes |
| Ereignisspeicher | bis 58 Bytes ab `0x1721` | bis 56 Bytes ab `0x1723` |
| Profil | bis 66 Bytes samt Adresse oder nur 2 Adressbytes | bis 64 Bytes im Aufrufer |

Die Prüfung behandelt die Fenster als Obermengen. Der synchrone
Pfad wartet auf den Abschluss oder bricht die Übertragung ab, ehe
er die lokalen Daten freigibt. Die anderen beiden Eigentümer halten
ihre Puffer in statischen Objekten.

## Rastergrenzen beim Speichern

Zwei Aufrufer erzeugen leere Profile. Die beiden übrigen übernehmen
beide Höchstindizes vor dem Speichern in den Kopf. In ihren Aufrufbäumen
kann nur `discardScans` das Raster löschen. Im Maschinenbefehl
erfordert `meshEditAllowed` einen inaktiven Scan. Beim Speichern
während des Scans verschiebt die gesetzte Sperre das Verwerfen bis
nach dem Rücksprung. Die Längenberechnung im Kopf und die spätere
Indexberechnung verwenden daher dieselben Grenzen. Der Prüfer
durchläuft für alle Achsenpaare die Seiten zu höchstens 64 Bytes
und beide Wortschleifen.

## Überlagerte Messdaten

Die optionale Referenz ist null oder zeigt auf zwei Bytes bei
`0xa26`. Die jüngsten Messwerte liegen im Objekt `scanPressure`.
Bei Zähler null ist für die Adressrechnung auch die Position vor
dem ersten Eintrag berücksichtigt. Daraus folgt keine Aussage über
die Gültigkeit eines fehlenden Messwerts.

Der Ringzeiger bei `0x9d2` liegt im selben Speicher wie der Kandidat
der Kurvenanpassung. Die Prüfung umfasst darum auch die indirekte
Kopie bei `0x19e04`. Ihre Aufrufkette verlangt das gelöschte
Drift-Flag. Vor der Aktivierung des Driftmodus setzt die Firmware den
Ringzeiger zurück. Bei der Aufzeichnung schaltet sie nach Position
sieben auf null weiter. Beim Lesen des Vorgängers wird aus null
wieder sieben.

## Nachprüfung und Grenzen

```sh
python3 -IB fw/research/task0032-ports/solo_auto_inventory.py --pending 2995.zip 1431.zip 3000.zip 1436.zip
```

Je Bild müssen 29 Gegenproben scheitern. Die Pfadargumente sind an
die überprüften AVR-Befehlsfolgen und deren Aufrufstellen gebunden.
Es gelten die bisherigen Annahmen zu Aufrufregeln, Objektgrenzen,
Lebensdauer und fehlenden fremden Änderungen über indirekte Zeiger.
Hierzu gehört die alleinige Zuständigkeit des aktiven Transfers
für seine Zustandsfelder während der Übertragung. Die Speicherzuordnung
prüft weder den physischen Bus noch die Eignung für den Druck.
