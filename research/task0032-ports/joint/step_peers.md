# X44 · Fünf weitere Vordergrundstellen am STEP

**Vier der fünf übrigen Paare mit `0x2d216` sind beim ersten
wartenden TX in fortgesetzter Fahrt auf allen 10.196 gemeinsamen
Phasen abgedeckt.** Beim IN vor der Heizfreigabe (`0xe436`) bleibt
dieselbe Bedingung wie [direkt vor CLI](step_wire.md). Ein nominaler
Z-Schritt müsste fällig sein und zugleich E wegen fehlender Kapazität
warten. Ohne diesen Aufschub sind alle fünf Paare abgedeckt.

Der [Prüfer](step_peers.py) verwendet Arduino #2995, die
[beiden Rückstandsklassen](ready_age.md), die dortige durchgehende
autonome E-Uhr und das warme Timer0-Raster für die Vorgeschichte.
COMPA (A) zwischen dem ersten NOP und dem betrachteten TX ist
[bereits abgedeckt](booking.md). Es gelten die [Bedingungen für den
alten Schritt und den Folgeeintritt](step_retry.md), die normale
Vorgeschichte, die Besitzregeln für indirekte Speicherzugriffe und
die Annahmen der [Heizprüfung](step_run.md). Die Aussagen gelten bis
zur ersten RX-Lücke.

## Unmittelbare Vorgeschichte

Die letzten drei Pflichtöffnungen stehen je Zeile rückwärts ab der
unterbrochenen Stelle. [Das Terminalbyte](step_terminal.py) bleibt
bis dorthin null. Der Prüfer zählt die Zeiten entlang aller
Vorgängerketten. Vor der ältesten Öffnung steht ein normaler Befehl
oder die Fortsetzung eines Aufrufs nach RET.

| Vordergrund | Letzte drei Öffnungen, jüngste zuerst |
|---|---|
| `0xe432` | `0xe430`, `0xe408`, `0xe406` |
| `0xe434` | `0xe432`, `0xe430`, `0xe408` |
| `0xe436` | `0xe432`, `0xe430`, `0xe408` oder `0xe434`, `0xe432`, `0xe430` |
| `0xf08a` | `0xf086`, `0xf082`, `0xf07e` oder `0xf086`, `0xf082`, `0xf0c2` |
| `0x2b4f6` | `0x2b4f4`, `0x2b4f2`, `0x2b4f0` |

Ab der jüngsten Öffnung vergehen höchstens zwei eigene Takte, davor
für zwei Befehle zusammen höchstens vier. Die [Vorrechnung über zwei
Pflichtöffnungen](step_clock.md) bleibt dadurch mit dem [Eintritt bis
196](step_grant_entry.md) bei höchstens
`1.292 + 4 + 837 + 231 + 837 + 2 + 196 + 2 + 170 + 4 = 3.575`.
Ein dort ausgewählter COMPB (B) kann nicht noch einmal vor TX gewinnen.
Gewann stattdessen A, so kann sein nächstes Flag frühestens bei
`2.321 − 2 − 196 − 1.178 = 945` ab TX gesetzt werden.

## Prüfung aller Reihenfolgen

Auf jeder der 10.196 Phasen vergleicht der Prüfer die Präfixsuche
mit den 210 Dienstreihenfolgen. Die folgenden Werte gelten bei TX
bis 84 vor der genaueren Trennung der Rückwege. Die beiden
Auswahlobergrenzen sind getrennte Maxima über alle noch offenen Fälle.

| Vordergrund | Betroffene Phasen | Späteste A-Auswahl | Späteste Timer1-Auswahl |
|---|---:|---:|---:|
| `0xe432` | 165 | 472 | 1.407 |
| `0xe434` | 161 | 471 | 1.406 |
| `0xe436` | 10.196 | 471 | 1.386 |
| `0xf08a` | 10.196 | 471 | 1.122 |
| `0x2b4f6` | 10.196 | 471 | 1.126 |

In keiner Zeile genügt ein neues A nach dem eben beschriebenen
vorherigen A. Bei B verbleiben bis TX ab dem ersten NOP höchstens
426 Takte. Für alle übrigen Dienste reichen 111 Takte bis RETI,
bei einem vorherigen Timer1 auch 96 ab dem letzten freien Flagtest.
Damit gilt bei TX für TCNT1 die Obergrenze
`2 + 196 + 4 + max(837 + 426, 111 + 1.178, 96 + 1.178) = 1.491`.

* Die lange Z-Frist erfordert mindestens 3.000 Takte. Selbst
  `1.491 + 1.407 + 4 = 2.902` reicht dafür nicht.
