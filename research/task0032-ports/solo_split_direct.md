# Solo X44 · Alle TX-Startstellen im Timer1 von double

**Der lokale Versuch erreicht die erste Empfangslücke an allen 4.030 möglichen
TX-Startstellen im Timer1.** Der [Prüfer](solo_split_direct.py) verwendet den
vollen Graphen einschließlich Direktfahrt, Stoppen, Pause und leerem Auftrag.
Die Zeitbedingungen der [regulären Fahrt](solo_split_paths.md) bleiben bestehen.
Insbesondere muss das erste Byte innerhalb des TX fertig und RXC0 beim
TX-RETI sichtbar sein. Weitere Byteenden folgen frühestens nach jeweils
640 Takten. COMPB und Timer0-Überlauf dürfen frühestens bei Takt 1.532
ausgewählt werden. Bis dahin gelten dieselben Annahmen zu Prioritäten,
COMPA-Abstand, Puffer, Registern, Objekten, Stack und Interruptmasken.

| Geprüfte Größe | Ergebnis |
|---|---:|
| Zustände von Timer1 | 38.351 |
| TX-Startkontexte | 21.296 |
| Unterschiedliche Befehlsadressen | 4.030 |
| Kontexte der COMPA-Freigabe | 19 |
| Unterschiedliche Zeitfolgen mit Freigabeindex | 795 |
| Feste Verteilungen der COMPA-Auswahlen | 5.893 |
| Späteste erste / zweite / dritte UDR0-Lesung | 1.244 / 1.328 / 1.411 Takte |
| Spätestes erforderliches RX-Ende | 1.460 Takte |

Von den 4.031 Startstellen nach Berücksichtigung der RX-Priorität entfällt
0xdaa6, weil COMPA dort vor TX bedient wird. Bei den 19 Freigabekontexten
bleibt innerhalb der ersten sechs Auswahlen nur dasselbe Paar mit Rückkehr
nach 0x2de42 und 0x2dee2 wie in der regulären Fahrt. Dazwischen liegt keine
Öffnung. Die zweite COMPA ist frühestens ab der nächsten Auswahl nach einer
erneuten Freigabe zugelassen.

## Drei zu lange Folgen an 0xda92 und 0xda94

Die erste Rechnung ohne weitere Einschränkung liefert an 0xda92 eine und
an 0xda94 zwei zu lange Folgen. Nur diese beiden Startkontexte werden erneut
gerechnet. Zwei Zusammenhänge verhindern, dass die Abschätzung Kosten
unvereinbarer Zweige derselben Direktfahrt addiert.

1. Bei laufender Direktfahrt gehört die Richtungssteuerung bereits der
   Direktfahrt. Die Phasen 6 bis 9 erreichen bei 0xdc22 den Sprung nach
   0xdc66. Das erneute Einrichten der Richtung entfällt.
2. Die Maske aus 0x13948 bleibt in r28 erhalten. Für null folgen 0x13958
   und 0x1396e jeweils dem Weg nach 0x1395c und 0x14bb4 dem nach 0x14bb6,
   sofern erreicht. Für einen Wert ungleich null geht 0x1499a nach 0x1499c.
   In beiden Aufrufkontexten liegen je 1.336 Zustände zwischen Maskierung
   und den erreichbaren Tests. Kein Weg enthält beide Maskierungen. Der
   Prüfer kontrolliert auch r1 an den Vergleichen mit null.

## Warum der Direktauftrag die Richtung behält

Beim Start setzt die BSS-Löschung die Phase bei 0x0856 und den Eigentümer
bei 0x078b auf null. Für die Induktion gelten gültige Aufrufziele und
getrennte Bewegungsobjekte. Insbesondere dürfen indirekte Schreibzugriffe
den Eigentümer nicht ändern und die Phase des Direktauftrags allenfalls
löschen, wie beim Abschluss der Bewegung. Der Nachweis erfasst alle
direkten STS auf diese beiden Bytes.

- Von zehn Phasenschreibern setzen acht nur 0 bis 5 oder 10. Timer1
  veröffentlicht bei 0xdcf6 die Phase 6 oder 7. Noch unter Sperre folgt
  zwingend 0xdd00 mit dem Eigentümer 0xff. Danach gibt es in diesem
  Timer1 keinen anderen Eigentümerschreiber.
- Der Stopp bei 0xa13e kann 8 oder 9 nur aus 6 oder 7 bilden. Alle fünf
  Aufrufe gehen auf CLI zurück. Auch die dazwischen aufgerufenen Helfer
  erhalten die Sperre. So kann der Stopp keinen veralteten Laufzustand
  nach einem zwischenzeitlichen Besitzerwechsel veröffentlichen.
- Alle vier Eigentümerschreiber sind Timer1 zugeordnet. Bei laufender
  Direktfahrt bleibt die Phase auch unter einem Stopp ungleich null.
  Die Abfrage der Warteschlange ab 0x1d9c6 liefert bei 0xff immer null.
  Damit sind die beiden Schreiber des Werts 1 bei 0x1dfdc und 0x2d24c
  aus diesem Zustand unerreichbar. Der gesperrte Pfad von 0xdb9c bis
  0xdc22 schließt die Phasen 0 bis 5 und 10 aus.

Ohne die Eigentümerregel bleibt in beiden Maskenfällen je eine zu lange
Folge an 0xda94. Ohne Trennung nach Maske bleibt dort ebenfalls eine
offen. Gegenproben verändern jeweils eine Sperre, den Phasenvergleich
des Stopps, den Eigentümerwert oder die Verarbeitung von r28.

## Wiederholung

Nach dem [lokalen Bau](solo_split.md#wiederholung) mit exportiertem OBJDUMP ausführen.

```sh
python3 -B "$R/solo_split_direct.py" "$CURRENT" "$g/double"
```

Der Befund umfasst nur die erste Empfangslücke im laufenden Timer1
des Versuchsbildes. Die allgemeine Gültigkeit der Eintrittsbedingungen,
spätere Byteenden und das Zusammenwirken mit der Bewegung bleiben offen.
`releaseProof=False`.
