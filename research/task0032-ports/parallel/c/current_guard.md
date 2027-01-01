# Letzte Paarentscheidung für N57 → N59 auf f37aed6b

**Maßgeblich ist die zweite geschützte Lesung der Bewegungsbelegung.**
Im selben Ablauf muss sie spätestens bei I − 19 beginnen. I ist die
Auswahl des Timer1-Dienstes für die Entnahme von N55. Betrachtet wird
der reguläre Pfad mit N55, N56 und N57 als verbleibenden Plätzen.
Nach der Entnahme wäre N57 bei weiterhin fehlendem N59 bereits der
zweite Platz. Die Freigabe des Platzes in der ISR liegt später als I.
Bis zur Rückkehr läuft kein Vordergrund.

Der [Prüfer](current_guard.py) verwendet beide X44-Bilder aus der
[neuen Messreihe](current.md). Er bestimmt wie der
[frühere Prüfer](planner_guard.py) die kürzesten Pfade innerhalb von
`updateLookahead`. Direkte Aufrufe zählen als CALL, der Aufwand der
Helfer samt Rückkehr ist weggelassen. Zeiten in CPU-Takten.

| Abschnitt | Mindestarbeit | Spätester Beginn bei positiver Entscheidung |
|---|---:|---:|
| Funktionseintritt `0x151d6` bis erste LDS `0x15232` | 73 | I − 676 |
| Erste bis zweite LDS `0x15728` | 584 | I − 603 |
| Zweite LDS bis einschließlich OUT SREG `0x15740` | 19 | I − 19 |

Beide LDS lesen `0x1697` und dauern zwei Takte. Unmittelbar davor
steht je eine CLI. Der zweite Sperrabschnitt muss spätestens bei
**I − 20** beginnen. Bei Belegung unter drei erreicht die erste
Prüfung nach sechs Takten die Ablehnung. Fällt die Belegung zwischen
den Prüfungen auf zwei, setzt die zweite Prüfung den errechneten
Anlauf wieder auf null. Die Löschung beginnt bei LDS2 + 5 und ist
bei LDS2 + 9 abgeschlossen. Bei Annahme beginnt die Übernahme nach
vier Takten. Die Veröffentlichung des neuen Platzes ist ein späteres
Ereignis. Für einen Anschluss muss der Nachfolger auch bei der
Reservierung bereitstehen.

Für die [gesunde V1-Folge](current_floor.md) mit erfolgreichem erstem
TX-Versuch für N59 und Veröffentlichung seiner Quittung vor Aufruf des
G1 gilt daher **I ≥ S + 19.390**. S ist das erste Startbit von N58.
Ab frühestem TX-Kopf bei S + 18.709 sind mindestens der CALL bei
`0x294c6` mit fünf Takten und 676 Planertakte nötig. Weder das Ende
von LF59 noch der Abschluss der gesamten Rückantwort ist Voraussetzung.
Die Grenze ist notwendig. Sie lässt sich nicht von I einer Fahrt
mit anderem Sendestart abziehen.

## Wann Timer1 noch eintreten kann

Die vorbereiteten Fälle verwenden die Auswahl aus
[joint_start.py](../../joint_start.py) und die SREG-Regel aus
[solo_route.py](../../solo_route.py). Für den eintretenden Timer1
werden nur die Queue-Änderungen von `retireFront` und sein RETI
ausgeführt. Die Laufzeit des übrigen Interrupts ist nicht Gegenstand
dieses Tests.

* Ist Timer1 vor Ausführung einer CLI bereits auswählbar, kann die
  Entnahme vor dieser Prüfung erfolgen. Die betroffene LDS liegt dann
  frühestens bei **RETI + 1**. Die fortgesetzte CLI benötigt den
  ersten Takt.
* Bei Rückkehr eines anderen Dienstes unmittelbar zur CLI ist dieser
  Befehl noch geschützt. Selbst ein schon fälliger Timer1 muss warten.
  Bei Rückkehr zum vorherigen IN läuft dieses IN zuerst. Timer1 kann
  dann unmittelbar vor der CLI gewinnen.
* Im verwendeten Modus `mesh` kann Timer1 nach erfolgreicher zweiter
  Prüfung direkt vor dem RJMP bei `0x15742` eintreten. Der Prüfer
  erreicht genau LDS2 + 19. Die Gegenprobe `delayed` schützt auch
  nach diesem OUT den nächsten Befehl. Mit dem zweitäktigen RJMP
  liegt der erste mögliche Eintritt bei LDS2 + 21. Die Messreihe
  entscheidet keine Hardwarefrage zur Sperre nach OUT.

## Vier Vorstarteinträge

Bei leerer Queue und aktiver Pfadoptimierung prüft der Test die
Platzwahl ab `0x28a46` und die Veröffentlichung ab `0x2927e`
als getrennte Abschnitte mit vorbereitetem Folgezug. Bei Restzähler
1 oder 70 bleibt es vor der Paarprüfung bei null Plätzen. Bei Rest
null stehen ohne zwischenzeitliche Entnahme vier Warmups vor dem G1.
Das letzte Warmup sperrt die Paarung trotz Belegung vier. Das Ziel
`0x15338` wird 54 Takte nach der ersten LDS erreicht, bei Schreibindex
null nach 57. Es gibt keine zweite Prüfung. Der Test umfasst die
Anfangsindizes 0, 36, 37 und 39. In der Messreihe zählen die tatsächlich
beobachteten Veröffentlichungen und Entnahmen.

Ab `research/task0032-ports` mit CPython 3.12, NetworkX 3.4.2 und
aktiven Assertions ausführen.

```sh
python3 -B -m parallel.c.current_guard /pfad/18417850806.zip /pfad/18417686577.zip
```