* Alle offenen Fälle enthalten mindestens eine Auswahl vor dem neuen
  Timer1. Jede der fünf unterbrochenen Anweisungen lässt bereits danach
  eine Auswahl zu. Bei gesetztem Flag und positivem Rest hätte Timer1
  dort Vorrang gehabt. Die [Prüfung der beiden Abschaltungen](timer_retire.py)
  und die [Prüfung der Freigabe](step_retry.py) decken die Timerzugriffe
  bis zu den jeweils erforderlichen Stellen ab.
* Bei einem kurzen Aufschub mit Rest null reichen ab STEP bis zum
  alten RETI höchstens 271. Vor dem neuen Timer1 ersetzt der Prüfer
  die 386 durch 271 und stellt ab dem neuen Eintritt den alten
  gemeinsamen Abzug von vier Takten wieder her. Nur bei `0xe436`
  entsteht dann noch ein Einwand. Mit 241 Takten oder einer Freigabe
  bis 392 fällt auch dieser weg.

## IN, dann A, dann die lange Freigabe

Der einzige noch offene Ablauf hat genau eine Auswahl vor dem
neuen Timer1. Das IN kostet einen Takt. B und Überlauf können in der
gemeinsamen Phasenmenge frühestens bei 1.532 liegen. Gewinnt RX,
ist es spätestens bei `84 + 271 + 1 + 82 = 438` fertig, also vor
dem zweiten Byte. Sonst muss A an dieser Stelle gewonnen haben.
**Eine erste A-Auswahl ab 357 reicht**. Bei TX bis 74 genügt 347.

Die weitere Rechnung lässt A auch früher zu. Bei fälligem Z muss der
Flagtest bei `0x2d278` frei gewesen sein, um bis zum E-Aufschub zu
gelangen. Der [Bewegungspfad](step_grant_entry.md) mit null im
Terminalbyte kostet ab erstem NOP bis STEP mindestens 169 eigene
Takte. Der [E-Weg](step_capacity.md) ab STEP bis `0x2dcd4` dauert
mindestens 116, von dort bis zur letzten TCNT1-Probe sind es 48.
Damit beträgt der neue TOP mindestens
`118 + 169 + 3 × 66 + 61 + 116 + 48 + 160 − 4 = 866`.
Bis zum nächsten Test bei `0xe796` sind ab dem Vergleich höchstens
`(140 − 48) + 1 + 231 + 516 + 172 + 4 − 160 = 856` Takte möglich.
Das schließt einen zweiten Vergleich aus und spart zwei Takte.
Der neue Timer1 erreicht die drei NOPs spätestens nach 168, 169 und
170 eigenen Takten.

Die erste Lesung liegt spätestens bei
`84 + 271 + 1 + 231 + 516 + 168 + 33 = 1.304`. RX3 endet spätestens
bei 1.519. Wie [direkt vor CLI](step_wire.md) genügt für das dritte
Byteende ab TX ein Zuschlag von höchstens 25 auf die früheste
Rechnung mit 1.280 Takten. Die Prüfung kontrolliert zusätzlich den
einheitlichen Versatz bis zur Grenze und einen Takt darunter.

Für die [gemeinsame Flanke](step_grant.md) liegen hier IN und A
**vor** der Heizfreigabe. Die Rechnung verschiebt den Rest modulo
64 daher um 232. Jede kürzere A-Dauer zählt wie eine Verkürzung
des Vorlaufs zur ersten TOV3-Probe. Ohne A unmittelbar vor dem
unterbrochenen IN gelten die [Vorgängergrenzen](step_gate.md) auch
hier. Die letzte Anweisung dauert höchstens zwei Takte, also weniger
als der Abstand 13 bei Rest null. Eine lange Freigabe schließt den
Fehleraufruf bei `0xe604` aus. Damit bleibt
`2 + 111 + 170 + 4 = 287` innerhalb der verwendeten 312.

| E-Aufschub mit Z | Zuschlag bei 501 | Bei 516 | Offene Phasen bei RX 691, B/O 1.523 | Bei RX 968, B/O 1.206 |
|---|---:|---:|---:|---:|
| Ohne Advance | 0 | 10 | 1.663 | 1.862 |
| Advance vorwärts | 8 | 23 | 3.618 | 4.032 |
| Advance rückwärts | 10 | 25 | 3.624 | 4.032 |

Die Zahlen gelten bei TX bis 84. Bei TX bis 74 sinken die Zuschläge
um zehn, mindestens auf null. Die Phasen je Zeile können sich
überschneiden. Ein früheres Byteende belegt keinen Verlust.

Der gemeinsame Lauf verwendet `linked(g,start,ins,irq,archive)` und
`qualify(proof,case,split)` für die beiden TX-Grenzen, jeweils regulär
und unter Z15. Für die [Gegenproben](step_peers_test.py) mit aktiven
Assertions im Verzeichnis `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.step_peers_test
```

Der Befund setzt die beschriebenen Bedingungen voraus.
`releaseProof=False`.
