# X44 · Mehrere TX im selben Timer1

**Bei fortgesetzter Fahrt bleiben unter den folgenden drei Bedingungen
zehn der 251 Paare offen.** Für diese zehn genügt eine Untergrenze
von 1.398 Takten bis zur nächsten Timer1-Auswahl ab dem betrachteten TX.
Im breiten Modell bleiben 25 von 315 Paaren. Bei mindestens 1.415
Takten bleiben dort noch die [zwölf Fehlerpaare](faults.md).

1. Zwischen der unmittelbar vorherigen TX-Auswahl und der betrachteten
   Auswahl im selben Timer1 hat mindestens ein COMPA (A) stattgefunden.
2. Im selben Abschnitt hat kein COMPB (B) stattgefunden.
3. UDRE0 war spätestens 640 CPU-Takte nach Ende des unmittelbar
   vorangegangenen Schreibens von UDR0 wieder sichtbar.

Der [Prüfer](later.py) verwendet dafür alle 14 Stellen und die
Kurven nach dem [Nachlauf](verification.md). Die drei Bedingungen
sind gesondert nachzuweisen. **Ein einziger unbekannter Vorgänger
allein beseitigt kein vollständiges Paar.** Die Ergebnisse enden mit
der ersten Empfangslücke und gelten im Modell von Arduino #2995.

## Welche Vorgeschichte wie viele Paare offen lässt

Die Tabelle verwendet TX bis 84, ohne weitere Frist für Timer1.
Jede Zeile beginnt beim gleichen geprüften Ausgangsstand. Die letzten
beiden Zeilen beziehen die fünf längeren Wege bei `0x28454`, `0x2ca4e`,
`0xe8f4`, `0xe8f6` und `0xe802` ein. Die übrigen Zeilen übernehmen
die dortigen 95 bzw. 75 Paare unverändert.

| Bedingung im selben alten Timer1 | Profil | Breit | Fortgesetzt |
|---|---|---:|---:|
| Mindestens ein früherer TX | `prior1` | 315 | 251 |
| Mindestens zwei frühere TX | `prior2` | 292 | 232 |
| Mindestens drei frühere TX | `prior3` | 281 | 225 |
| Mindestens fünf frühere TX | `prior5` | 116 | 90 |
| Mindestens sechs frühere TX | `prior6` | 95 | 75 |
| Drei frühere TX, seit dem drittletzten kein B | `prior3NoB` | 144 | 109 |
| Vier frühere TX, seit dem viertletzten kein B | `prior4NoB` | 95 | 75 |
| A seit einem früheren TX | `withA` | 222 | 177 |
| A und kein B seit einem früheren TX | `withANoB` | 124 | 94 |
| A seit dem unmittelbar vorherigen TX | `lastWithA` | 203 | 162 |
| A und kein B seit dem unmittelbar vorherigen TX | `lastWithANoB` | 114 | 84 |
| Bedingungen 1 und 3 | `offeredWithA` | 159 | 130 |
| Bedingungen 1 bis 3 | `offeredWithANoB` | 25 | 10 |

Die vorherigen TX zählen jeweils ab der ersten Auswahl des betrachteten
Abschnitts. Bei längeren Folgen darf man an jeder früheren TX-Auswahl
neu beginnen. Die Meldung `openUpper` enthält die Zahl der verbleibenden
Paare und die Summe ihrer ursprünglichen offenen Phasen. Der Prüfer
entfernt nur vollständig abgedeckte Paare. Eine verbleibende Zeitgrenze
oder eine im Modell mögliche Kombination belegt keine tatsächliche Ankunft.

## Betriebsbedingungen

Es gelten die [Bedingungen ab TX](../solo_tx_print.md) mit den 10.196
gemeinsamen Timerphasen, die [UART- und Objektbedingungen](../solo_auto_uart.md)
seit abgeschlossener Initialisierung und der [wache Prozessor](late_clock.md).
Auch im betrachteten Abschnitt vor TX gelten der reguläre Bewegungspfad,
das [durchgehende PWM-Raster](../solo_tx_grid.md) mit den
[warmen Dienstzeiten](../solo_tx_rearm.md), die
[autonome E-Uhr](../solo_auto_cooldown.md) bei I = 36 ohne verkürzten
Rest oder Neufreigabe und mindestens 640 Takte je Byte in beiden
Richtungen. Die Frist in Bedingung 3 ist zusätzlich. Das Zielbyte
endet im betrachteten TX. RX ist freigegeben und ohne Rückstand an
jeder TX-Auswahl. Ein älterer RX hätte Vorrang.

