# X44 · Leere Queue mit offener Z-Korrektur

**Auch unterhalb der Warteschwelle endet der alte Timer1 bei leerer
Queue ohne weitere Öffnung.** Der Pfad unterscheidet sich von der
[Übernahme eines normalen Eintrags](wait_live.md). Bei
`0xec26 × 0xe438` sind nach einem Z-Puls und ohne E-Dienst bis zur
ersten UDR0-Lesung höchstens 1.278 Takte nötig. Bei aufgeteilter
Z-Wartezeit reicht die Rechnung unter den folgenden Bedingungen bis
1.310. Hier sind die strenge Empfangsfrist und die Grenze des
[FIFO-Modells](wait_overlap.md) zu unterscheiden.

## Verzweigungen

Der Rest ist **Ziel minus angewandte Korrektur nach der ersten
Schrittprobe**. Gültige vorzeichenbehaftete Differenz, Ausgleich
aktiv, kein direktes Segment, Scan, Halt, Fehler oder Eingriff
in die gespeicherten Zustände. Der aktive Bewegungszeiger, die
Queue-Belegung und der E-Vorhalt sind null.

* Bei Rest null gilt die [Prüfung für ausgeglichenes Z](wait_clear.md).
* Bei einem beweglichen Restbetrag über der Schwelle und Ziel ungleich
  null führt `0xecd6` ohne Abfrage der Queue nach `0xecda`. Für diesen
  Rückweg gilt die [normale Wartefrist](wait_deadline.md).
* Bei Restbetrag von eins bis zur Schwelle einschließlich oder bei
  Ziel null erreicht der Aufruf `0xebf0`. Die leere Queue führt über
  `0xebf4`. Der fehlende aktive Zeiger lässt die Funktion dort kurz
  zurückkehren. Der Nullvorhalt bzw. der Zählerzweig führt ebenfalls
  nach `0xecda` mit Sollwert 3.000. Die folgende Rechnung betrifft
  diesen dritten Fall. Mit Schwelle 320 macht ein Puls aus 321 offenen
  Schritten 320 und aus 322 noch 321.

## Kosten ab der CLI im alten Timer1

Der [Prüfer](wait_vacant.py) verwendet die vier gebundenen
[IRQ-Graphen](wait_live.md), kontrolliert die Verzweigungen und zählt
bis einschließlich RETI. Der unveränderte Z-Zielwert null erlaubt
beide Vorzeichen. Alle Zeiten sind Obergrenzen in CPU-Takten.

| Bedingung | Ziel null | Rest positiv | Rest negativ |
|---|---:|---:|---:|
| Ohne weitere Einschränkung an Endflags und Z-Uhr | 587 | 604 | 610 |
| Motor noch nicht bereit | 361 | 378 | 384 |
| Kein Termin wegen Bewegungsgrenze | 443 | 460 | 466 |
| Bereit mit neuer Zeitprobe, auch bei sofortiger Fälligkeit | 579 | 596 | 602 |
| Bereit mit Termin in der Zukunft, etwa nach Z-Puls | 572 | 589 | 595 |

Ab Zeile zwei gelten die beiden freien Endtests bei `0xe858` und
`0xe862`, die intakte [CTC-Zeitbasis](wait_deadline.md) und die
üblichen Speicher- und Betriebsbedingungen des [Leerlaufs](wait_clear.md).
Bei der neuen Zeitprobe sei die gespeicherte Basis B höchstens 65.535
und mindestens −65.535. Mit der 16-Bit-Probe P bleibt B + P unter
2²⁴. Ein ausgegebener Z-Puls setzt B auf die negierte Zeitprobe.
Bei `P < K − B` für das aktuelle Stufenintervall K entfällt die
Sofortwiederholung. Nach dem Puls folgt dies auch ohne zusätzliche
Eingrenzung von TCNT1 bei der TX-Auswahl, wenn von der Pulsprobe bis
zur Terminprobe weniger als 6.002 Takte verstreichen. Das ist eine
ausreichende Bedingung, die für die Zeile mit 595 Takten geprüft
oder vorausgesetzt werden muss.

## Empfang ab TX-Auswahl

Es gelten die [freie Heizprobe](wait_grant.md) mit 392 Takten,
10.196 gemeinsame Phasen von Timer0 und die ununterbrochene
Empfangsbereitschaft. COMPB und Überlauf kommen frühestens bei 1.532.
TX dauert höchstens 84. Bei TX-Auswahl ist der Empfänger leer, der
erste Abschluss x liegt ab Takt eins innerhalb des TX, danach folgen
weitere Abschlüsse frühestens alle 640 Takte. Das Startmodell setzt
608 Takte vom erkannten Start bis zum Abschluss an. Die Aussage endet
an der ersten Empfangslücke. Die Wege setzen die jeweils oben
angegebenen Bedingungen für die Zeitproben voraus.

