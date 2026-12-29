# X44 · Kann der leere Timer1 noch E freigeben?

**Im regulären Ablauf am Paar `0xec26 × 0xe438` hat die leere Queue
bereits Vorhalt null.** Der Leerlauf kann dort keinen neuen E-Vergleich
einschalten. Ein zuvor freigegebener Vergleich kann weiter anstehen.
Die letzte produktive Zeile kann selbst E freigeben, wie die
[stationäre Rückkehr](wait_return.md) zeigt.

## Herkunft des Vorhalts

Es gelten die [normalen Besitzer und Buchungen](wait_writers.md),
intakte Zustände ab Initialisierung, aktives Advance, unveränderte
Einstellungen, kein Fehler und kein Eingriff in die laufende Übergabe.
Der [Prüfer](wait_relax.py) führt zu jeder Queue-Belegung ein Merkmal
für positiven Vorhalt h. Selbst wenn jeder produktive Schritt und jeder
nahtlose Übergang beliebiges h erzeugen darf, bleiben 121 Zustände.
Alle 41 inaktiven Belegungen haben h = 0. Bei den 40 aktiven sind beide
Werte zugelassen. Das ist eine Abstraktion der normalen Übergänge an
Timer1-Grenzen, keine Aussage über jeden einzelnen Maschinenbefehl.

* Wiederholung behält den aktiven Platz. Nahtloses Weiterschalten bei
  `0x2d190` verlangt mindestens zwei Plätze und übernimmt den Nachfolger
  noch bei gesperrtem Timer1. Der [zweite Erschöpfungstest](timer_retire.md)
  vor `0x2d236` kann ohne Änderung derselben Felder nicht neu zutreffen.
* Vor dem stehenden Austritt `0x2d0aa` ruft `0x2d0a2` die
  Vorhaltberechnung mit Geschwindigkeit null auf. Auch die Rundung
  kann einen ganzzahligen Zielwert null nicht erhöhen. Beim Freigeben
  sinken h und der E-Saldo p um denselben Betrag. Der nominale Saldo
  q = p − h bleibt gleich.
* Als Gegenprüfung untersucht der Prüfer die direkten Erzeuger.
  Drei Aufrufe von `prepareDirectMove`, sechs von
  `offsetRelativeStepsCoordinates` und sechs von `moveWhile` trennen
  XYZ und E. Damit setzt der Planer den Faktor null. Der Scan tut dies
  ausdrücklich. Die normalen Wechsel am Bedienfeld, über M233 und bei
  der Werkzeugwahl warten auf `AllOutputs`. Der reguläre vollständige
  EEPROM-Ladevorgang verlangt außerhalb des Starts Ruhe. Leeren durch
  Stopp oder Abbruch hat eigene E-Sperren, die h löschen. Diese Prüfung
  der benannten Aufrufe erweitert keine Zeitgrenze auf Sonderabläufe.

## Gegenprobe mit abgelaufener Heizfreigabe

Ein vorbereiteter erschöpfter letzter Platz beginnt mit p = 0, h = 2,
DIR positiv, E-Vergleich aus und Z-Rest −8. 48 Versuche je Programm
variieren `TIMSK3`, `TIFR3` (je 0, 2, 4 oder 8) und den Leerlaufzähler
(0, 1 oder 70). Der erste Timer1 wertet selbst die Schnittmenge mit
`0x06` aus. Bit 3 ist auf X44 eine Negativkontrolle.

In 42 Fällen setzt der stehende Austritt h auf null und OCIE0A.
In sechs Fällen erkennt Timer1 den Ablauf. `0x312e0` überspringt
die Nullsetzung. Dann erreicht der **nächste** Timer1 bei leerer Queue
den Leerlauf mit h = 2, sofern keine Bereinigung dazwischenliegt.
Viermal sinkt nur der Zähler. Zweimal setzt `0xed0a` h auf null und
p auf −2. Die bestehende Fehlermarkierung verhindert bei `0x2eddc`
die Freigabe. Dieser Sonderfall widerlegt eine bedingungslose Annahme
h = 0. Er belegt keinen solchen Verlauf bei intakter Heizfreigabe.

## Eingespielter Vorhalt bei intakter Freigabe

1.928 weitere Fälle je Programm starten direkt bei `0xec26` mit
bereitem Z-Motor, Schwelle 320, aktivem Ausgleich, Intervall 36 und
ohne Entleerungsauftrag. Viermal umgeht Z-Warten den Leerlauf.
962-mal sinkt nur der Zähler, auch beim Übergang von eins auf null.
240-mal ist h bereits null. Beim Lösen des Vorhalts bleibt OCIE0A
360-mal gesetzt. Bei anfangs ausgeschaltetem Vergleich bleiben je
72 Fälle mit q = 0 oder einem einzelnen Gegenschritt maskiert.
**218-mal schreibt die gelinkte Firmware OCIE0A bei `0x2ee72`.**

Bei altem Zielabstand null oder eins bleibt das Ziel stehen. Sonst
setzt die Firmware OCR0A neu und berücksichtigt die Restwartezeit.
Ein erzwungener Folgevergleich ohne Zwischenzugriff ergibt 108-mal
weiteres Warten, 38 Richtungswechsel und 72 STEP-Pulse im Modell.
Die Häufigkeiten beschreiben das Prüfraster. Die Sonden bilden weder
eine durchgehende Zeitachse noch die Entstehung der Eingaben ab.

## Takte bis einschließlich RETI ab der alten CLI

Es gelten die [Z-Pfade und Zeitbedingungen](wait_vacant.md).
Der Pfad mit Freigabe bleibt im Graphen auch bei unbekannten
Endflags geschlossen. Die Zahlen sind obere Grenzen.

| Beim Lösen von h | Ziel null | Rest positiv | Rest negativ |
|---|---:|---:|---:|
| Freigabe zugelassen | 732 | 749 | 755 |
| Zusätzlich bereit, neue Zeitprobe und freie Endtests | 724 | 741 | 747 |
| Zusätzlich Termin in der Zukunft | 717 | 734 | 740 |
| Abgelaufene Heizfreigabe, ohne weitere Einschränkung | 655 | 672 | 678 |

Damit gelten 755 Takte für den künstlich eingesetzten Vorhalt,
678 für den geprüften Fehlerzweig und weiterhin höchstens 610 für
den normalen leeren Rückweg. Hieraus folgt keine neue UART-Frist.

Mit den [gebundenen Eingaben](../solo_auto.md#wiederholen) ab
`research/task0032-ports` liefern die vier Archive dieselben
1.212 angesprochenen Instruktionsadressen der Sonden und 8.679 im
Graphenvergleich. SHA-256 der sortierten JSON-Zeile mit Zeilenumbruch
`5b6ab114bce717ee49099e8dd65433b66344411b13bafa500e9ad067c49c3215`.

```sh
python3 -B joint/wait_relax.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B -m unittest joint.wait_relax_test
```

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