## Senderegister und Ring

Ohne UDRIE0 beim Eintritt kann kein TX im Timer1 folgen. Ein früherer
leerer TX hätte UDRIE0 gelöscht. Bis zur Rückkehr läuft kein Produzent,
und keiner der zugelassenen Interrupts kann das Bit wieder setzen. Jeder
frühere TX hat daher genau einmal UDR0 beschrieben und den Lesezeiger
weitergeschaltet. Das Ende der Schreibung liegt bei Takt 42.
UDRE0 erfordert die Übernahme ins Schieberegister. Zwischen zwei
Übernahmen liegen mindestens 640 Takte. Das erste Byte kann bei leerem
Schieberegister sofort übernommen werden. Deshalb ist die zweite
TX-Auswahl bereits kurz nach der ersten möglich. Die dritte braucht ab
der ersten mindestens **42 + 640 = 682** Takte.

Bei n früheren TX und F veröffentlichten Bytes beim Timer1-Eintritt
scheidet F < n aus. Bei F = n kostet der letzte leere Dienst 61.
Für n < F ≤ n + 4 genügt die [74er-Klasse](txready.md), weil ein
veröffentlichter Marker vier nachfolgende Bytes braucht. Der Prüfer
dreht den Ring auf Lesezeiger null und prüft alle F, n und zulässigen
Markerabstände. Bei drei früheren TX genügen also bis zu sieben Bytes
beim Eintritt. Für alle drei Bedingungen oben und TX bis 74 verbleiben
23 bzw. neun Paare, mit Timer1 ab 1.405 bzw. 1.388 Takten noch elf bzw.
null. Ein Abstand von mindestens 640 Takten zwischen TX-Auswahlen
wäre als Annahme zu streng.

## Vorwärtsrechnung bis zur Auswahl

| Ziel | Eigene Takte ab `0xe7a4` höchstens | Frühere TX höchstens | Davon ohne zwischenzeitlichen B höchstens |
|---|---:|---:|---:|
| `0xe7a8` | 2 | 1 | 1 |
| `0x2d216` | 179 | 2 | 2 |
| `0xe7f4`, `0xe7f6` | 695, 696 | 4 | 3 |
| `0xec24`, `0xec26` | 692, 693 | 4 | 3 |
| `0x31464` | 931 | 6 | 3 |
| `0x31478`, `0x3147c` | 1.122, 1.124 | 6 | 4 |

Der längste Zugang braucht höchstens 1.124 eigene Takte.
Bis unmittelbar vor Takt 4.032 können höchstens acht TX beginnen.
Der neunte würde acht Übernahmen und damit mindestens 4.522 Takte
verlangen. Dazu kommen höchstens zwei A, sieben RX und ein Timer3.
Beide Timer3-Vektoren löschen die ganze Freigabe. Die einzige
Maskenänderung durch UND bleibt bis zur Speicherung gesperrt. B und
Überlauf (O) kosten zusammen höchstens 850 Takte. Bei beiden Ereignissen
gehört B zur 739er-Zeile. Die Summe

`1.124 + 8 × 84 + 2 × 233 + 850 + 7 × 82 + 111 = 3.797`

liegt vor 4.032. Selbst bei voller Bezahlung jedes bis dahin begonnenen
Dienstes lässt sich diese Grenze nicht erreichen. Ein O ohne B scheidet
aus. Das B-Flag folgt 64 Takte nach dem O-Flag. Schon der kürzeste
verknüpfte O benötigt vor RETI 67 eigene Takte. Ein noch wartender B
hätte Vorrang vor TX.

Zwei Rechnungen müssen eine Vorgeschichte zulassen. Die erste zählt
Dienste und Öffnungen. Für n frühere TX müssen mindestens
`42 + (n − 1) × 640` Takte bis zum Ziel vergehen. Sie kosten gemeinsam
höchstens `78 × n + 6`, weil der Marker nur einmal getroffen werden kann.
Bei r früheren RX muss bis zum Ende des Ziel-TX mindestens
`1 + r × 640` vergehen. Bei `0xec26` können drei frühere TX ohne B
nur zusammen mit A vorkommen. Ohne A passen mit zwei RX und Timer3
höchstens `693 + 240 + 164 + 111 = 1.208` Takte vor die Auswahl.
Nötig wären 1.322. Die weiteren RX erfüllen ihre eigene Frist nicht.

