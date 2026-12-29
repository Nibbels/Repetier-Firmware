# Solo X44 · Scanstart und erneuter Timer1-Eintritt

Im Arduino-Bild #2995 deckt der [Prüfer](solo_auto_scanentry.py) bei TX
bis 84 drei zusätzliche Paare in jeweils 10.196 Timerphasen ab. Weitere
13 Kombinationen aus Paar und Phase entfallen an anderen Stellen der
Schrittwiederholung. Die Tabelle zeigt den Vergleich unmittelbar nach der
[Menüprüfung](solo_auto_guard.md) ohne weitere COMPA-Grenze.

| Vordergrund | TX bis | Paare vorher | Paare danach | Abgedeckte Kombinationen zusätzlich |
|---|---:|---:|---:|---:|
| Breit | 84 | 347 | 344 | 30.601 |
| Fortgesetzte Fahrt | 84 | 262 | 259 | 30.601 |
| Breit | 74 | 326 | 326 | 9 |
| Fortgesetzte Fahrt | 74 | 247 | 247 | 13 |

Die drei Paare sind `0xe7a8 × 0x15686`, `0xe7a8 × 0x29b16` und
`0x31464 × 0x29b16`. Das vierte Paar mit denselben Adressen erfasst
schon der [doppelte Widerruf](solo_auto_joint.md). Unter der gesonderten
Voraussetzung einer Z-Schwelle ab 15 ändern sich die Zahlen um dieselben
Beträge. Bei COMPA ab 1.450 oder 2.531 bleiben die Masken erhalten.

## Erste Öffnung beim Scanstart

Der Drucksensor speichert bei `0x0438` den Beobachtungszustand, bei
`0x0439` das Byte mit der Rücksetzanforderung in Bit 0 und bei `0x043c`
die Z-Stufe. Für eine laufende oder widerrufene Beobachtung gilt an den
beiden Scanstarts und bei jedem Eintritt in den Widerruf ab `0x1ebce`,
dass die Stufe ungleich 3 ist. Das schließt den Aufruf bei `0x2b444`
ein. Die zusätzliche Invariante für die Dienstgrenze lautet, dass bei
Beobachtungszustand ungleich null entweder Stufe 4 oder die
Rücksetzanforderung vorliegt.

- Die Beobachtung beginnt im Zustand null. Die einzige Neueröffnung
  bei `0x9930` verlangt Stufe 4. Die Vorbereitung bei `0x9bee` verlangt
  eine laufende Beobachtung. Ein Widerruf setzt die Anforderung und
  lässt den Beobachtungszustand null unverändert.
- Die Übergänge zu Stufe 0 oder 1 folgen jeweils auf einen Widerruf.
  Stufe 2 setzt Stufe 1 oder den Widerruf einer frischen Stufe 3 voraus.
  Im ersten Fall ist bei bestehender Beobachtung die Anforderung gesetzt.
  Im zweiten Fall war die Beobachtung bereits null.
- Allein `0x910c` löscht das Rücksetzbit. Zum selben gesperrten
  Vorgang gehört der Test der vorher gelesenen Anforderung. Bei gesetztem
  Bit löscht `0x9118` die Beobachtung vor dem gemeinsamen Ausgang
  `0x912a`. Eine dort noch bestehende Beobachtung hatte folglich Stufe 4.
  Bis zur einzigen Veröffentlichung der Stufe 3 bei `0x94b4` prüft
  der Lauf 106 Befehlsadressen und 1.517 weitere Adressen in den
  aufgerufenen Funktionen. Die direkten Stufenwechsel in diesem
  Abschnitt vor der Veröffentlichung setzen 0 oder 1. Die Unteraufrufe und die
  [geprüften Interrupts](solo_tx_dms_zstage.md) können allenfalls
  Stufe 3 auf 2 zurücksetzen. Aus 4, 0 oder 1 ist damit die bei
  `0x9490` verlangte Stufe 2 unerreichbar. Die neue Stufe 3 erfordert
  also Beobachtungszustand null.

