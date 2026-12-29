# Solo X44 · Bewegungsplanung und Druckablauf

[Der Prüfer](solo_auto_motionxz.py) ordnet für Arduino #2997 und
Native #1433 je **61 Lesestellen** zu. Bei direkter Ausführung nach
[solo_auto_finalxz](solo_auto_finalxz.md) bleiben **30 Schreibstellen und
186 Lesestellen**. Gezählt werden Befehlsadressen. Eine einzelne
Lesestelle kann auf mehrere mögliche Zielbytes zeigen.

| Gruppe | Lesestellen je Bild |
|---|---:|
| `MoveQueue::extendLookahead` | 14 |
| Aktiver Auftrag, erste Lage und Messkontext | 15 |
| DMS-Messring und Temperaturkanal | 8 |
| Referenzfahrt und modale Koordinate | 8 |
| Software-Endanschläge und Direktbewegungen | 8 |
| XY-Schrittpositionen und Druckauftrag | 8 |
| Gesamt | 61 |

## Bewegungswarteschlange

Der bestehende Prüfer für die Warteschlange liefert die beiden
Slotnummern im Bereich 0 bis 39. Das Achsenbyte an Position 2 beginnt
im genullten Speicher. Die Geometrie schreibt Werte von 0 bis 3.
Auch die Aufwärmeinträge belegen dieses Byte. Ihre Schleife beginnt
mit 4 und dekrementiert vor dem Speichern auf 3, 2, 1 und 0.
Direkte Schreibstellen auf die 40 Achsenbytes sowie die bereits
zugeordneten indirekten Interruptziele werden erneut geprüft.

Bei `0x3817c` und `0x38184` liest die Planung die Achse beider
Einträge. Für die spätere Auswahl bleiben alle vier Achsen möglich.
Der Gleichheitszweig kann die engere XY-Prüfung umgehen. Für jede
Kombination aus Slot `i` und Achse `a` wird die AVR-Adressrechnung
gegen `0xc63 + 65*i + 4*(a+1)` geprüft. Es folgen zwei Vierergruppen
und eine Zweiergruppe aus diesen Feldern sowie vier Bytes der
Skalierung ab `0x27e + 4*a`. Die lokalen Kopien von Achse und
Skalierungszeiger bleiben bis zur Verwendung erhalten.

Beim ersten Modell-Layer schützt der Nulltest den Zugriff auf
den aktiven Eintrag. Der Rückgabewert bei `0x1ee40` ermöglicht die
Lesegruppe ab `0x20714` nur für die Achsen 0 und 1. Im Druckdienst
erreicht ein zweiter Zweig die Lesestelle `0x332a8`. Er setzt ein
positives Ergebnis der Prüfung bei `0x30eb0` voraus. Diese schließt
einen leeren Zeiger aus. Die Interrupts bleiben bis zum Zugriff
gesperrt. Die Zählung umfasst den Vordergrundgraphen. Die früheren
Annahmen zu den Interrupts gelten weiter.

## Messung und Achsenwahl

Der Messring enthält neun Einträge zu je zwölf Bytes ab `0x3a4`.
Beim Kopfwert null wird Eintrag 8 ausgewählt. Sonst liefert das
Dekrement den vorigen Eintrag. Zwei Bytes der Kennung und vier des
Messwerts bleiben innerhalb desselben Eintrags. Die beiden weiteren
Leser verwenden die bereits überprüfte Temperaturkanalnummer 0 des
Hotend-Reglers.

Drei feste Aufrufer übergeben für die Referenzfahrt 0, 1 und 2.
Die modale Koordinate liest bei Achsen 0 bis 2 vier Bytes aus dem
48-Byte-Bereich bei Y+1 im Aufrufer. Alle sechs Wege zur Abfrage der
Software-Endanschläge werden geprüft. Die Parkroutine erhält auch
den Wert 3 und zweigt vor der Abfrage ab. Der Wert 2 benutzt eine
direkte Adresse. Die übrigen Werte wählen die XY-Tabelle ab `0x6b1`.

Die Direktbewegungen lesen vier Bytes ab `0xa56`, `0xa5e`, `0x472`
oder `0x863`. Die XY-Schrittwerte liegen an vier Positionen ab
`0xa46` im Abstand von jeweils vier Bytes. Auch der direkte Sprung
bei `0x2004e` übergibt eine geprüfte Adresse.

## Druckauftrag

Die Aufrufer übergeben den Auftrag bei `0xa9d` direkt oder über
lokale Zeiger. Im Rahmen ab `0x27d5a` liegt die Auftragsadresse bei
Y+6. Zwei Aufrufe übergeben zuerst Y+4, wo die Adresse von Y+6 liegt.
Beide Wörter bleiben bis zum jeweiligen Aufruf erhalten. Die
abschließende Zustandsprüfung liest die Bytes 0 und 5 des Auftrags.

## Reproduktion

```sh
python3 -IB fw/research/task0032-ports/solo_auto_motionxz.py 2997.zip 1433.zip
```

Je Bild müssen 26 Gegenproben scheitern. Sie ändern 15 Befehle,
entfernen drei Objektbytes, verfälschen zwei Startwerte und fügen
sechs Vorgänger hinzu. Beide Bilder müssen dieselben Zielmengen und
offenen Befehlsadressen liefern. Die manuellen Pfadargumente sind
an die geprüften Maschinenbefehle gebunden. Die bisherigen Annahmen
über Objektgrenzen, Aufrufregeln, Lebensdauer lokaler Daten und den
Ausschluss fremder indirekter Änderungen gelten weiter. Die offenen
Stellen begrenzen diesen Nachweis. Eine Druckfreigabe folgt daraus nicht.
