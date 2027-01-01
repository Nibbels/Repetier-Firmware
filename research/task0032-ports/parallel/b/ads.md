# Vier weitere Grundschritte und die doppeldeutige Statusabfrage

**Der Abbruch von #3003 ist auf RF1000 mit Binary V2 und 4 neuen
E-Schritten reproduzierbar.** Beide Lesarten des Statusbits ergeben
in diesem Fall dieselbe E-Menge. Die zeitliche Lage des veröffentlichten
Messwerts ist verschieden. Dieselbe Eingabe auf RF2000-X44 erreicht
im strikten Modell den Abschluss. Der [gesonderte Fehler beim
M112-Versuch auf X44](https://github.com/Nibbels/Repetier-Firmware/blob/8d327241e9088cc62f774a61786082752bb343c5/research/task0032-ports/parallel/a/STATUS.md)
bleibt davon unberührt. Keine Aussage zur gesamten CI.

## Eingabe und Zeitnull

[Aktuelles Arduino-Archiv](equivalent.md) zu `137bd167`, einschließlich
`task0032/mesh-live-source.zip` mit SHA-256
`fd10bad7adcbc6db630f2b39e0cbac2e0b37a4e626cea3ee002da74c7311c032`.
Das eingebettete Paket wird anhand von Manifest und Prüfsummen
kontrolliert. Der [Prüfer](ads.py) nimmt daraus Interpreter,
Befehlsmodell und Peripherien. Er benutzt die IRQ- und
Transportberichte des jeweiligen ELF. Er wiederholt gezielt den
[betroffenen Aufruf](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/nested_e_linked.py#L1449-L1522).
Die CI hat die Layoutprüfungen vor diesem Punkt durchgeführt.
Die lokale Diagnose führt keine eigene DWARF-Prüfung aus.

Bedingter Warmstart bei Takt null, CPU 16 MHz, erste Wandlung
gestartet. 80 Kommentarbytes ab 65.536, dann ab 1.936.000 der
geprüfte G1 mit den folgenden Befehlen. Insgesamt 208 Bytes im
Binary-V2-Versuch bei 640 Takten je Rahmen. Drei vorbereitete
X/E-Linien mit je 144 Primärschritten und je 144 E-Schritten.
Die neue Linie bringt acht X- und vier E-Schritte. Advance aktiv,
I = 36, ECMP null. Beide Ereignisordnungen bei Gleichheit mit
dem alten E-Timerziel werden getrennt ausgeführt.

## Ergebnisse

**Strikt auf RF1000** enden beide Aufrufe mit AdsStatusOverlap
für (2.079.881, 2.080.000, 2.081.321). Die erneuten Läufe setzen
nur die Lesart des ersten Statusbits als Eingang des vorhandenen
Sensormodells vor Beginn fest. Keine Änderung des Wandlungszeitpunkts,
der beiden vorausgehenden Messbytes oder einer Bewegung. Die
erste Übertragung ist bei Adresse 0x93 in Phase 4. Die DMS-
Veröffentlichung stammt in beiden Fällen aus einem späteren
Rahmen, mit dem Wert −1.234 und Sequenz 1.

| Programm und Status | Publikation aus Rahmen | Takt der Publikation | Ende | Betrag p bis | Ältester offener Bedarf in Takten |
|---|---:|---:|---:|---:|---:|
| RF1000 busy 0x9c | 3 | 2.274.065 | 2.973.142 | 23 | 57.819 |
| RF1000 ready 0x1c | 2 | 2.202.028 | 2.972.737 | 23 | 57.819 |
| RF2000-X44 strikt | 3 | 2.269.710 | 2.971.873 | 22 | 55.829 |

Die Spalten gelten für beide Ordnungen des alten E-Vergleichs.
Alle sechs abgeschlossenen Läufe lesen die 208 Bytes einschließlich
Softwareverbrauch und bestätigen die erwartete Antwortfolge. Sie
erreichen 440 Primärschritte, **656 E-Flanken mit 436 netto**
(546 vorwärts, 110 rückwärts), je acht Richtungswechsel,
keine nominelle Wiederholung wegen E, p = h = 0 am Ende. Aus
den Zwischenveröffentlichungen folgen h bis 99 und q = p − h
von −99 bis +1. Keine zweite Richtungswahl in einer Phase mit
durchgehend gleichem Vorzeichen und mindestens zwei offenen
Schritten. Der [gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/advance_chain_linked.py#L86-L121)
zählt auf X44 42 solche Phasen, auf RF1000 43.

Das betrifft einen vorbereiteten dichten Bewegungsanfang und einen
wirklich empfangenen Anschluss. Die 99 Vorhalteschritte gehören
nicht zur Geometrie der sechs V1-Referenzfahrten. Die Abweichung
von 72.037 Takten zwischen beiden Veröffentlichungen auf RF1000
verbietet es, die Zeitspur nur einer Reihenfolge weiterzuverwenden.
Ein gemeinsamer Endstand beweist keine identische Vorgeschichte.

## Wiederholung

Pro Prozess einmal das Modul `parallel.b.ads` unter Python 3.12
mit aktiven Assertions. Argumente in der Reihenfolge Arduino-ZIP
#3003, Ziel, Status, Eingabe und Timerordnung. Für RF1000 die drei
Statuswerte `strict`, `busy`, `ready`, für RF2000-X44 nur `strict`.
Eingabe jeweils `binary-v2`, Ordnung jeweils `cancel-old-match`
und `retain-old-match`. Die Ausgabe REJECTED bedeutet den
reproduzierten Abbruch. Eine Wahl der tatsächlichen Sensorreihenfolge
oder eine Änderung gemeinsamer Tests ist damit nicht verbunden.