Die unabhängige Zustandsprüfung beginnt mit den drei Initialwerten aus
dem verknüpften Bild und erreicht 18 Kombinationen aus Beobachtung,
Rücksetzbit und Stufe. Die Prüfung folgt innerhalb des Dienstes dem
Kontrollfluss bis zur Veröffentlichung. Sie lässt vorsorglich vor jedem
Befehl einen Widerruf zu. Zwischen dem Löschen des Bits bei `0x910c` und
dem Löschen der Beobachtung bei `0x9118` kann die zusätzliche Invariante
der Dienstgrenze vorübergehend entfallen. Die Unvereinbarkeit von
Stufe 3 und bestehender Beobachtung gilt auch dort. Der Prüfer erfasst
alle 41 Vorgänger von `0x1ebce` im Vordergrundgraphen. Lässt die
Gegenprobe die Eröffnung in jeder Stufe zu oder überspringt sie die
Löschung bei `0x9118`, erreicht sie jeweils einen unzulässigen Zustand.

Beim Scanstart ruft `0xd850` zweimal unter derselben Sperre den Widerruf
auf. Bei Beobachtungszustand null überspringen beide Aufrufe das Schreiben
bei `0x1ebd8`. Andernfalls überspringen beide das Schreiben bei
`0x1ebf6`. Der Prüfer zählt die beiden Alternativen jeweils bis
einschließlich des Befehls nach der äußeren SREG-Wiederherstellung.
Ab `0x15686` genügen 167 Takte, ab `0x29b16` genügen 169. Die späteren
Öffnungen behalten ihre bisherigen Kosten.

## Gemeinsame Zeit einer Schrittwiederholung und des neuen Eintritts

Bei `0x2dc8a` muss die vorzeichenbehaftete 32-Bit-Frist
`512 − Zeitbasis` größer als die auf 32 Bit erweiterte, vorzeichenlose
Zählerphase sein. Die Frist liegt damit zwischen 1 und `0x7fffffff`.
Die Zeitbasis liegt zwischen `512 − 0x7fffffff` und 511. Selbst die
Addition des größten 16-Bit-TOP plus eins erreicht die Sättigung bei
`0x1000000` nicht. Dafür reicht schon die positive Frist.

Aus den [bisherigen Rückkehrkosten](solo_tx_retry.md) und den
[geprüften Schreiber- und Eintrittsbedingungen](solo_tx_reentry_clock.md)
folgt die gemeinsame Schranke ab `0x2d216`. Die Tabelle rechnet den
Abzug beim folgenden Eintritt auf die Rückkehrkosten an.

| Weg | Alte Rückkehr höchstens | Einsparung beim Eintritt | Gemeinsamer Anteil höchstens |
|---|---:|---:|---:|
| Z-Frist ohne Aufteilung | 382 | 3 | 379 |
| Z-Frist mit Aufteilung | 386 | 5 | 381 |
| Z-Flag bereits gesetzt | 381 | 0 | 381 |
| E-Aufschub | 285 | 0 | 285 |

Ab der ersten Auswahl im neuen Timer1 beträgt der Abzug gegenüber der
ursprünglichen Schranke 386 damit fünf Takte. Er ersetzt den bisherigen
Abzug von vier Takten. Die vorgelagerten 175 oder 177 Takte bei
`0xe7a8` bleiben erhalten. Alle Auswahlen vor dem erneuten Eintritt
behalten die ursprünglichen Kosten.

## Grenzen der Aussage

Die Scanstarts prüfen den Druckzustand und die Pause. Daraus allein
folgt keine leere Bewegungswarteschlange. Bei `Calibration::moveZ`
würde eine belegte Queue am Test bei `0x32738` den frühen Rückweg
erzwingen. Die bisherige Voraussetzung für die Belegung bei
`0xebf0` greift aber nur, wenn der Timer1 diesen Test erreicht. Der
lange Weg über `0xecda` kann ihn umgehen. Die frühere Prüfung der
Z-Korrektur bei `0x24784` lässt unter anderem eine Begrenzung durch
einen elektrischen Endschalter zu. Dessen zeitliche Stabilität ist
offen. Die drei Paare mit `0x32624` und `0x32626` bleiben deshalb in
der [bisherigen Zeitrechnung](solo_tx_scan_arm.md).

`prepare(archive,root)` prüft Archiv, ELF, die Initialisierung, zehn
veränderte Operanden und die zwei gelockerten Zustandsregeln.
`refine(case)` schneidet jede neu berechnete
Phasenmaske mit der bisherigen. Es gelten weiterhin die Bedingungen
der regulären ersten Empfangsfolge, einschließlich der geprüften
Schreiber, gültiger Objekte, Register und Stackframes. Die Zeitgrenzen
zeigen keine gemessenen Byteverluste. `releaseProof=False`.