**E aus.** Der frische Timer1 darf vor jedem der ersten drei RX
gewinnen. Die ersten drei Öffnungen liegen jeweils einen Takt
auseinander. Für den regulären Eintritt gelten die Voraussetzungen
aus der [Prüfung des leeren Puffers](wait_clear.md). Der Test
`0xe796` darf beide Ausgänge nehmen. Bis zur ersten Öffnung genügen
202 Takte, bei `stepperWait = 0` 170. Ohne neu sättigende
Z-Gutschrift entfallen drei Takte. B ≤ 65.535 reicht dafür auch
beim größten vorigen TOP. Nach einem Puls gilt B ≤ 0. Sowohl
K − B als auch die Rückgabe max(K − B, P + 1) liegen dann über
3.000. Die volle Sollzeit wird bezahlt und das Restwort bleibt
null, auch wenn der kürzere Weg über den Zukunftstermin nicht
gesichert ist.

| Weg | Alter Rest | Frischer Eintritt | RX1 gelesen | RX3 spätestens beendet |
|---|---:|---:|---:|---:|
| Motor noch nicht bereit | 384 | 202 | 1.095 | 1.312 |
| Bewegungsgrenze | 466 | 202 | 1.177 | 1.394 |
| Terminprobe, Restwort möglich | 602 | 199 | 1.310 | 1.527 |
| Terminprobe, Restwort null | 602 | 167 | 1.278 | 1.495 |
| Zukunftstermin und Restwort null | 595 | 170 | 1.274 | 1.491 |

Bis 1.278 liegen alle ersten Lesungen vor x + 1.280. Für die
Obergrenze 1.310 ist dies ab x = 31 der Fall. Für alle x liegt
die Lesung vor x + 1.312, also vor dem im Modell erkannten Start
des vierten Bytes. Ob die engere Frist bei x bis 30 tatsächlich
verfehlt wird, folgt aus der Obergrenze nicht.

**Mit höchstens einem COMPA vor der Lücke.** Es gelten die
[Kosten des jeweiligen E-Zustands](wait_reverse.md) bei I = 36,
ohne erneute Aktivierung. Als zusätzliche Voraussetzungen ab der
TX-Auswahl genügen TCNT1 = C ≤ 1.523 und B + C ≤ 4.525 bei
beweglicher Korrektur. Mit vier Takten Unsicherheit liegen sowohl
3.000 − C als auch K − B − C mindestens bei 1.473 + 4. Selbst
84 + 610 Takte bis zum alten RETI reichen nicht bis zur Fälligkeit.
Der Zukunftstermin gilt damit auch bei der früheren Probe P und
der alte Rückweg kostet höchstens 595. Ein frischer Timer1 kann
keine der noch nötigen Auswahlen bis 1.472 erreichen.

| E-Dienst | RX1 gelesen bis | Streng ab x | Im Startmodell ab x |
|---|---:|---:|---:|
| Leer, Rest null | 1.251 | 1 | 1 |
| Gehaltener Gegenschritt | 1.274 | 1 | 1 |
| Richtungswahl | 1.289 | 10 | 1 |
| Richtungswahl bei Entleerung | 1.292 | 13 | 1 |
| Physischer Schritt beider Richtungen | 1.337 | 58 | 26 |

Für die letzte Zeile ergibt die Summe aus 84, 595, 392, 231, zwei
Takten für POP und 33 Takten bis zum Lesen genau 1.337. Jeder RX
braucht bis zu 82 und vor der folgenden Auswahl bis zu zwei weitere
Takte. Bei weiter anstehendem RX reicht das für die dritte Auswahl
bis 1.472. RX2 und RX3 werden vor dem frühesten vierten Abschluss
gelesen. Unterhalb der genannten x-Werte folgt kein Verlustbeweis.
Die Rechnung belegt keine E-Vorgeschichte oder Druckhäufigkeit.

## Gegenproben und Wiederholung

Pro Programm laufen zusätzlich 936 vorbereitete Timer1-Aufrufe mit
84 Takten eingefügter TX-Dauer. Die Ausführung prüft beide Richtungen,
Ziel null, Bremsstufen, Aufwachen, verzögerte Motorbereitschaft,
Z-Flanken, Zeitgutschrift, Solltermine und Restwort. Von den 936
Fällen erreichen 240 den direkten Weg nach einem Puls, 512 die
Terminprobe ohne Puls und 64 den Weg ohne betriebsbereiten Motor.
32 enden ausgeglichen und 88 nehmen den Wartezweig vor der
Queue-Abfrage. Über alle Fälle enthalten 288 einen aufgeteilten
Termin und 216 die Sofortwiederholung. Der Bewegungsgrenzfall
ist in der Graphprüfung enthalten. Die eingerechnete TX-Dauer
führt keinen UART-Dienst aus. Alle vier Berichte und 901 verschiedene
abgerufene Befehlsadressen je Programm stimmen überein. Die sortierte
JSON-Zeile mit LF hat SHA-256
`ad40140783e37706e7f8da62bf0adde5955a24676e43e3fa4772dad5d231c22d`.

Ab `research/task0032-ports` mit aktiven Assertions und den
[gebundenen Eingaben](../solo_auto.md#wiederholen) erhält der Prüfer
die Referenzquelle und vier Archive in der Reihenfolge Arduino #2995,
Native #1431, Arduino #3000, Native #1436. Die [Tests](wait_vacant_test.py)
vergleichen unter anderem alle Positionen von COMPA oder Timer1 und
beide Empfangsfristen bei allen vier TX-Längen.

```sh
python3 -B joint/wait_vacant.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B -m unittest joint.wait_vacant_test
```

`conditional=True`, `firstGapOnly=True`, `syntheticTX=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
