# Solo X44 · Empfang, Ereignisspeicher und Anzeige

[Der Prüfer](solo_auto_rest.py) setzt auf der
[Bewegungsprüfung](solo_auto_motion.md) auf. Bei Arduino #2997 und
Native #1433 sinkt die Zahl offener indirekter Schreibstellen je Bild
von 88 auf **63**, die der Lesestellen von 599 auf **330**.

| Neu zugeordnete Stellen je Bild | Schreiben | Lesen |
|---|---:|---:|
| Empfang, Notfallvorschau und gemeinsame Parser | 7 | 106 |
| Ereignisspeicher und Temperaturdaten | 2 | 51 |
| Menüebenen und Auswahl | 12 | 38 |
| Anzeige, Heizungsregler und Einstellungen | 4 | 58 |
| Vier Achsen in `extendLookahead` | 0 | 16 |
| Zusammen | 25 | 269 |

## Zwei Empfangsrahmen

`ReceiveFrame::append` hat zwei Aufrufer. Der statische Rahmen beginnt
bei `0x724`. Die Notfallvorschau verwendet im 110 Byte großen lokalen
Rahmen die Bytes Y+1 bis Y+101 für das Paket und Y+102 bis Y+110
für den Zustand der Sitzung. Fünf Verwaltungsbytes stehen jeweils
vor 96 Nutzbytes. Die Längenprüfung erfolgt vor dem Anhängen.
Der Schnellpfad für bekannte binäre Nutzdaten begrenzt die Kopie
zusätzlich auf die verbleibenden Eingabebytes und den freien Platz.
Die beiden Lesezeiger auf den USB-Ring verwenden den acht Bit breiten
Index ab `0x526`.

Für die binäre Auswertung werden alle 2.048 Kombinationen der Felder
N, M, G, X, Y, Z, E, F, T, S und P mit beiden Versionen und beiden
Textzuständen durchlaufen. Jedes gesetzte Erweiterungsbit verschiebt
das Textende um vier Bytes. Die gültigen Erweiterungen umfassen
höchstens elf Bits. Vor jeder erfolgreichen Übergabe muss die neue
Länge der erwarteten Länge entsprechen. Für den Textabschluss reicht
der Index im normalen Zweig bis 94, im frühen M117-Zweig bis 90.
Die Prüfsumme besteht aus den letzten beiden Bytes. Die Schleife
davor verarbeitet jeweils bis zu 21 Bytes.

Bei ASCII setzt erst der erfolgreiche Abschluss ein Nullbyte an
Position 1 bis 95. Die Leser für Leerzeichen, Vorzeichen, Ziffern,
Dezimalpunkt und Exponenten gehen nur nach einem passenden Zeichen
weiter. Das Lesen des Folgezeichens bei Z+1 setzt ein Zeichen
ungleich null voraus. M117 kann den Text weiter verkürzen.
`ResendEnvelope::ascii` erhält die Länge ohne Nullbyte. Der Prüfer
bindet die Aufrufer der gemeinsamen Leser einschließlich des lokalen
Rahmens und die beiden Multiplikationsroutinen, die den Zeiger
in Z erhalten. Die Mengen beschreiben mögliche Zielbytes und dürfen
mehrere Aufrufkontexte zusammenfassen.

## Ereignisspeicher

Alle drei Aufrufstellen von `EventLog::Service` übergeben `0x89e`.
Die Auswahl bei `0x30ba4` liefert null oder einen von zwei
35 Byte großen Datensätzen. Der Nullfall kehrt vor der Speicherung
des Zeigers in Y+66 und Y+67 um. Diese beiden Bytes bleiben bis
zu den Zugriffen unverändert. Der Ausgabewert in Y+1 und Y+2
liegt getrennt davon. Zwei Schleifen schreiben jeweils 26 Bytes
ab `0x17a7`. Die elf Lesezugriffe der späteren Seitenausgabe bleiben
offen. Dort hängt der Zeiger ab `0x18778` vom Seitenstatus ab und
kann im Kontrollflussmodell auch null sein.

## Anzeige und Bewegung

Für die Menüebene bei `0xbd0` findet der Prüfer im Vordergrund und
in den geprüften Interrupts drei direkte Schreibstellen. Alle drei
liegen im Vordergrund. Auf den Startwert null folgen das Zurücksetzen,
das Dekrement bei einer Ebene größer null und das Inkrement unterhalb
der Ebene fünf. Die Aufrufe zwischen dem Vergleich und dem erneuten
Laden vor dem Inkrement können die Ebene zurücksetzen. Aus den sechs
Ebenen folgen die Offsets für Menüzeiger, Positionen und obere
Zeilen. Die Anzeige nutzt außerdem die bereits geprüften zwei
Reglerzeiger und die Kanalnummer des Betts. Bei den Buchstaben X, Y
und Z entscheidet die Großschreibung zwischen zwei verschiedenen
Tabellen. Beide sind in den Zielmengen enthalten.

Für `extendLookahead` gelten die bereits geprüften beiden
[Warteschlangenindizes](solo_qual_xzqueue.md). Die zweite Adresse
der Achsenschleife entsteht aus der ersten durch Abzug von
65 mal dem linken Index und Addition von 65 mal dem rechten.
Das wird für alle 40 Paare einschließlich des Übergangs von 39 auf 0
und alle vier Achsen geprüft. Weitere 14 Lesestellen benötigen eine
zusätzliche Schranke für die aus einer veröffentlichten Zeile gelesene
Primärachse und bleiben offen.

## Reproduktion und Grenzen

```sh
python3 -IB fw/research/task0032-ports/solo_auto_rest.py 2997.zip 1433.zip
```

Der Lauf vergleicht alle neuen Zielmengen und die verbleibenden
Befehlsadressen beider Bilder. Je Bild müssen 23 Gegenproben
scheitern. Sie betreffen 14 Befehlsänderungen, fünf entfernte
Objektbytes und vier zusätzliche Kontrollflusskanten.

Die manuellen Pfadargumente gelten für die geprüften Befehlsfolgen.
Wie in den vorigen Stufen gelten die Annahmen zu intakten Objekten,
unveränderten Zeigern, unabhängigen Speicherbereichen, AVR-Aufrufregeln
und den berücksichtigten Interrupts. Insbesondere bleibt vorausgesetzt,
dass kein fremder indirekter Schreibzugriff den Menüstand, die Rahmen
oder die Tabellen verfälscht. Die Zuordnung ist kein vollständiger
Ausschluss solcher Zugriffe und keine Druckfreigabe.
