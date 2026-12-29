# X44 · Wo TX im Versuch mit zwei Öffnungen gewinnen kann

**Zwei feste Öffnungen schaffen zwei neue mögliche TX-Stellen.**
Für die Heizfreigabe mit freier Timer3-Probe reicht auch bei diesen
Stellen die Zeit bis zur ersten Empfangslücke unter den folgenden
Bedingungen. Eine eigene RXC0-Prüfung vor jeder Öffnung würde beide
neuen TX-Stellen im betrachteten Modell ausschließen. Das sind
Rechnungen für einen möglichen Umbau. Die Firmware bleibt unverändert.

## Gemeinsame Voraussetzungen

Die Zeit beginnt jeweils an der betrachteten TX-Auswahl. Der
Empfänger hat keinen Rückstand. Byte eins endet ab Takt 1 bis
einschließlich TX-Ende, weitere Byteenden folgen jeweils frühestens
640 Takte später. Der Empfänger und sein Interrupt bleiben aktiv,
RXC0 bleibt vom Byteende bis zur Lesung gesetzt. Nur RX entnimmt
Bytes. Der RX-Dienst braucht bis zu 82 Takte, davon 33 bis zum
abgeschlossenen Lesen. Bis zur ersten Lücke darf außer RX höchstens
ein COMPA mit 231 Takten vorgezogen werden. Das verlangt die
[autonome Trennung](../advance/spacing.md) bei I = 36 ohne erneute
Freigabe und die geprüften E-Zustände. Für andere höher priorisierte
Dienste gelten die unten genannten Ausschlüsse. Ein leerer Empfänger
bei einer TX-Auswahl allein sagt nichts über den ersten Byteabschluss.

Der [Prüfer](wait_slot_bound.py) zerlegt den Timer1-Graphen des
Arduino-Bildes #2995 am Übergang `0xecd6` nach `0xecda`. Beim
tatsächlichen Warten kostet der erste Teil ab `0xec26` auf 125
Graphzuständen höchstens 140 Takte. Ab dem Ziel kosten 393 Zustände
bis einschließlich RETI höchstens 509 Takte. Die beiden Werte
dürfen auf verschiedenen Wegen entstehen. Die Einfügung verwendet
die Zeitkosten der vorhandenen Befehlsfolge im [Interpretermesslauf](wait_slots.md).
Diese Rechnung setzt voraus, dass die beiden Teile, die Vektorzeiten,
die Sperren und die Speicherbesitzer beim Umbau erhalten bleiben.

## Zwei feste Öffnungen

| Auswahl des TX bei höchstens 84 Takten | Erste Lesung spätestens | Späteste benötigte RX-Auswahl |
|---|---:|---:|
| Bisherige CLI vor dem Z-Test | 491 | 458 |
| Vor dem zweiten zusätzlichen NOP | 1.251 | 1.386 |
| Vor der zusätzlichen CLI | 1.252 | 1.387 |

* An der bisherigen Stelle ist die erste neue Auswahl bei höchstens
  84 + 140 + 2 = 226. Gewinnt COMPA, folgt nach dem NOP die zweite
  Auswahl bis 458. RX endet bis 540, vor dem frühesten zweiten
  Byteende. Bis dahin reichen der selbstgesperrte Timer1 sowie
  COMPB und Überlauf frühestens bei 459. Das umfasst 14.488 warme
  Phasen. Der Vordergrund ist für diese erste Lücke unerheblich.
* Bei TX vor dem zweiten NOP liegt die nächste Auswahl bei höchstens
  85. Gewinnt COMPA, folgt nach der zusätzlichen CLI und der
  Timer1-Rückkehr die Heizfreigabe. Die erste RX-Auswahl liegt bei
  höchstens 85 + 231 + 1 + 509 + 392 = 1.218.
* Bei TX vor der zusätzlichen CLI liegt die erste Auswahl nach der
  Heizfreigabe bei höchstens 84 + 1 + 509 + 392 = 986. Gewinnt dort
  COMPA, folgt RX nach dem POP bis 1.219. Weitere RX-Auswahlen
  folgen nötigenfalls nach je 84 Takten. Die letzte liegt bei 1.387.
  Der letzte RX endet spätestens bei 1.469 vor Byte vier. Ein COMPA
  vor dem zweiten RX ist ebenfalls enthalten.

Für beide neuen Stellen müssen die nächste Timer1-Auswahl, COMPB
und Überlauf ab 1.388 liegen. Die [Phasenrechnung](wait_early.md)
ergibt 10.772 von 16.384 warmen Phasen. Mit den [CTC-Voraussetzungen](wait_deadline.md)
und freien Abschlusstests genügen bei der jeweiligen TX-Auswahl
TCNT1 bis 1.608 und die Summe aus gespeicherter Z-Zeitbasis und
TCNT1 bis 4.610. Die [Heizrechnung](wait_grant.md) braucht die
beiden freien Timer3-Proben und die dort genannten Bedingungen
für 392 Takte. Bei Überlaufflag null und TCNT3 bis 65.531 folgt der
früheste Überlauf bei 1.025, die zweite Prüfung liegt bis 1.005.
Für die längeren Wege mit 501 oder 516 Takten reicht die Rechnung
bei frühem E-Schritt an den neuen Stellen nicht aus.

## Vor jeder Öffnung erneut auf Empfang prüfen

Die Alternative setzt wie im [früheren Versuch](../solo_guard_hits.md)
sechs Takte je positiver Prüfung bis zur Auswahl und einen für die
anschließende CLI an. Bei gesetztem RXC0 und aktivem RX-Interrupt
kann TX nicht vor RX gewinnen. Verbraucht COMPA die erste Öffnung,
steht das Byte weiterhin an. Nimmt RX das Byte bereits in der ersten
Öffnung, muss die zweite Prüfung erneut positiv sein, um zu öffnen.
Ein einmaliger Test vor zwei festen Öffnungen schließt TX an der
zweiten Stelle nicht aus.

Ab der bisherigen TX-Stelle liegen die erste Auswahl bis 230,
die zweite bis 230 + 231 + 1 + 6 = 468 und die Lesung bis 501.
Beim ersten RX-Ende bis 550 ist noch kein zweites Byte fertig.
Bei weiter gesperrtem Timer1 reichen für COMPB und Überlauf
jeweils 469 als frühester Zeitpunkt. Das umfasst 14.448 warme
Phasen. Die Bedingung für die Länge der Heizfreigabe entfällt
für diese erste Lücke. Die Abfragekosten, das Ausbleiben neuer
Öffnungen bei leerem Empfänger und die Grenzen des veränderten
Programms müssen am neuen Bild geprüft werden.

## Wiederholung und Grenzen

Die [Tests](wait_slot_bound_test.py) setzen das erste COMPA-Flag
einzeln auf jeden der 16.384 Takte und prüfen auch die Lesefrist
bei Gleichheit, deaktivierten RX-Interrupt und fehlende zweite
Abfrage. Keines der Ergebnisse deckt die weiteren Empfangsfolgen,
beliebige Vorgeschichten, Abschaltungen oder die gesamte Bewegung
ab. Die Auswertung zählt keine Paare der unveränderten Firmware ab.

Mit [den Referenzeingaben](../solo_auto.md#wiederholen) unter
`research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_slot_bound.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_slot_bound_test
```

SHA-256 der Zeile mit `WAIT_SLOT_BOUND` einschließlich Zeilenumbruch
`113b7cba6fdd4f0809bcb211a8941f06d624c0653258b77f02a934465e1b3b4b`.
`firstGapOnly=True`, `compiledChange=False`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