Die zweite Rechnung besucht alle möglichen Öffnungen des verknüpften
Befehlsgraphen und führt für jede Dienstanzahl die frühesten Zeitpunkte
für die letzte Übernahme, das nächste RX und den nächsten A mit.
Eine neue Übernahme darf weder vor dem eigenen Schreibende noch vor
der vorherigen Übernahme plus 640 liegen. An Zusammenführungen dürfen
die günstigsten Einzelzeiten aus verschiedenen Zweigen stammen.
Die Zusatzöffnung bei `0xe7ba` setzt einen wartenden A voraus.
Vor `0x2d216` sehen die [beiden Slot-Tests](../solo_tx_slots.md)
denselben belegten Eintrag. Der längere Weg über `0xec24` entfällt dort.

Bei einem A im Abschnitt bis `0x2d216` folgen für den nächsten A
mindestens 1.450 Takte ohne Heizsynchronisierung im früheren B oder
1.295 mit ihr. Unter den zusätzlichen [Heizbedingungen](booking.md)
deckt das `0x2d216 × 0xe438` ab. Auch der längere Vorlauf bleibt mit
`1.457 + 2.560 + 1.567 + 691` unter 8.192. Der zusätzliche Abzug
steht gesondert in `conditionalBookingUpper`.

## Von der letzten UDR0-Schreibung rückwärts

Unter Bedingung 3 ist der TX spätestens bei 682 ab der vorherigen
Auswahl wieder bereit. Ab dann muss jede garantierte Öffnung vor dem
Ziel einen höherrangigen Dienst aufnehmen. Der Prüfer beginnt mit
dem [gesamten Timer1-Budget](timer_phase.md) von 58.785 Takten oder
der engeren Vorwärtsgrenze. Aus der Zeit folgen die maximalen Zahlen
der A, B, O und RX. Sind es zusammen höchstens m, liegt die
(m + 1)-te vorherige garantierte Öffnung spätestens bei 681 oder
schon vor dem unmittelbaren Vorgänger-TX. Kürzere Zugänge beginnen
bei `0xe7a4`. Der Prüfer addiert die längste eigene Restzeit ab dieser
Stelle, die Dienstkosten und bis zu 111 Takte für einen früher
gestarteten Timer3. Die engere Grenze ersetzt die vorige, solange
sie die Zeit verkürzt. Ein weiterer B darf seine eigene Freigabezeit
nicht mit seiner Laufzeit begründen.

Für die Zeit seit Ende des **letzten A** zählen danach nur noch
B, O, RX und Timer3. Lief A schon vor dem gewählten Rückblick, endete
sein RETI frühestens bei `75 + 121 = 196`. Sonst genügt die Restzeit ab
diesem Rückblick. Bei `0xec26` ohne B bleiben höchstens ein RX und
zwei eigene Takte ab der zweitletzten Öffnung. Das ergibt nach RETI
höchstens `681 − 196 + 2 + 111 + 82 = 680` Takte bis TX und damit
**2.321 − 680 = 1.641** bis zum nächsten A. Die Rechnung verlangt
keinen vorherigen RX-Rückstand und gewährt keine Hardwarefreigabe.

## Wiederholung

Im Verzeichnis `research/task0032-ports` mit den Eingaben der
[gemeinsamen Prüfung](verification.md). Das letzte Argument ist optional.
Ohne den Nachlauf beginnen die Tabellen bei den ursprünglichen Paaren.

```sh
python3 -B -m unittest joint.later_test
python3 -B joint/later.py "$SOURCE" "$OBSERVER" "$ARDUINO" "$CACHE" "$JOINT" "$SUPPLEMENT"
```

Die Tests verschieben unter anderem die Übernahme des zweiten Bytes
und den frühesten nächsten RX um je einen Takt. Die Vergleichsrechnung
für kurze Folgen verwendet absolute Zeiten und kürzere Dienste.
Firmware und Zwischenstände bleiben unverändert. `releaseProof=False`.
